"""Restarts the MiSTer when it can't show the list any more.

A core that is reset or left in the middle of writing to the MiSTer's shared memory can leave that memory unreadable for every core
until a restart. The menu's core then shows a black screen, however often it is loaded, while the list goes on as usual.

MiSTer's scaler keeps a copy of the picture that the menu's core puts out, and has a way of its own into that memory. That copy
shows the difference: with the list drawn, a working core never puts out a picture that is black from corner to corner."""
import mmap
import os
import struct
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NOTE = os.path.join(HERE, "restarted.txt")      # it restarted, and no list was seen since: it doesn't restart again
MEMORY = "/dev/mem"
COPY, COPY_SIZE = 0x20000000, 2048 * 3 * 1024   # the scaler's copy: a header, then the picture
WRITTEN, WAITING = "/proc/diskstats", "/proc/meminfo"
BLACK_FOR = 4               # seconds of nothing but black
SEEN_FOR = 20               # seconds of a picture before it counts as the list. MiSTer's own background comes first when its menu starts
QUIET_FOR = 10              # seconds without a write to the card or a USB drive before it restarts
EVERY = 0.5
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
    subprocess.call("sync; reboot", shell=True)


class Dark:
    """Watches one stay in the list, until that has been seen for a while: only a game can break the memory."""
    def __init__(self, busy, now=time.monotonic):
        self.busy, self.now = busy, now
        self.map = None
        self.watching = False

    def begin(self):
        self.watching = True
        self.next = 0
        self.since = self.seen = self.quiet = self.frame = self.drives = None

    def end(self):
        self.watching = False
        if self.map:
            self.map.close()
            self.map = None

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
        if frame is None or not moving:
            return False
        if not black:
            self.since, self.seen = None, self.seen or now
            if now - self.seen >= SEEN_FOR:
                self.end()
                if os.path.exists(NOTE):
                    os.remove(NOTE)
            return False
        self.seen = None
        if screen.lit() < LIT:
            self.since = None
            return False
        if self.since is None:
            self.since, self.drives = now, None
        drives = written()
        if drives != self.drives or self.busy() or writer_runs():
            self.drives, self.quiet = drives, now
        if now - self.since < BLACK_FOR:
            return False
        if os.path.exists(NOTE):
            print("The screen is black after a restart too", flush=True)
            self.end()
            return False
        if now - self.quiet < QUIET_FOR:
            return False
        with open(NOTE, "w") as f:
            f.write("The list was drawn, but the screen stayed black: the MiSTer was restarted\n")
            f.flush()
            os.fsync(f.fileno())
        self.end()
        restart()
        return True

    def _picture(self):
        """(the frame's number, all of it is black). The number is None while the scaler has no picture."""
        if not self.map:
            fd = os.open(MEMORY, os.O_RDONLY | os.O_SYNC)
            try:
                self.map = mmap.mmap(fd, COPY_SIZE, mmap.MAP_SHARED, mmap.PROT_READ, offset=COPY)
            finally:
                os.close(fd)
        kind, _, start, _, frame, width, height, line = struct.unpack(">BBHBBHHH", self.map[:16][:12])
        if kind != 1 or width < 320 or height < 200 or line < width * 2 or start % 16 or line % 16 or start + height * line > COPY_SIZE:
            return None, None
        rows = [start + row * line for row in range(height)]
        black = bytes(line)
        return frame, all(self.map[row:row + line] == black for row in rows[::16] + rows)
