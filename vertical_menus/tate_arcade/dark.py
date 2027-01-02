"""Notices when the MiSTer can't show the list any more. RESTARTS has the faults that it restarts for; any other only gets into the log.

A core that is reset or left in the middle of writing to the MiSTer's shared memory can leave that memory unreadable for every core
until a restart. The menu's core then shows a black screen, however often it is loaded, while the list goes on as usual.

MiSTer's scaler keeps a copy of the picture that the menu's core puts out, and has a way of its own into that memory. That copy
shows the difference: with the list drawn, a working core never puts out a picture that is black from corner to corner.

The scaler's own way into memory can be left like that too. An HDMI screen then shows the list stretched and rolling, and the headers
that the scaler writes in front of each picture are missing. Looked for only where the list is drawn for an HDMI screen, and only with a
menu core whose headers were seen on this MiSTer before: one that never writes any is none of this. A header that was written once stays
in memory whatever the screen, the TV or the mode does, so nothing but such a fault takes them all away.

It looks only until the list has been seen in order for SEEN_FOR seconds, after each start and each game. After one restart it does no
other until somebody has started the MiSTer again and the list was in order then. What it finds and does is in ../restart_log.txt."""
import json
import mmap
import os
import struct
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SAFE = os.path.join(os.path.dirname(HERE), "safe_restart.py")      # stops the core first: a plain reboot can cut a write to memory short
NOTE = os.path.join(HERE, "restarted.txt")      # it restarted: while this is there it doesn't do it again. Its first word tells how far it is
RESTARTED, IN_ORDER = "restarted", "in order"   # the list wasn't seen in order since; it was, in the run that followed
THIS_RUN = "/tmp/kiosk_dark"                    # the menu core on the card when this run of the MiSTer first showed the list
REPAIRED = "/tmp/kiosk_dark_repaired"           # the note was changed in this run: only a later one takes it away
LOGGED = "/tmp/kiosk_dark_logged"               # a fault without a restart is in the log already: once in each run of the MiSTer
LOG = os.path.join(os.path.dirname(HERE), "restart_log.txt")
LOG_SIZE, LOG_ENTRY = 24000, "=== "             # bytes it is kept to, the oldest entries go first
VERSIONS = os.path.join(os.path.dirname(HERE), "versions.json")
INI = os.path.join(HERE, "..", "..", "..", "MiSTer.ini")
INI_KEYS = ("main", "video_mode", "video_mode_pal", "video_mode_ntsc", "vsync_adjust", "vrr_mode", "vga_scaler", "direct_video", "forced_scandoubler",
            "composite_sync", "hdmi_limited", "dvi_mode", "hdr", "fb_size", "fb_terminal", "osd_rotate", "video_off", "menu_pal", "vga_mode")
NOTES = (("framebuffer", "/sys/module/MiSTer_fb/parameters/mode"), ("list's picture", "/tmp/kiosk_picture"), ("HDMI screen answers", "/tmp/kiosk_hdmi_screen"),
         ("direct video", "/tmp/kiosk_direct_video"), ("core", "/tmp/CORENAME"), ("last game", "/tmp/kiosk_last_game"), ("uptime", "/proc/uptime"))
MEMORY = "/dev/mem"
COPY, COPY_SIZE = 0x20000000, 2048 * 3 * 1024   # the scaler's copy: a header, then the picture
WRITTEN, WAITING = "/proc/diskstats", "/proc/meminfo"
COPIES = COPY, COPY + 0x800000, COPY + 0x1000000        # it writes them in turns, each with its header
CORE = os.path.join(HERE, "..", "..", "..", "menu.rbf")
HEADERS = os.path.join(HERE, "headers.txt")     # the menu core that was seen to write headers: its size and date
BLACK_FOR = 4               # seconds of nothing but black, or without any header
SEEN_FOR = 20               # seconds of a picture before it counts as the list. MiSTer's own background comes first when its menu starts
QUIET_FOR = 10              # seconds without a write to the card or a USB drive before it restarts
EVERY = 0.5
LOOKS = 8                   # so many looks in a row have to find the same fault: a program that stood still doesn't count as time
BLACK = "the screen stayed black"
NO_HEADERS = "the pictures for the HDMI screen didn't arrive in memory"
RESTARTS = BLACK,           # the faults it restarts the MiSTer for. None at all: ()
LIT = 500                   # bytes that aren't 0 in every eighth column of the list
WRITERS = b"downloader", b"update_all", b"rt-tate-setup", b"vertical_menus/ui.py", b"vertical_menus/vm.py", b"rsync", b"scp", b"sftp-server"


