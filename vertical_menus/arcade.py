"""TATE Arcade's lines in MiSTer.ini and linux/user-startup.sh, and what it needs from the MiSTer.

The lines are text in, text out: vm.py reads and writes the files, inside its own record, backup and Remove. Taking the lines out
gives each file back byte for byte."""
import fcntl, hashlib, json, os, re, signal, struct, subprocess, sys, time, zipfile

ROOT = os.environ.get("VM_ROOT", "/media/fat")
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tate_arcade")
MAIN = os.path.join(DIR, "MiSTer_kiosk")         # MiSTer's main program with its menu locked (source: see THIRD-PARTY.md)
MAIN_OLD = MAIN + ".old"                         # the one that runs, while a newer one has its place (put_file)
FILES = ("MiSTer_kiosk", "start.sh", "menu.py", "screen.py", "controls.py", "games.py", "pictures.py", "fetch_pictures.py",
         "looks/neon.py", "font8x8.bin")          # what every version has: an older one stays in use while the newest can't be downloaded
THEMED = ("layouts.py", "theme.py", "looks/sunset.py", "looks/playtime.py", "looks/seventies.py", "looks/cellophane.py",
          "looks/maze.py")                       # what a version with layouts and themes has besides
# what menu.ini can name, the default first: layouts.LAYOUTS, the modules in looks/ and controls.REPEATS
PICKS = {"arcade_layout": {"list": "List", "showcase": "Showcase", "letters": "Letters", "numbers": "Numbers", "marquee": "Marquee", "closeup": "Close-up"},
         "arcade_look": {"neon": "Neon", "sunset": "Sunset", "playtime": "Playtime", "seventies": "Seventies", "cellophane": "Cellophane", "maze": "Maze"},
         "arcade_repeat": {"normal": "Normal", "slow": "Slow", "fast": "Fast", "off": "Off"}}
# attract mode: what menu.ini can say (without "arcade_"), as (the default, every value). The timers are in minutes, 0: never
ATTRACT = {"arcade_attract": (False, (False, True)), "arcade_attract_start": (5, (1, 2, 5, 10, 15, 30)), "arcade_attract_change": (3, (1, 2, 3, 5, 10)),
           "arcade_attract_resume": (5, (5, 10, 15, 30, 0)), "arcade_attract_left": (True, (False, True)), "arcade_attract_sound": (False, (False, True))}
LIST = os.path.join(DIR, "list.zip")             # its games when there is no menu folder (vm.list_made)
SWAP = os.path.join(os.path.dirname(DIR), ".arcade_swap")      # while a newer version is put in place: vm.unpack's record of the one from before
STOPPED = os.path.join(DIR, "stopped.txt")       # start.sh: why the list ended, until the next power-on
UNLOCK = "/tmp/kiosk_unlock"                     # while it exists the main program opens MiSTer's menu
INI = os.path.join(ROOT, "MiSTer.ini")
OPEN_INI = os.path.join(DIR, "open.ini")         # "Start at power-on" off: the lines for MiSTer.ini, for arcade_open.py
OPENER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "TATE_Arcade.sh")      # its entry in MiSTer's Scripts menu. MiSTer can't start one with a space in its name
SAFE = os.path.join(os.path.dirname(DIR), "safe_restart.py")      # stops the menu's core before every restart
MAIN_PATH = os.path.relpath(MAIN, ROOT).replace(os.sep, "/")

