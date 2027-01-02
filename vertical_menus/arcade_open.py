"""Opens TATE Arcade from MiSTer's Scripts menu: Scripts/TATE_Arcade.sh runs this.

Two cases, told apart by MiSTer.ini:
- TATE Arcade starts at power-on: its lines are in MiSTer.ini. The menu is loaded again and gets its lock back.
- "Start at power-on" is off: MiSTer.ini and user-startup.sh have none of its lines, and MiSTer runs its own program. A copy of
  MiSTer.ini with the lines (open.ini) is laid over it in memory (mount --bind), so nothing is written to the card and a restart or
  a power cut gives the normal MiSTer. Once the list is left, or fails, the copy goes and the menu is loaded with MiSTer's own program.

The part that runs on (keep) belongs to no terminal: MiSTer's script screen ends when the menu is loaded."""
import fcntl, os, signal, subprocess, sys, time

import arcade as A

ANSWER = "/tmp/kiosk_open"              # what it tells the script screen: "ok", or why it doesn't open
LOG = "/tmp/kiosk_open.log"
CORE = "/tmp/CORENAME"
COMMANDS = "/dev/MiSTer_cmd"
SAM = os.path.join(A.ROOT, "Scripts", ".MiSTer_SAM", "MiSTer_SAM_init")
SAM_RUNS = ("samd", "MiSTer_SAM_MCP", "MiSTer_SAM_on.sh")
MAIN_WAIT = 25          # seconds for MiSTer to change over to TATE Arcade's main program, or back
GONE_WAIT = 20          # that program doesn't run any more for so long: MiSTer's own took over
SETTLED = 3             # MiSTer.ini was edited meanwhile, and not again for so long

def wait(test, seconds, step=.2):
    end = time.monotonic() + seconds
    while not test():
        if time.monotonic() > end: return False
        time.sleep(step)
    return True

def commands():
    """(process number, its words) of everything that runs"""
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f: words = f.read().decode("utf-8", "replace").split("\0")
        except OSError: continue
        if words[0]: yield int(pid), words

def load_menu():
    """MiSTer reads MiSTer.ini again then, and goes over to the main program it names"""
    try: fd = os.open(COMMANDS, os.O_WRONLY | os.O_NONBLOCK)
    except OSError: return False
    try: os.write(fd, b"load_core menu.rbf\n")
    finally: os.close(fd)
    return True

def console():
    """back from the console of the script screen, and its keyboard and text as they were before the list"""
    for name, calls in (("/dev/tty1", ((0x4B3A, 0), (0x4B45, 3))), ("/dev/tty0", ((0x5606, 1),))):       # KDSETMODE text, KDSKBMODE unicode; VT_ACTIVATE 1
        try:
            with open(name, "rb+", buffering=0) as tty:
                for request, value in calls: fcntl.ioctl(tty, request, value)
        except OSError: pass

def other_ini():
    """MiSTer uses one of its other .ini files (MiSTer_alt.ini...), which was picked in its menu: user_io.cpp, altcfg()"""
    import mmap
    try:
        fd = os.open("/dev/mem", os.O_RDONLY | os.O_SYNC)
        try:
            with mmap.mmap(fd, 4096, mmap.MAP_SHARED, mmap.PROT_READ, offset=0x1FFFF000) as page: note = page[0xF04:0xF08]
        finally: os.close(fd)
    except (OSError, ValueError): return False
    return note[:3] == b"\x34\x99\xBA" and note[3] > 0

def list_stop():
    """the list and start.sh, which would start it again. start.sh leads a group of its own"""
    start = os.path.join(A.DIR, "start.sh"); own = os.getpgrp()
    for sig, seconds in ((signal.SIGTERM, 4), (signal.SIGKILL, 2)):
        for pid, words in commands():
            if start not in words: continue
            try:
                group = os.getpgid(pid)
                os.killpg(group, sig) if group != own else os.kill(pid, sig)
            except OSError: pass
        if wait(lambda: not A.listing(), seconds): return
