"""Reads every controller and keyboard, using the buttons defined in MiSTer's main menu, or a standard gamepad's own."""
import errno
import fcntl
import glob
import math
import os
import re
import select
import struct
import time

EVENT = struct.Struct("llHHi")
EV_KEY, EV_ABS = 1, 3
EVIOCGRAB = 0x40044590
EVIOCGID = 0x80084502
EVIOCGNAME = 0x81004506
# MiSTer repeats controller presses as keys on this device while the framebuffer is shown.
MISTER_KEYS = b"MiSTer virtual input"
FIRST_BUTTON, LAST_BUTTON = 0x100, 0x2FF
AXIS_CODES = 0x300

RESCAN = 2.0

# A held stick, by menu.ini's "repeat": seconds until it counts again and then between repeats, for a step and for a page.
REPEATS = {"fast": ((0.35, 0.06), (0.45, 0.2)), "normal": ((0.45, 0.11), (0.55, 0.3)), "slow": ((0.6, 0.2), (0.8, 0.5)), "off": None}
BOUNCE = 0.03               # seconds: a switch that closes again this soon after it opened was never let go
TURN = 0.12                 # seconds: a second direction counts once it is held this long after the first was let go

# Positions in MiSTer's main button map.
MAP_NAMES = {0: "right", 1: "left", 2: "down", 3: "up", 10: "coin", 11: "start"}
MAP_A, MAP_B = 4, 5
MAP_MENU = 23               # "Menu: OK" in the low half, "Menu: Back" in the high half
AXES = {0: ("left", "right"), 1: ("up", "down"), 16: ("left", "right"), 17: ("up", "down")}
KEYS = {103: "up", 108: "down", 105: "left", 106: "right", 2: "start", 28: "start", 6: "coin",
        29: "button", 56: "tab", 57: "button",
        1: "operator", 88: "operator", 21: "yes", 49: "no"}
GAMEPAD = {0x130: "tab", 0x13A: "coin", 0x13B: "start", 0x220: "up", 0x221: "down", 0x222: "left", 0x223: "right"}      # without a saved map
DIRECTIONS = ("up", "down", "left", "right")


def eviocgabs(axis):
    return 0x80184540 + axis


def load_map(folder, vendor, product):
    """The newest saved main map for this device, as {event code: action}."""
    if not os.path.isdir(folder):
        return {}
    name = re.compile(r"input_%04x_%04x_v(\d+)\.map$" % (vendor, product), re.I)
    found = [(int(match.group(1)), match.string) for match in map(name.match, os.listdir(folder)) if match]
    if not found:
        return {}
    with open(os.path.join(folder, max(found)[1]), "rb") as f:
        data = f.read(24 * 4).ljust(24 * 4, b"\0")
    codes = struct.unpack("<24I", data)
    actions = {codes[i] & 0xFFFF: action for i, action in MAP_NAMES.items() if codes[i]}
    ok = codes[MAP_MENU] & 0xFFFF or codes[MAP_A] & 0xFFFF
    back = next((code for code in (codes[MAP_MENU] >> 16, codes[MAP_B] & 0xFFFF, codes[MAP_A] & 0xFFFF) if code not in (0, ok)), 0)
    return {back: "tab", **actions} if back else actions


class Device:
    def __init__(self, path, map_folder):
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.grabbed = False
        try:
            _, vendor, product, _ = struct.unpack("4H", fcntl.ioctl(self.fd, EVIOCGID, bytes(8)))
            name = fcntl.ioctl(self.fd, EVIOCGNAME, bytes(256)).split(b"\0")[0]
            self.ignored = name == MISTER_KEYS
            self.actions = {**KEYS, **(load_map(map_folder, vendor, product) or GAMEPAD)}
            self.held = {}
            self.pressed = {}
            self.ranges = {}
        except OSError:
            os.close(self.fd)
            raise
        for axis in AXES:
            try:
                info = fcntl.ioctl(self.fd, eviocgabs(axis), bytes(24))
            except OSError:
                continue
            low, high = struct.unpack_from("2i", info, 4)
            if high > low:
                self.ranges[axis] = (low, high)

    def grab(self):
        """Keeps the device from MiSTer, which may need a moment to let go of it."""
        try:
            fcntl.ioctl(self.fd, EVIOCGRAB, 1)
            self.grabbed = True
        except OSError as error:
            if error.errno not in (errno.EBUSY, errno.ENODEV):
                raise

    def read(self):
        """Returns [(action, pressed, when)] for everything that changed. The time is the event's own, in seconds."""
        changes = []
        data = os.read(self.fd, EVENT.size * 64)
        if self.ignored:
            return changes
        for seconds, micros, kind, code, value in EVENT.iter_unpack(data):
            found = []
            if kind == EV_KEY and value < 2:
                default = "button" if FIRST_BUTTON <= code <= LAST_BUTTON else "other key"
                found = self._change(code, self.actions.get(code, default), bool(value))
            elif kind == EV_ABS and code in self.ranges:
                found = self._axis(code, value)
            changes += [(action, down, seconds + micros / 1e6) for action, down in found]
        return changes

    def _axis(self, axis, value):
        low, high = self.ranges[axis]
        position = (value - low) / (high - low)
        side = 0 if position < 0.25 else 1 if position > 0.75 else None
        action = None
        if side is not None:
            action = self.actions.get(AXIS_CODES + axis * 2 + side, AXES[axis][side])
        old, self.held[axis] = self.held.get(axis), action
        changes = []
        if old != action:
            if old:
                changes += self._change(AXIS_CODES + axis, old, False)
            if action:
                changes += self._change(AXIS_CODES + axis, action, True)
        return changes

    def _change(self, source, action, down):
        """An action counts once, however many buttons or axes of the device report it."""
        sources = self.pressed.setdefault(action, set())
        before = bool(sources)
        if down:
            sources.add(source)
        else:
            sources.discard(source)
        return [(action, down)] if bool(sources) != before else []