# ---------------------------------------------------------------- MiSTer.ini
INI_A, INI_B = "; >>> TATE Arcade (added by Scripts/rt-tate-setup.sh)", "; <<< TATE Arcade"
# The [Menu] lines for each menu picture (vm.arcade_picture). None of them can make a 15 kHz picture 31 kHz: the menu core's own
# picture is 15 kHz unless the user's MiSTer.ini doubles it, and a 31 kHz scaler picture stays the user's own.
MENU_LINES = {
    "core": ("vga_scaler=0", "direct_video=0"),                             # the menu core's own picture, 15 or 31 kHz as it is
    "15": ("vga_scaler=0", "forced_scandoubler=0", "direct_video=0"),       # a 15 kHz scaler picture: the menu core's 15 kHz takes its place
    "31": ("fb_size=1", "direct_video=0"),                                  # a 31 kHz scaler picture: used as it is
    "hdmi": ("fb_size=1",),                                                 # an HDMI screen turned on its side: the user's own mode
    "direct": ("fb_size=1",),                                               # direct_video=1: MiSTer sends the menu as a 15 or 31 kHz picture over HDMI
}
OSD_ROTATE = {"cw": 1, "ccw": 2}                 # MiSTer's own messages, also the bar while Start is held, upright on an HDMI screen turned that way
_INI = re.compile(r"(?:\r?\n)*[ \t]*; >>> TATE Arcade[^\r\n]*(?:\r?\n(?:\[MiSTer\]|\[Menu\]|main=[^\r\n]*/MiSTer_kiosk|(?:fb_terminal|osd_rotate|fb_size|vga_scaler|forced_scandoubler|direct_video)=\d))*"
                  r"(?:\r?\n; <<< TATE Arcade[^\r\n]*)?")
_LOST = re.compile(r"^main=[^\r\n]*/tate_arcade/MiSTer_kiosk(?:\r?\n|$)|^; <<< TATE Arcade[^\r\n]*(?:\r?\n|$)", re.M)      # a marker was deleted by hand

def ini_block(eol, picture, osd=0, auto=False):
    """osd: the osd_rotate line to add, 0 for none. auto: direct_video=2, the lines have to suit direct video too"""
    menu = ("fb_size=1",) + tuple(l for l in MENU_LINES[picture] if l not in ("fb_size=1", "direct_video=0")) if auto else MENU_LINES[picture]
    main = (f"main={MAIN_PATH}", f"fb_terminal={1 if picture in ('hdmi', 'direct') else 2}") + ((f"osd_rotate={osd}",) if osd else ())
    return eol.join((INI_A, "[MiSTer]") + main + ("[Menu]",) + menu + (INI_B,))
def ini_has(text): return bool(_INI.search(text) or _LOST.search(text))
def ini_without(text): return _LOST.sub("", _INI.sub("", text))

# With "Start at power-on" off, arcade_open.py lays a copy of MiSTer.ini that has the lines over it, in memory, while the list is
# open: LAID is that copy, and beside it are MiSTer.ini as it is on the card (.own) and the copy as it was made (.made).
LAID = "/tmp/kiosk_ini"
def _bytes(p):
    with open(p, "rb") as f: return f.read()

def ini_laid():
    """the copy is over MiSTer.ini now"""
    try: return os.path.samefile(INI, LAID)
    except OSError: return False

def ini_own():
    """MiSTer.ini as it is on the card"""
    return _bytes(LAID + ".own" if ini_laid() else INI).decode("latin-1")

def ini_edited():
    """the time of a change that something else made to the copy, taking it for MiSTer.ini. None: there was none"""
    try: return None if _bytes(LAID) == _bytes(LAID + ".made") else os.stat(LAID).st_mtime_ns
    except OSError: return None