def list_start():
    os.sched_setaffinity(0, range(os.cpu_count()))      # MiSTer gives a script one core, and the list would keep to it until a restart
    subprocess.Popen(["sh", os.path.join(A.DIR, "start.sh")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

def sam_runs(): return any(os.path.basename(w) in SAM_RUNS for _, words in commands() for w in words[:2])
def sam(what):
    """Super Attract Mode would load games over the list"""
    try: subprocess.run(["bash", SAM, what], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, start_new_session=True)
    except (OSError, subprocess.SubprocessError): pass

def unlock(): open(A.UNLOCK, "w").close()
def unlocked(): return os.path.exists(A.UNLOCK)
def ours_runs(): return A.running_file().split(" (deleted)")[0] == os.path.realpath(A.MAIN)
def at_menu():
    try:
        with open(CORE) as f: return f.read().strip() == "MENU"
    except OSError: return False

def cant():
    """why it can't open, in lines that fit the script screen, or none"""
    if not A.whole() or not os.path.exists(os.path.join(A.DIR, "menu.ini")): return "TATE Arcade is not installed, or a file\nis damaged. Run rt-tate-setup and press\nInstall."
    if os.path.exists(A.SWAP): return "An update of TATE Arcade was cut off.\nRun rt-tate-setup and press Install."
    if not os.path.exists(A.INI): return "MiSTer.ini was not found."
    if A.old_menu_core(): return "MiSTer's menu core is too old.\nRun update_all first."
    if not A.ini_has(A.ini_own()) and not os.path.exists(A.OPEN_INI): return "Run rt-tate-setup and press Install."
    if other_ini(): return "MiSTer uses another .ini file now.\nPick the main one in MiSTer's menu,\nthen try again."
    return ""

def answer(text):
    with open(ANSWER + ".new", "w") as f: f.write(text)
    os.replace(ANSWER + ".new", ANSWER)

STARTED = "/tmp/kiosk_started"          # MiSTer_kiosk shows the "starting" page and starts the list when this isn't there
def keep(new=False):
    """opens the list, and with "Start at power-on" off stays until it is left. new: Install has changed it, one that runs starts again"""
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    lock = open(A.OPEN_LOCK, "w")
    def mine():
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); return True
        except OSError: return False
    if not wait(mine, 0 if not unlocked() else MAIN_WAIT): answer("TATE Arcade is open already."); return
    A.ini_lift()        # one left behind by a part that was killed
    why = cant()
    if why: answer(why); return
    fixed = A.ini_has(A.ini_own()); had_sam = sam_runs()
    if had_sam: sam("stop")
    if new or not fixed or not ours_runs(): list_stop()       # one that ran from power-on until the option was turned off
    try:
        if not fixed: A.ini_lay()
        for note in (A.UNLOCK, "/tmp/kiosk_alive") + ((STARTED,) if not A.listing() else ()):
            if os.path.exists(note): os.remove(note)
        if not ours_runs(): A.picture_forget()
        console(); sent = wait(load_menu, 5)
        ok = sent and wait(ours_runs, MAIN_WAIT)
    except OSError as e: print(e); ok = False
    if ok and not wait(A.listing, 5 if fixed else 0): list_start()
    answer("ok" if ok else "MiSTer did not change over to\nTATE Arcade. Nothing was changed.")
    if fixed:
        if not ok: unlock()
        return
    try:
        if ok: watch()
    finally: leave(had_sam)

def watch():
    """until the list was left (Start held, or Esc and Y), ended or hangs: each of them leaves the file that unlocks MiSTer's menu"""
    gone = None; edited = None; now = time.monotonic
    while not unlocked():
        time.sleep(.5)
        gone = None if ours_runs() else gone or now()
        if gone and now() - gone > GONE_WAIT: return
        if not A.ini_laid(): continue
        change = A.ini_edited()
        if not change: edited = None
        elif not edited or edited[0] != change: edited = change, now()
        elif now() - edited[1] >= SETTLED: A.ini_lift(); A.ini_lay(); edited = None      # onto the card at once: a power cut would lose it
    time.sleep(1)       # the list gives the screen and the keyboard back

def turned_on():
    try: return A.ini_has(A.ini_own())
    except OSError: return False

def leave(had_sam):
    """MiSTer as it was. A game that is still up stays: the next one, or the menu, comes with MiSTer's own program"""
    A.ini_lift(); unlock(); list_stop(); unlock(); console()
    first = True
    while not wait(A.own_runs, 0 if first else 2):       # longer than a change of the program takes
        if turned_on(): return      # Install turned "Start at power-on" on meanwhile: this main program is the right one, and SAM stays off
        first = False
        if at_menu() and os.path.exists(A.MAIN):        # after Remove, loading the menu would restart the MiSTer
            load_menu()
            if wait(A.own_runs, MAIN_WAIT): break
        time.sleep(1)
    if had_sam and not turned_on(): sam("start")

def main():
    if sys.argv[1:2] == ["keep"]: return keep("new" in sys.argv)
    if os.path.exists(ANSWER): os.remove(ANSWER)
    print("Opening TATE Arcade...", flush=True)
    with open(LOG, "w") as log: subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), "keep"] + sys.argv[1:], stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    if not wait(lambda: os.path.exists(ANSWER), 2 * MAIN_WAIT + 15): print("It takes too long. Restart the MiSTer."); return 1
    with open(ANSWER) as f: text = f.read()
    if text != "ok": print("\n" + text + "\n"); return 1

if __name__ == "__main__": sys.exit(main())