def written():
    """How much was written to each drive, what is on its way there and what waits in memory."""
    with open(WRITTEN) as f:
        drives = [line.split() for line in f]
    with open(WAITING) as f:
        waiting = [line for line in f if line.startswith(("Dirty:", "Writeback:"))]
    return [(drive[2], drive[9], drive[11]) for drive in drives if drive[2].startswith(("mmcblk", "sd"))], waiting


def writer_runs():
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                words = f.read()
        except OSError:
            continue
        if any(name in words for name in WRITERS):
            return True
    return False


def restart():
    subprocess.call(["sh", "-c", 'sync; python3 -B "$0"; reboot', SAFE])


def core():
    """which menu core is on the card"""
    try:
        about = os.stat(CORE)
    except OSError:
        return ""
    return "%d %d\n" % (about.st_size, about.st_mtime)


def text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def write(path, what):
    """on the card before it returns"""
    with open(path + ".new", "w", encoding="utf-8") as f:
        f.write(what)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".new", path)


def known():
    """the menu core that wrote headers last, as core() tells it"""
    return text(HEADERS)


def log(title, lines=()):
    """adds an entry. One that can't be written stops what it is about"""
    old = text(LOG)
    entry = LOG_ENTRY + time.strftime("%Y-%m-%d %H:%M:%S") + ("" if time.time() > 1.7e9 else " (the clock isn't set)") + "  " + title + "\n" + "".join("  %s\n" % line for line in lines)
    while old and len(old) + len(entry) > LOG_SIZE:
        cut = old.find("\n" + LOG_ENTRY)
        old = old[cut + 1:] if cut >= 0 else ""
    write(LOG, old + entry)


def settings():
    """what the picture depends on: versions, notes of MiSTer's program, the lines of MiSTer.ini about the screen"""
    try:
        versions = json.loads(text(VERSIONS))
        yield "versions: " + ", ".join("%s %s" % (part, str(versions.get(part) or "?")[:20]) for part in ("script", "data", "arcade", "arcade_main"))
    except (ValueError, AttributeError):
        yield "versions: ?"
    yield "menu.rbf (size, date): " + (core().strip() or "?")
    for name, path in NOTES:
        found = text(path).strip().replace("\n", " ")
        yield "%s: %s" % (name, (os.path.basename(found) if name == "last game" else found) or "-")
    section = ""
    for line in text(INI).splitlines():
        line = line.split(";")[0].strip()
        if line.startswith("["):
            section = line
        elif line.split("=")[0].strip().lower() in INI_KEYS:
            yield "MiSTer.ini %s %s" % (section, line)