def ini_lay():
    own = _bytes(INI); lines = _bytes(OPEN_INI); eol = b"\r\n" if b"\r\n" in own else b"\n"
    made = own + (b"" if own.endswith(b"\n") or not own else eol) + eol + eol.join(lines.splitlines()) + eol
    for p, data in ((LAID + ".own", own), (LAID + ".made", made), (LAID, made)):
        with open(p, "wb") as f: f.write(data)
    subprocess.run(["mount", "--bind", LAID, INI], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not ini_laid(): raise OSError("MiSTer.ini was not laid over")

def ini_lift():
    """MiSTer.ini is the one on the card again. What was edited in the copy meanwhile goes into it, without our lines"""
    while ini_laid():
        now, own = _bytes(LAID), _bytes(LAID + ".own"); changed = ini_edited() is not None
        if subprocess.run(["umount", INI], stderr=subprocess.DEVNULL).returncode: subprocess.run(["umount", "-l", INI], check=True, stderr=subprocess.DEVNULL)
        text = ini_without(now.decode("latin-1")).encode("latin-1") if changed else own
        if changed and text.strip(b"\0 \r\n\t") and text != _bytes(INI):
            with open(INI + ".tmp", "wb") as f: f.write(text); f.flush(); os.fsync(f.fileno())
            os.replace(INI + ".tmp", INI)

OPEN_LOCK = "/tmp/kiosk_open.lock"               # arcade_open.py holds it from the start until MiSTer is as it was
def opened():
    try:
        with open(OPEN_LOCK) as f: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return False
    except FileNotFoundError: return False
    except OSError: return True

def close_wait():
    """opened from Scripts and told to close: until MiSTer runs its own program again, which it can't once the files are gone"""
    end = time.monotonic() + 40; menu = time.monotonic()
    while opened() and time.monotonic() < end:
        if at_menu(): menu = time.monotonic()
        elif time.monotonic() - menu > 5: return        # a game is up: that takes as long as somebody plays
        time.sleep(.3)

# ---------------------------------------------------------------- its entry in the Scripts menu
OPENER_MARK = "# TATE Arcade (added by Scripts/rt-tate-setup.sh)"
def opener_text():
    return (f'#!/bin/sh\n{OPENER_MARK}: opens its game list\nf="{os.path.join(os.path.dirname(DIR), "arcade_open.py")}"\n'
            '[ -f "$f" ] || { echo "Run rt-tate-setup and press Install."; exit 1; }\nexec python3 -B "$f"\n')

def opener_ours():
    """the entry is there and is this script's, whatever version wrote it"""
    try: return OPENER_MARK.encode() in _bytes(OPENER)[:200]
    except OSError: return False

def opener_ok():
    try: return _bytes(OPENER) == opener_text().encode()
    except OSError: return False

# ---------------------------------------------------------------- user-startup.sh
NEW_STARTUP = "#!/bin/sh\n"
_LINE = r'\[ "\$1" = (?:start \][^\n]*/tate_arcade/start\.sh|stop \][^\n]*/safe_restart\.py)[^\n]*'
_START = re.compile(rf"\n# >>> TATE Arcade[^\n]*(?:\n{_LINE})*(?:\n# <<< TATE Arcade[^\n]*)?(?:\n|$)")
_START_LOST = re.compile(rf"^(?:{_LINE}|# <<< TATE Arcade[^\n]*)(?:\n|$)", re.M)      # a marker was deleted by hand
_BEFORE = re.compile(r"\A(?:[ \t]*(?:#[^\n]*)?(?:\n|\Z))*\Z")            # comments and empty lines only: anything else can keep the lines after it from running
_SAM = re.compile(r"^(?=[^#\n]*MiSTer_SAM_init)", re.M)
PAUSED = "# paused by TATE Arcade: "

def startup_block():
    return (f'\n# >>> TATE Arcade (added by Scripts/rt-tate-setup.sh)\n[ "$1" = start ] && if [ -f "{DIR}/start.sh" ]; then '
            f'setsid sh "{DIR}/start.sh" < /dev/null > /dev/null 2>&1 & else touch {UNLOCK}; fi\n'
            f'[ "$1" = stop ] && [ -f "{SAFE}" ] && python3 -B "{SAFE}" stop < /dev/null > /dev/null 2>&1\n# <<< TATE Arcade\n')

def startup_without(text):
    """the file without TATE Arcade: SAM's start line counts again. One that SAM wrote again meanwhile takes the paused one's place"""
    def gap(hit):       # the file had no line end before the block and got lines after it since: they stay on lines of their own
        return "\n" if hit.start() and text[hit.start() - 1] != "\n" and hit.end() < len(text) else ""
    out = []; lines = _START_LOST.sub("", _START.sub(gap, text)).splitlines(True); live = {l.strip() for l in lines}
    for l in lines:
        if l.startswith(PAUSED):
            l = l[len(PAUSED):]
            if l.strip() in live: continue
        out.append(l)
    return "".join(out)

def startup_with(text):
    """the file with TATE Arcade's block, and SAM paused: only one of them can open at power-on. The block is at the top: another
    tool's line that ends the file, has an error or never finishes would keep the list from starting"""
    text = _SAM.sub(PAUSED, startup_without(text))
    i = (text.find("\n") + 1 or len(text)) if text.startswith("#!") else 0
    return text[:i] + startup_block() + text[i:]

def startup_ok(text):
    """the block is there with nothing before it that could stop it, and SAM is paused. What other programs added after it doesn't matter"""
    before, block, _ = text.partition(startup_block())
    return bool(block) and bool(_BEFORE.match(before)) and not _SAM.search(text)

# ---------------------------------------------------------------- what is there
def programs():
    """the files it runs from: FILES, and the modules that only newer versions have"""
    more = [sub + f for sub in ("", "looks/") for f in sorted(os.listdir(os.path.join(DIR, sub))) if f.endswith(".py")]
    return [os.path.join(DIR, *f.split("/")) for f in dict.fromkeys(FILES + tuple(more))]

def imports(name, module):
    try:
        with open(os.path.join(DIR, *name.split("/")), "rb") as f: return re.search(rb"^(?:import|from) %s\b" % module, f.read(), re.M) is not None
    except OSError: return False

def themed():
    """the program here knows layouts and themes. An older one has its one list in looks/neon.py"""
    return imports("menu.py", b"layouts")

def attracts():
    """the program here has attract mode, and its main program is one that tells when the controls are used"""
    try:
        with open(MAIN, "rb") as f: return imports("menu.py", b"attract") and b"/tmp/kiosk_input" in f.read()
    except OSError: return False

def holds():
    """the program here can open MiSTer's menu when Start is held in the list"""
    try:
        with open(os.path.join(DIR, "menu.py"), "rb") as f: return b"hold_menu" in f.read()
    except OSError: return False

def coins():
    """the program here can put a coin in when Start is pressed, its main program too"""
    try:
        with open(MAIN, "rb") as f, open(os.path.join(DIR, "menu.py"), "rb") as g: return b"/tmp/kiosk_start_coin" in f.read() and b"start_coin" in g.read()
    except OSError: return False

def repeats():
    """the program here can repeat a held stick at more than one speed"""
    try:
        with open(os.path.join(DIR, "controls.py"), "rb") as f: return b"REPEATS" in f.read()
    except OSError: return False

def lists():
    """the program here can start games without a menu folder, and its main program sets their flip"""
    try:
        with open(MAIN, "rb") as f: return os.path.getsize(os.path.join(DIR, "copies.py")) > 0 and b"<kiosk_flip>" in f.read()
    except OSError: return False

def here():
    """the program is there, and no update of it was cut off"""
    return whole() and not os.path.exists(SWAP)

def whole():
    """every file is there, none is empty, the list and its looks fit together and the main program is complete: MiSTer can't start
    from a zero-filled one or a part of one"""
    try:
        with open(MAIN, "rb") as f: head = f.read(52)
        end = struct.unpack_from("<I", head, 32)[0] + struct.unpack_from("<H", head, 46)[0] * struct.unpack_from("<H", head, 48)[0] if len(head) == 52 else 0
        whole = head[:4] == b"\x7fELF" and head[4] == 1 and os.path.getsize(MAIN) >= end > 0        # the table of its sections is the last part of the file
        more = [os.path.join(DIR, *f.split("/")) for f in (THEMED if themed() else ()) + tuple(name + ".py" for name in ("attract", "dark") if imports("menu.py", name.encode()))]
        return whole and themed() == imports("looks/neon.py", b"theme") and all(os.path.getsize(p) for p in programs() + more)
    except OSError: return False

def main_sum():
    with open(MAIN, "rb") as f: return hashlib.sha256(f.read()).hexdigest()

def for_hdmi():
    """the program here is one that can draw on an HDMI screen"""
    try:
        with open(os.path.join(DIR, "screen.py"), "rb") as f: return b"hdmi" in f.read()
    except OSError: return False

def follows_direct():
    """the program here can run with direct_video=2: its main program tells what it picked, and the list follows that"""
    try:
        with open(MAIN, "rb") as f, open(os.path.join(DIR, "menu.py"), "rb") as p: return all(b"/tmp/kiosk_direct_video" in x.read() for x in (f, p))
    except OSError: return False

def running_file():
    """the file of the main program that runs, "" when that isn't TATE Arcade's"""
    for pid in os.listdir("/proc") if os.path.isdir("/proc") else ():
        if not pid.isdigit(): continue
        try: exe = os.readlink(f"/proc/{pid}/exe")
        except OSError: continue
        if os.path.basename(exe).startswith("MiSTer_kiosk"): return exe
    return ""

def own_runs():
    """MiSTer runs its own main program. Both this and running() are off for a moment while a core is loaded"""
    want = os.path.realpath(os.path.join(ROOT, "MiSTer"))
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if os.readlink(f"/proc/{pid}/exe").split(" (deleted)")[0] == want: return True      # a newer one may have taken its place (update_all)
        except OSError: pass
    return False

def running():
    """"yes" while MiSTer runs as TATE Arcade's program, "old" when that file was removed since, else "" """
    exe = running_file()
    return "" if not exe else "old" if exe.endswith(" (deleted)") else "yes"

PICTURE = "/tmp/kiosk_picture"      # MiSTer_kiosk's note: the size of the list's screen. With it that is shown again while the menu loads

def picture_forget():
    """The program from before an update loads the menu, then goes over to the new one, which resets the menu's core once more. When the core
    shows the list's screen by then, it never reads it again: black on a CRT until a restart. Without the note it shows that only later"""
    try: os.remove(PICTURE)
    except OSError: pass

def put_file(new, path):
    """a file of an update takes its place. MiSTer starts its main program again from its own file at each game, and restarts as a
    whole when that is gone: so the one that runs keeps its file, under another name, and goes over to the new one at the next game"""
    aside = path == MAIN and running_file() == os.path.realpath(MAIN)
    if aside: os.replace(MAIN, MAIN_OLD); picture_forget()
    try: os.replace(new, path)
    except OSError:
        if aside: os.replace(MAIN_OLD, MAIN)      # a full or failing card: never without a main program
        raise

def listing():
    """the list's own program runs. It stops when the list failed three times in a row"""
    start = os.path.join(DIR, "start.sh").encode()
    for pid in os.listdir("/proc") if os.path.isdir("/proc") else ():
        if not pid.isdigit(): continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f: words = f.read().split(b"\0")
        except OSError: continue
        if start in words: return True
    return False

def up_to_date():
    """the list that runs has the settings Install wrote last. It takes new ones when MiSTer loads its menu again"""
    try:
        with open(os.path.join(DIR, "menu.ini"), "rb") as new, open("/tmp/kiosk_settings", "rb") as own: return new.read().strip() == own.read().strip()
    except OSError: return False

def list_lost():
    """the list that runs has the games of a menu folder that is gone: none of them can start"""
    try:
        with open("/tmp/kiosk_settings", encoding="utf-8") as f: place = re.search(r"^games = (.*)$", f.read(), re.M)
        return bool(place) and not os.path.exists(place.group(1))
    except OSError: return os.path.exists(LIST)      # a version that doesn't tell: it knows menu folders only

def list_renew():
    """a list that lost its games starts again, with the new ones. In the menu MiSTer first loads that again: it reads MiSTer.ini then.
    Not after Remove: without its main program, loading the menu would restart the MiSTer"""
    if not os.path.exists(MAIN) or not on_screen() or not list_lost(): return
    try:
        if at_menu():
            core = "/tmp/CORENAME"; before = os.stat(core).st_mtime_ns; end = time.monotonic() + 10
            fd = os.open("/dev/MiSTer_cmd", os.O_WRONLY | os.O_NONBLOCK)
            try: os.write(fd, b"load_core menu.rbf\n")
            finally: os.close(fd)
            while os.stat(core).st_mtime_ns == before and time.monotonic() < end: time.sleep(.2)
    except OSError: pass
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f: words = f.read().split(b"\0")
            if b"menu.py" in words and os.path.samefile(f"/proc/{pid}/cwd", DIR): os.kill(int(pid), signal.SIGTERM)      # start.sh starts it again
        except OSError: pass

def at_menu():
    """no game is up"""
    try:
        with open("/tmp/CORENAME") as f: return f.read().strip() == "MENU"
    except OSError: return True

def on_screen():
    """the list has the screen. It draws only what changes, so a page drawn over it stays until it is put back"""
    return not os.path.exists(UNLOCK) and bool(running()) and listing()

# ---------------------------------------------------------------- preview pictures (tate_arcade/fetch_pictures.py gets them)
PICTURES_LOCK = "/tmp/tate_pictures.lock"        # holds the process number of the program that gets them

def pictures_stop():
    """stop getting pictures. That program first saves the ones it has, which takes a few seconds"""
    try:
        with open(PICTURES_LOCK) as f: pid = int(f.read())
        def runs():
            with open(f"/proc/{pid}/cmdline", "rb") as f: return b"fetch_pictures.py" in f.read()
        if runs(): os.kill(pid, signal.SIGTERM)
        end = time.monotonic() + 30
        while runs() and time.monotonic() < end: time.sleep(.2)
    except (OSError, ValueError): pass

def pictures_start():
    """get the missing pictures in the background. It goes on after Install, and after a restart (start.sh)"""
    pictures_stop()
    subprocess.Popen([sys.executable, "-B", os.path.join(DIR, "fetch_pictures.py")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)

def first_page():
    """the page that shows from power-on until the list is there, in the layout and theme of menu.ini. Without it the screen is black"""
    page = os.path.join(DIR, "first_page.py")
    if not os.path.exists(page): return
    try: subprocess.run([sys.executable, "-B", page], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.SubprocessError): pass

def pictures_count():
    """(pictures here, pictures the list can show)"""
    try:
        with open(os.path.join(DIR, "games.json"), encoding="utf-8") as f: want = {d[4] for d in json.load(f).values()} - {None, ""}
    except (OSError, ValueError): return 0, 0
    try:
        with zipfile.ZipFile(os.path.join(DIR, "games.zip")) as z: return len(want & set(z.namelist())), len(want)
    except (OSError, zipfile.BadZipFile): return 0, len(want)

def main_version(path):
    """the date in a MiSTer main program (YYMMDD), "" when it holds none"""
    try:
        with open(path, "rb") as f: hit = re.search(rb"\$VER:(\d{6})", f.read())
    except OSError: return ""
    return hit.group(1).decode() if hit else ""

def newer_mister():
    """(MiSTer's own version, TATE Arcade's) when update_all brought a MiSTer newer than the program TATE Arcade runs, else None"""
    own, ours = main_version(os.path.join(ROOT, "MiSTer")), main_version(MAIN)
    return (own, ours) if own and ours and own > ours else None

# the menu core shows the list from its 2026-10-10 release on: the releases before it, as {size: start of the git blob hash}
OLD_MENU_CORES = {
    2433568: "c16d3975af", 2417476: "82762b76d5", 2422572: "7ef076194a", 2463972: "65518d636d", 2090688: "00909dcec1",
    2194296: "3c881aed1f", 2117620: "21778d24ea", 2147248: "4158ea5f1d", 2119012: "6fa105fa1f", 2146812: "b50ce74720",
    2166528: "09b8f9f540", 2140708: "2e154b9d5b", 2157900: "dc888bf720", 2348152: "e62acffa47", 2369236: "2696427a0a",
    2391772: "204e1d5df4", 2354128: "dfca3d02c9", 2384348: "2624348307", 2370112: "a401dca635", 2357648: "8fd356469d",
    2378840: "b175a42068", 2357744: "a6364cbba1", 2388280: "e14ded1ef6", 2391308: "253a9ae9d8", 2405916: "8105ef5680",
    2387700: "b5e78d66b5", 2402336: "a7111ef143", 2404100: "42b4433646", 2405576: "58d4fba5d7", 2419164: "89c675adb9",
    2426368: "0f315bd09f", 2399864: "49722d57f9", 2421792: "21eaf1ffb9", 2429916: "a53aac5388", 2398284: "8ddf71a7a3",
    2467916: "9b40d2450e", 2438576: "324b7e629e", 2484588: "e8c6c559c9", 2453116: "dbf0391f2a", 2447412: "85885e4202",
    2492464: "c8f1baf61b", 2463572: "75c4707082", 2462984: "a3be26578d", 2476748: "a2987d3b19", 2503988: "da852b5fff",
    2452588: "a7e9199273", 2460792: "e978485ea8",
}

def old_menu_core():
    """True when menu.rbf is missing or a release that can't show the list"""
    path = os.path.join(ROOT, "menu.rbf")
    try: size = os.path.getsize(path)
    except OSError: return True
    if size not in OLD_MENU_CORES: return False
    with open(path, "rb") as f: data = f.read()
    return hashlib.sha1(b"blob %d\0" % size + data).hexdigest().startswith(OLD_MENU_CORES[size])
