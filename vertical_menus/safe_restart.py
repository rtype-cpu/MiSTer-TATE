#!/usr/bin/env python3
"""Right before a restart: the menu's core stops between two pictures, and stays stopped until the MiSTer has started again.

The core writes each picture to the MiSTer's memory in blocks. A plain `reboot` can hit in the middle of one: the boot program then lets
the rest of it in, and the next core's way into memory is off by that much until another restart. An HDMI screen then shows the list
stretched and rolling. MiSTer's own "Reboot" stops the core first. This does the same for every `reboot`: linux/user-startup.sh runs
"safe_restart.py stop" when Linux shuts down, and the restarts of this script and of the list call it themselves.

It never keeps the MiSTer from restarting: each wait has a limit, half a second in all, and whatever goes wrong, the restart goes on.
Only with the menu's core: a game's core is left alone, its save may be on the way to the card."""
import glob, mmap, os, signal, sys, time

REGS, OUT = 0xFF706000, 4           # the FPGA manager, and the word that MiSTer's program sends to the core (fpga_io.cpp, fpga_core_reset)
BUSY = 0xF << 17                    # a word is on its way between the program and the core
PICTURES = 0x20000000, 0x20800000, 0x21000000       # where the core writes each picture, with a header in front
CORE = "/tmp/CORENAME"

class Board:
    def __init__(self):
        rw = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
        try:
            self.map = mmap.mmap(rw, 4096, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=REGS)
            self.maps = [mmap.mmap(rw, 4096, mmap.MAP_SHARED, mmap.PROT_READ, offset=p) for p in PICTURES]
        finally: os.close(rw)
        self.reg = memoryview(self.map).cast("I")
    def get(self): return self.reg[OUT]
    def put(self, value): self.reg[OUT] = value
    def heads(self): return [m[:16] for m in self.maps]

def programs():
    """MiSTer's main program, whichever runs"""
    found = []
    for p in glob.glob("/proc/[0-9]*/exe"):
        try: exe = os.path.basename(os.readlink(p).split(" (deleted)")[0])
        except OSError: continue
        if exe.startswith("MiSTer"): found.append(int(p.split("/")[2]))
    return found

def send(pids, what):
    for p in pids:
        try: os.kill(p, what)
        except OSError: pass        # it has ended

def pause(board, pids):
    """the program stands still, and not in the middle of a word to the core: its next word would start the core again"""
    end = time.monotonic() + .4
    while True:
        send(pids, signal.SIGSTOP); time.sleep(.005)
        if not board.get() & BUSY or time.monotonic() > end: return
        send(pids, signal.SIGCONT); time.sleep(.013)

def new_picture(board):
    """waits for the header of the next picture: about a millisecond without a write follows. False: none came, the core writes none"""
    end = time.monotonic() + .06; first = board.heads()
    while time.monotonic() < end:
        if board.heads() != first: return True
    return False

def shuts_down(pid=None):
    """Linux shuts down: init's rcK is what started this. Someone who runs user-startup.sh by hand keeps the screen"""
    pid = pid or os.getppid()
    while pid > 1:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            if any(word.endswith(b"/rcK") for word in f.read().split(b"\0")): return True
        with open(f"/proc/{pid}/stat", "rb") as f: pid = int(f.read().rpartition(b")")[2].split()[1])
    return False

def hold(board=None):
    """stops the core. True when it did. Nothing it runs into gets out: the caller restarts the MiSTer next"""
    pids = []
    try:
        with open(CORE) as f:
            if f.read().strip() != "MENU": return False
        board = board or Board(); pids = programs(); pause(board, pids); new_picture(board)
        board.put(board.get() & 0x3FFFFFFF | 0x40000000); time.sleep(.005); return True
    except Exception: send(pids, signal.SIGCONT); return False

if __name__ == "__main__":
    signal.alarm(2)                 # it ends here at the latest, whatever it waits for
    try:
        if sys.argv[1:] != ["stop"] or shuts_down(): hold()
    except OSError: pass