class Dark:
    """Watches one stay in the list, until that has been seen for a while: only a game can break the memory."""
    def __init__(self, busy, now=time.monotonic):
        self.busy, self.now = busy, now
        self.map, self.others = None, []
        self.watching = False

    def begin(self):
        self.watching = True
        self.next = 0
        self.since = self.seen = self.quiet = self.frame = self.drives = self.fault = None
        self.begun, self.looks, self.readings = self.now(), 0, []
        if not os.path.exists(THIS_RUN):
            try:
                with open(THIS_RUN, "w") as f:
                    f.write(core())
            except OSError:
                pass

    def end(self):
        self.watching = False
        if self.map:
            for part in [self.map] + self.others:
                part.close()
            self.map, self.others = None, []

    def look(self, screen):
        """Called again and again while the list is on the screen. Returns True once it restarts the MiSTer."""
        now = self.now()
        if not self.watching or now < self.next:
            return False
        self.next = now + EVERY
        try:
            return self._look(screen, now)
        except (OSError, ValueError, IndexError) as error:
            print("Can't check the picture: %r" % error, flush=True)
            self.end()
            return False

    def _look(self, screen, now):
        frame, black = self._picture()
        moving, self.frame = self.frame is not None and frame != self.frame, frame
        if frame is None and not any(self._headers()):
            if not screen.hdmi or not core() or known() != core():
                return False
            return self._wait(screen, now, NO_HEADERS)
        if frame is None or not moving:
            if self.fault != BLACK:
                self.since = None
            return False
        if not black or screen.hdmi:        # an HDMI screen gets the list past the menu's core, whose own picture may be anything
            self.since, self.seen = None, now if self.seen is None else self.seen
            if now - self.seen >= SEEN_FOR:
                self.end()
                self._in_order()
            return False
        return self._wait(screen, now, BLACK)

    def _in_order(self):
        """The list was seen for a while. After a restart of its own that counts only in a later run of the MiSTer."""
        note = text(NOTE)
        if os.path.exists(NOTE) and not os.path.exists(REPAIRED):
            if note.startswith(IN_ORDER):
                os.remove(NOTE)
            else:
                with open(REPAIRED, "w"):
                    pass
                write(NOTE, IN_ORDER + " since the restart. It may restart again once this file is gone: after the next normal start\n")
                log("The list is in order since the restart")
        if known() != core() == text(THIS_RUN):     # a menu core that came with an update meanwhile hasn't run yet
            write(HEADERS, core())

    def _wait(self, screen, now, fault):
        """The list is drawn and doesn't come out. Once that has lasted: one restart when nothing writes to a drive, or only a line in the log."""
        if fault != self.fault:
            self.fault, self.since = fault, None
        self.seen = None
        if screen.lit() < LIT:
            self.since = None
            return False
        if self.since is None:
            self.since, self.drives, self.looks, self.readings = now, None, 0, []
        self.looks += 1
        self.readings = self.readings[-3:] + ["%.1f s: %s" % (now - self.begun, " ".join(part[:16].hex() for part in [self.map] + self.others))]
        drives = written()
        if drives != self.drives or self.busy() or writer_runs():
            self.drives, self.quiet = drives, now
        if now - self.since < BLACK_FOR or self.looks < LOOKS:
            return False
        about = ["the list was opened %.0f s ago, this lasts %.1f s, %d looks in a row" % (now - self.begun, now - self.since, self.looks),
                 "drawn for %s, %d bytes lit" % ("HDMI" if screen.hdmi else "a CRT", screen.lit())] + ["copies at " + line for line in self.readings]
        if fault not in RESTARTS or os.path.exists(NOTE):
            title = "NO restart, there was one already: " if fault in RESTARTS else "FAULT, left as it is: "
            print(title + fault, flush=True)
            self.end()
            if not os.path.exists(LOGGED):
                with open(LOGGED, "w"):
                    pass
                log(title + fault, about + list(settings()))
            return False
        if now - self.quiet < QUIET_FOR:
            return False
        write(NOTE, "%s: the list was drawn, but %s\n" % (RESTARTED, fault))       # before the log: without either of them no restart
        log("RESTART by TATE Arcade: " + fault, about + list(settings()))
        self.end()
        restart()
        return True

    def _headers(self):
        """for each of the copies: a header is in front of it"""
        for part in [self.map] + self.others:
            yield part[0] == 1 and part[1] <= 2         # its type and the pixels' format. Any size counts

    def _picture(self):
        """(the frame's number, all of it is black). The number is None while the scaler has no picture."""
        if not self.map:
            fd = os.open(MEMORY, os.O_RDONLY | os.O_SYNC)
            try:
                self.map = mmap.mmap(fd, COPY_SIZE, mmap.MAP_SHARED, mmap.PROT_READ, offset=COPY)
                self.others = [mmap.mmap(fd, mmap.PAGESIZE, mmap.MAP_SHARED, mmap.PROT_READ, offset=copy) for copy in COPIES[1:]]
            finally:
                os.close(fd)
        kind, _, start, _, frame, width, height, line = struct.unpack(">BBHBBHHH", self.map[:16][:12])
        if kind != 1 or width < 320 or height < 200 or line < width * 2 or start % 16 or line % 16 or start + height * line > COPY_SIZE:
            return None, None
        rows = [start + row * line for row in range(height)]
        black = bytes(line)
        return frame, all(self.map[row:row + line] == black for row in rows[::16] + rows)