class Stick:
    """Which direction counts, and when. The first one held counts at once and then repeats. Others wait until it is let go, so that a
    stick that touches a corner stays on its way."""

    def __init__(self, repeat):
        self.repeat = REPEATS.get(repeat, REPEATS["normal"])
        self.pages = ()         # the directions that move by a page now
        self.clear()

    def clear(self):
        self.held = []          # (device, direction)
        self.let_go = {}        # when each direction was let go
        self.direction = None
        self.next = math.inf    # when the held direction counts again

    def _wait(self, again):
        return self.repeat[self.direction in self.pages][again] if self.repeat else math.inf

    def change(self, device, direction, down, when):
        """Returns True when it counts as a press."""
        if not down:
            if (device, direction) in self.held:
                self.held.remove((device, direction))
                self.let_go[direction] = when
                self._released()
            return False
        self.held.append((device, direction))
        if self.direction:
            return False
        self.direction = direction
        self.next = time.monotonic() + self._wait(0)
        return not 0 <= when - self.let_go.get(direction, -math.inf) < BOUNCE

    def drop(self, device):
        """The device is gone."""
        self.held = [held for held in self.held if held[0] != device]
        self._released()

    def _released(self):
        if self.direction not in [direction for _, direction in self.held]:
            self.direction = None
            self.next = time.monotonic() + TURN if self.held else math.inf

    def due(self):
        """The direction that counts again now, or None."""
        if time.monotonic() < self.next:
            return None
        again = self.direction is not None
        self.direction = self.direction or self.held[-1][1]
        self.next = time.monotonic() + self._wait(again)
        return self.direction


class Controls:
    def __init__(self, repeat="normal", map_folder="/media/fat/config/inputs"):
        self.map_folder = map_folder
        self.devices = {}
        self.next_scan = 0
        self.stick = Stick(repeat)
        self.hold_after = 0     # seconds: Start held this long isn't a press. 0: Start counts as soon as it goes down
        self.start_down = None  # when Start went down, and on which device

    def open(self):
        self.next_scan = 0
        self.stick.clear()
        self.start_down = None
        self._scan()

    def close(self):
        """Hands every device back to MiSTer."""
        for path in list(self.devices):
            self._drop(path)

    def wait(self, timeout):
        """The actions pressed within the timeout. A held stick repeats."""
        now = time.monotonic()
        if now >= self.next_scan:
            self._scan()
        for device in self.devices.values():
            if not device.grabbed:
                device.grab()
        timeout = min(timeout, max(0, self.stick.next - now))
        by_fd = {device.fd: path for path, device in self.devices.items()}
        ready = select.select(list(by_fd), [], [], timeout)[0]

        pressed = []
        for fd in ready:
            try:
                changes = self.devices[by_fd[fd]].read()
            except OSError:
                self._drop(by_fd[fd])
                continue
            for action, down, when in changes:
                if action in DIRECTIONS:
                    if self.stick.change(by_fd[fd], action, down, when):
                        pressed.append(action)
                elif action == "start" and self.hold_after:
                    pressed += self._hold(by_fd[fd], down)
                elif down:
                    pressed.append(action)
        repeated = self.stick.due()
        return pressed + [repeated] if repeated else pressed

    def start_held(self):
        """How long Start has been down, in seconds."""
        return time.monotonic() - self.start_down[0] if self.start_down else 0

    def _hold(self, path, down):
        """With hold_after, Start is pressed when it is let go in time."""
        if down:
            self.start_down = self.start_down or (time.monotonic(), path)
        elif self.start_down and self.start_down[1] == path:
            short = self.start_held() < self.hold_after
            self.start_down = None
            return ["start"] if short else []
        return []

    def _scan(self):
        self.next_scan = time.monotonic() + RESCAN
        for path in glob.glob("/dev/input/event*"):
            if path not in self.devices:
                try:
                    self.devices[path] = Device(path, self.map_folder)
                except OSError:
                    continue

    def _drop(self, path):
        if self.start_down and self.start_down[1] == path:
            self.start_down = None
        self.stick.drop(path)
        os.close(self.devices.pop(path).fd)
