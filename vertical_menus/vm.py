#!/usr/bin/env python3
"""Worker for rt-tate-setup.sh: builds the "_[ TATE CW ]" / "_[ TATE CCW ]" arcade menus, top-level folders
in the MiSTer main menu next to _Arcade. Each has a "cores" link to _Arcade/cores (the menu doesn't show
it): the MiSTer looks for an MRA's core in <first _folder>/cores, as for Arcade Organizer's folders.

"python3 vm.py help" lists the commands.

Each menu has the games that show upright (as they are, or turned by the game's DIP switch or
the core's flip, or the game's own test-menu flip saved in its EEPROM), and an "_Organized/_9 Other vertical games" folder with the ones that would show upside
down (no flip, needs the scaler option, or not tested yet).

"Hide other games" moves everything in _Arcade but its cores (other games, _alternatives, _Organized, ...)
into _Arcade/.vm-hidden, which the MiSTer menu doesn't show. Every move is in the manifest; revert
(or unticking it) moves them back. If update_all puts a hidden file back meanwhile, its copy is
the newer one and is kept.

"Only games with ROMs" (tick romcheck: a first Install ticks it): games whose ROM zips, ROMs (by CRC) or CHDs aren't on
this MiSTer go to Other / Missing ROMs (missing_roms_<menu>.txt says what each lacks); zip lists cached in
romcheck_cache.json. Entries with a zip in games.csv column need_zip are checked at every Install, with or without the tick.

"Modified core files" (tick modcores, on unless unticked; in Options, Cores and fixes): some games only turn with cores we modified to
add a screen flip, each flipping the picture as close as possible to how the original game hardware did it.
Where a board never had a flip, a core can only add one: such cores are marked "additional functionality over
the original hardware" (listed in cores/EXTRA.txt and the README; none in this version).
Those cores are in Scripts/vertical_menus/cores; the changes were sent to each core's
developer and may or may not be accepted. When an official core gets the flip, its modified core is taken out
of this script. With the tick, the cores the menus use are copied to _Arcade/cores (never over a file that is
there; Remove deletes only the ones it copied). Without it, each such game uses the stock core: the scaler
where that works and the scaler option is on, else the Other folder.

"Modified MRAs" (tick mras, on unless unticked): our own MRAs on official cores. Off: left out, the official MRAs are used as they are.
"Frame-buffer flip cores" (tick fbflips, on unless unticked; only with "Modified core files"): some boards
never had a screen flip, and for some of them the only way was to store the picture in a frame buffer and send it out
reversed (games.csv flip_impl "framebuffer": a store used only for the flip, the picture is one frame late; not "scanout" or
"corestore", where the system or the official core already has the store and it is only read backwards). Unticked, those games use their stock-core
fallback like the modified cores are off (the scaler or the Other folder).

Every file and ini line it makes is listed in the manifest, so revert removes exactly that.
It never edits files that update_all / downloader own (it only moves them when hiding), never
touches MRAs' own .dip/.CFG settings, and keeps a copy of MiSTer.ini before changing it.
Set VM_ROOT to test against another folder than /media/fat.
"""
import collections, copy, csv, errno, functools, hashlib, json, os, re, shutil, sys, threading, time
import arcade, mracopy, mraknown, romfiles
from mracopy import mra_tag, nocom, sub1

ROOT = os.environ.get("VM_ROOT", "/media/fat")
HERE = os.path.dirname(os.path.abspath(__file__))
ARC = os.path.join(ROOT, "_Arcade")
HID = os.path.join(ARC, ".vm-hidden")
CFG = os.path.join(ROOT, "config")
NVR = os.path.join(CFG, "nvram")
_ONCE = None
def once(key, work):
    """what several steps of an Install ask for is worked out the first time only. Elsewhere, and after look_anew: each time"""
    if _ONCE is None: return work()
    if key not in _ONCE: _ONCE[key] = work()
    return _ONCE[key]
def look_anew(on=True):
    """an Install starts (on), has changed files that the answers of once and the listed folders are about (on), or is over"""
    global _ONCE
    _ONCE = {} if on else None; look_once(on)
    if on: look_again()
NVSRC = os.path.join(HERE, "nvram")     # <setname>.nvm: the game's EEPROM with its own test-menu flip set
def nv_src(g):
    """<setname>__<core>.nvm when two cores share a setname (Detana: jtriders 2176 bytes, ffblswhstl 128), else <setname>.nvm"""
    p = os.path.join(NVSRC, f"{g['setname']}__{g['core']}.nvm")
    return p if is_file(p) else os.path.join(NVSRC, g["setname"] + ".nvm")
# md5s of .nvm templates we shipped by mistake: a copy of ours still byte-identical to one of these is replaced
# (the Air Gallet regional sets had got the Europe save)
NV_SUPERSEDED = {"agalleth": {"74ebe797dba33c21"}, "agalletj": {"74ebe797dba33c21"}, "agalletk": {"74ebe797dba33c21"},
                 "agallett": {"74ebe797dba33c21"}, "agalletu": {"74ebe797dba33c21"}}
NVBK = os.path.join(HERE, "backups")    # nvram-<time>.tgz: save files (config/nvram) before we replace or remove any
NVBK_KEEP = 5
def nv_per_core():
    """the setnames that have a save for one core only; the setup lists the folder once (look_once)"""
    s = _LOOK["dirs"].get("nvram")
    if s is None:
        s = {f[:x.start()] for f in os.listdir(NVSRC) for x in re.finditer("(?=__)", f)}
        if _LOOK["on"]: _LOOK["dirs"]["nvram"] = s
    return s
def nv_verified(g):
    """only a save tested on a CRT for this setname on this core (games.csv cw_source 'tested'); a <setname>__<core>.nvm
    is for that core only, a plain <setname>.nvm not for a core that has its own <setname>__<core>.nvm"""
    if g.get("cw_source") != "tested": return False
    p = nv_src(g)
    if not is_file(p): return False
    if os.path.basename(p) == g["setname"] + ".nvm":     # per-core saves exist for this setname, none for this core
        return g["setname"] not in once("nvram", nv_per_core)
    return True
def start_save(g, menu):
    """nvram/cw.<setname>.<core>.nvm: a save with the flip OFF for a game that is upright as it is, but stops at a first-start
    notice ("TIP", "WARNING ... EXIT = 1P START") until P1 Start when its NVRAM is blank (Namco System 2); else None"""
    p = os.path.join(NVSRC, f"{menu}.{g['setname']}.{g['core']}.nvm")
    return p if not g["mra"].startswith("@own/") and is_file(p) else None
def nv_backup(paths, why):
    """copy these save and settings files (those that exist) into backups/nvram-<time>.tgz, keep the newest NVBK_KEEP; returns the file.
    When an old one is about to go, what only the backups still hold (changed settings waiting for Put back, played saves of a
    game not in the menu now) is carried over into the new one first"""
    import tarfile, io
    paths = [x for x in paths if os.path.isfile(x)]
    if not paths: return None
    global _nvsaved; carry = []
    if len(_nv_list(NVBK)) >= NVBK_KEEP:
        nv_saved(paths[0]); mine = {os.path.relpath(x, ROOT).replace(os.sep, "/") for x in paths}       # (fills _nvsaved)
        carry = [(n, b) for n, b in _nvsaved.items() if n not in mine and not os.path.exists(os.path.join(ROOT, n))]
    os.makedirs(NVBK, exist_ok=True)
    t = time.strftime("%Y%m%d-%H%M%S"); bk = os.path.join(NVBK, f"nvram-{t}.tgz"); i = 1
    while os.path.exists(bk): i += 1; bk = os.path.join(NVBK, f"nvram-{t}-{i}.tgz")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for x in paths: tf.add(x, arcname=os.path.relpath(x, ROOT))
        for n, b in carry:
            i_ = tarfile.TarInfo(n); i_.size = len(b); i_.mtime = int(time.time()); tf.addfile(i_, io.BytesIO(b))
    put_atomic(bk, buf.getvalue())      # whole and on the storage before any of the files is deleted
    try:
        with open(NVBK_ORDER, "a") as f: f.write(os.path.basename(bk) + "\n")       # the order they were made in (the clock can be wrong)
    except OSError: pass
    for old in _nv_list(NVBK)[NVBK_KEEP:]:
        if old != bk: os.remove(old)         # never the one just made
    _nvsaved = None
    ulog(f"{why}: {len(paths)} save and settings files backed up to {os.path.relpath(bk, ROOT)}")
    return bk
NVBK_ORDER = os.path.join(NVBK, "order.txt")
NVBK_KEPT = os.path.join(CFG, "vertical_menus-backups")    # Remove everything moves the backups here (they outlive the script)
def nv_backups():
    """our save backups, newest first: by the order they were made (order.txt), not by date (a MiSTer without network time
    can start in an earlier year); older ones not in order.txt after those, by date. Then the ones Remove
    everything kept in config/vertical_menus-backups (older than any in backups/), so a new download finds them too"""
    return _nv_list(NVBK) + _nv_list(NVBK_KEPT)
def _nv_list(d):
    if not os.path.isdir(d): return []
    have = {f for f in os.listdir(d) if f.startswith("nvram-") and f.endswith(".tgz")}
    try: order = [l.strip() for l in open(os.path.join(d, "order.txt")) if l.strip()]
    except OSError: order = []
    known = list(dict.fromkeys(f for f in reversed(order) if f in have))
    rest = sorted(have - set(known), key=lambda f: os.path.getmtime(os.path.join(d, f)), reverse=True)
    return [os.path.join(d, f) for f in known + rest]
def nv_saved(p):
    """the newest backed-up copy of this save or settings file (bytes), or None"""
    import tarfile
    global _nvsaved
    if _nvsaved is None:            # read once: a backup holds hundreds of small files
        _nvsaved = {}
        for bk in nv_backups():
            try:
                with tarfile.open(bk) as tf:
                    for x in tf:
                        if x.isfile() and x.name not in _nvsaved: _nvsaved[x.name] = tf.extractfile(x).read()
            except (OSError, EOFError, tarfile.TarError): continue
    return _nvsaved.get(os.path.relpath(p, ROOT).replace(os.sep, "/"))
_nvsaved = None

# The .CFG and .nvm files an Install creates (one per flipped copy) are in the manifest: "cfgs" (path -> menu) plus what we put in
# them, "cfgdata" (hex, .CFG) or "nvdata" (md5, .nvm). A menu that goes takes them with it only while they are still what we wrote.
# Changed since (options saved in the OSD, a save the game wrote to): kept, unless told to delete those too (--delete-cfg). Every deleted
# one is in the backup; the changed .CFG files are listed in "cfguser", so a later Install can put them back (--cfg-back).
# A file that was there before the Install isn't ours and is never listed: Install sets the game's flip bits in it and leaves
# every other bit. Records from before 2026-12-14 can hold such saves (an
# identical save was taken over) and have no "nvdata": where the origin isn't known, the file always stays.
def origin_known(m, p):
    return p in m.get("cfgdata", {}) if p.lower().endswith(".cfg") else p in m["nvdata"]
def as_written(m, p):
    """this recorded file is one we created, and still byte for byte what we put in it"""
    if not origin_known(m, p): return False
    try: cur = open(p, "rb").read()
    except OSError: return False
    return cur.hex() == m["cfgdata"][p] if p.lower().endswith(".cfg") else md5_bytes(cur) == m["nvdata"][p]
def cfg_changed(m, menu):
    """the .CFG and .nvm files we created for this menu that aren't what we wrote any more"""
    return [p for p, mm in m["cfgs"].items() if mm == menu and os.path.isfile(p) and origin_known(m, p) and not as_written(m, p)]
def drop_cfg(m, ns):
    """a copy that starts from the defaults: our own flip settings from an Install with other ticks (modified cores off) go,
    as long as they are still what we wrote; settings the user saved stay"""
    for p in [p for p in m["cfgs"] if os.path.dirname(p) == CFG and re.fullmatch(re.escape(ns) + r"(_v[0-9a-z]+)?\.CFG", os.path.basename(p), re.I)]:
        try: cur = open(p, "rb").read().hex()
        except OSError: continue
        if cur != m.get("cfgdata", {}).get(p): continue
        os.remove(p)
        del m["cfgs"][p]; m["cfgdata"].pop(p, None)

def cfg_check():
    """per menu: how many of our .CFG files the user changed, and how many changed ones deleted earlier can be put back"""
    m = load_manifest(); adopt_later(m)
    return {menu: {"changed": len(cfg_changed(m, menu)), "back": sum(1 for p, mm in m["cfguser"].items()
            if mm == menu and not os.path.exists(p) and nv_saved(p) is not None)} for menu in DIRS}
def nv_restore(bk=None):
    """put the save files of a backup (default: the newest) back where they are missing; never overwrites one"""
    import tarfile
    bks = nv_backups()
    if bk: bks = [b for b in bks if os.path.basename(b) == os.path.basename(bk)]
    if not bks: say("No save backups found."); return 0
    n = kept = 0
    with tarfile.open(bks[0]) as tf:
        for mem in tf.getmembers():
            dst = os.path.join(ROOT, mem.name)
            if not mem.isfile() or not os.path.realpath(dst).startswith(os.path.realpath(NVR) + os.sep): continue
            if os.path.exists(dst): kept += 1; continue
            os.makedirs(os.path.dirname(dst), exist_ok=True); put_atomic(dst, tf.extractfile(mem).read())
            n += 1
    say(f"{os.path.basename(bks[0])}: {n} save files put back" + (f", {kept} left as they are (already there)" if kept else ""))
    ulog(f"save files put back from {os.path.basename(bks[0])}: {n} (kept {kept} that were there)")
    return n
MODC = os.path.join(HERE, "cores")     # our modified cores (games.csv "modcore"), copied to _Arcade/cores with "Modified core files"
# modified cores that add a flip the original board never had ("additional functionality over the original hardware"):
# one rbf name prefix per line in cores/EXTRA.txt; recorded in the manifest's "rbfs_extra" when copied
def extra_cores():
    p = os.path.join(MODC, "EXTRA.txt")
    return {l.split()[0] for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")} if os.path.exists(p) else set()
SWD = os.path.join(HERE, "switches")    # <setname>.xml: a proven <switches> block (with its DIP list) for an MRA that has none
OWN = os.path.join(HERE, "mra")         # our own MRAs (games.csv mra "@own/<file>"): a set moved to a core that can turn it
INI = os.path.join(ROOT, "MiSTer.ini")
STARTUP = os.path.join(ROOT, "linux", "user-startup.sh")
MAN = os.path.join(HERE, "manifest.json")
SET = os.path.join(HERE, "settings.json")
LAST = os.path.join(HERE, "last_refresh.txt")
ULOG = os.path.join(HERE, "update.log")         # what the update handling did (newest last)
RESTARTS = os.path.join(HERE, "restart_log.txt")       # the restarts TATE Arcade did by itself, and why (tate_arcade/dark.py)
LEARN = os.path.join(HERE, "learned.csv")       # vertical MRAs update_all added since the install, with the fix we could tell
GRP = os.path.join(HERE, "groups.json")        # setname -> measured ~50 Hz refresh / MAME parent / system / buttons that keep their places, why / coins a play takes, where it isn't one / how often Start is pressed after a coin, where a later press would pick something (Install's Hide 50 Hz, Hide alternates, By System, Fix game buttons)
ORG_DIR = "_Organized"                         # in each menu: the By ... folders
NEW_DIR = "_New since last Install"            # in each menu: links to the games that came since the Install before
ALT_STORE = ".Alternates"                      # Hide alternate versions: the hidden ones live here (a dot folder: the MiSTer menu doesn't show it),
                                               # so the Organized folders can still link to them
SEEN = os.path.join(HERE, "seen.json")          # vertical MRAs already in the folders we watch at the last apply
VOLUMES = os.path.join(HERE, "volumes.csv")     # set name, core, 6 dB steps: what brings each measured game near the same loudness
OFFICIAL = os.path.join(HERE, "official_flips.csv")   # official cores known to flip a game we run on a modified core
SCAN_LIMIT = 300                                # seconds: the update check gives up (and changes nothing) after this
DIRS = {"cw": "_[ TATE CW ]", "ccw": "_[ TATE CCW ]"}      # default top-level folders in /media/fat (More settings can rename them)
DIRS_SHORT = {"cw": "the CW menu", "ccw": "the CCW menu"}
NAME_MAX = 24
NAME_BAD = re.compile(r'[\\/:*?"<>|]')
NAME_TAKEN = ("_arcade", "_computer", "_console", "_other", "_utility", "_unstable", "_favorites", "_scripts")
def name_problem(menu, n, other=None):
    """why n can't be the menu's folder name (None when it can)"""
    if not n.startswith("_") or len(n) < 2: return "A folder name starts with _ and has at least one more character."
    if len(n) > NAME_MAX: return f"Up to {NAME_MAX} characters."
    if NAME_BAD.search(n) or n != n.strip() or n.endswith("."): return 'A folder name can\'t have / \\ : * ? " < > | or end with a dot or space.'
    if other and n.lower() == other.lower(): return "The CW and CCW folders need different names."
    if n.lower() in NAME_TAKEN: return f"{n} is a MiSTer folder already. Pick another name."
    return None
def dir_name(menu, s=None):
    """the folder name the menu should have (settings.json "names"; the default when unset or not allowed)"""
    names = (s or settings()).get("names") or {}
    n = names.get(menu) or DIRS[menu]
    other = names.get("ccw" if menu == "cw" else "cw") or DIRS["ccw" if menu == "cw" else "cw"]
    return n if not name_problem(menu, n, other) else DIRS[menu]
TAG = {"cw": "vcw", "ccw": "vccw"}
MARK_A, MARK_B = "; >>> vertical_menus (added by Scripts/vertical_menus.sh)", "; <<< vertical_menus"
_OURSEC = re.compile(r"[ \t]*\[[^\]\r\n]*_vc?cw\][ \t]*$", re.I)     # a section of ours: [<setname>_vcw] / [<setname>_vccw]
_KEYLINE = re.compile(r"[ \t]*[A-Za-z_][\w]*[ \t]*=")
def strip_blocks(text, end=None):
    """MiSTer.ini without our marked blocks, also one whose end marker was deleted: a block takes only blank lines, our own
    [..._vcw] / [..._vccw] sections and their key=value lines (and comments between them), and ends at its end marker or at
    the first other line (a section of the user's stays, whatever the markers say, with the comments just before it).
    The line end before a block goes with it; the file's own last line end stays (end: what the file ended with before
    Install, when the record knows it; else the line end after the block)."""
    lines = arcade.ini_without(text).splitlines(True); out = []; i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith(MARK_B):     # an end marker with no start marker before it: our sections just above it go
            k = top = len(out)
            while k > 0:
                l = out[k - 1].rstrip(CRLF)
                if _OURSEC.match(l): top = k - 1
                elif l.strip() and not (_KEYLINE.match(out[k - 1]) and not l.lstrip().startswith("[")): break
                k -= 1
            if top < len(out):
                del out[top:]
                while out and not out[-1].strip(): out.pop()
                mark_eol = lines[i][len(lines[i].rstrip(CRLF)):]
                if out and i + 1 >= len(lines):      # at the end: the file's own last line end
                    rec = end if end and mark_eol == end else None
                    out[-1] = out[-1].rstrip(CRLF) + ("" if end == "" else rec or mark_eol)
                i += 1; continue
        if not lines[i].lstrip().startswith(MARK_A): out.append(lines[i]); i += 1; continue
        while out and not out[-1].strip(): out.pop()
        own_eol = out[-1][len(out[-1].rstrip(CRLF)):] if out else ""      # the user's own line end there, given back below
        if out: out[-1] = out[-1].rstrip(CRLF)
        j, eol = i + 1, lines[i][len(lines[i].rstrip(CRLF)):]; last = j; pend = False; mark_eol = None   # last: after the last line surely ours
        while j < len(lines):
            l = lines[j]; eol = l[len(l.rstrip(CRLF)):] or eol
            if l.lstrip().startswith(MARK_B): mark_eol = l[len(l.rstrip(CRLF)):]; j += 1; last = j; break
            if l.lstrip().startswith((";", "#")): j += 1; pend = True; continue      # a comment: ours if the block goes on after it
            if not l.strip():
                j += 1
                if not pend: last = j
                continue
            if not _OURSEC.match(l.rstrip(CRLF)) and not (_KEYLINE.match(l) and not l.lstrip().startswith("[")): break
            j += 1; last = j; pend = False
        j = last            # comments (and the blank lines after them) before a line of the user's stay with it
        # the line end the block ends with is the one the file had there (Install keeps it)
        # end (recorded): right unless the file was converted since (the line end after the end marker differs from it)
        rec = end if end and (mark_eol is None or mark_eol == end) else None
        if out and j < len(lines): out[-1] += rec or mark_eol or own_eol or eol or LF
        elif out: out[-1] += "" if end == "" else rec or (mark_eol if mark_eol is not None else own_eol)
        i = j
    return "".join(out)
BOOT_TAG = "# vertical_menus: refresh the vertical menus after update_all"
OTHER = "_9 Other vertical games"

def other_dir(d):
    """a menu's Other folder: last in its _Organized folder; at the menu's top level when Hide organized folders is selected (no _Organized)"""
    return os.path.join(d, ORG_DIR, OTHER) if org_groups() else os.path.join(d, OTHER)
CAT = {"nofix": "_Upside down - no flip", "scaler": "_Needs the scaler option", "untested": "_Not tested yet",
       "hangs": "_Freezes the MiSTer", "broken": "_Doesn't start", "nocore": "_Doesn't start", "noroms": "_Missing ROMs",
       "not15": "_Not 15 kHz"}

DEL_CFG = "--delete-cfg" in sys.argv      # a menu that goes: also delete the .CFG files the user changed
CFG_BACK = "--cfg-back" in sys.argv        # Install: put the changed .CFG files back that an earlier Remove deleted
OPTIONS = ("--delete-cfg", "--cfg-back", "--quick", "--if-changed", "--check", "--start")
args = [a for a in sys.argv[1:] if not a.startswith("--")]

def say(*a): print(*a, flush=True)

RESULT = "\x02R"      # a line that starts with it carries a command's result as JSON, for the menu (never shown, never searched for as text)
NEWDATA = "\x02D"     # Install downloaded newer game data first: the version follows

class Progress:
    """the Install / Remove bar: with VM_PROGRESS set (ui.py), lines "\\x01P done total text" on stdout, at most 4 a second,
    so drawing never slows the work. Weighted by real work (one unit per link or file, GAME units per game), not by steps"""
    FULL, KNOWN = 16, 4     # a game is read, checked and written; one that is remembered (mraknown.py) is only checked; a link is only made
    GAME = FULL
    def __init__(self):
        self.on = bool(os.environ.get("VM_PROGRESS")); self.done = 0; self.total = 0; self.text = ""; self.t = 0.0
        self.est = {}       # menu -> the units apply() counted in for its Install
        self.clean = {}     # menu -> the last Install's entries of that menu, counted in up front: each is kept, replaced or cleaned up (one unit)
        self.lead = self.tail = 0      # units for the steps before the first game and after the last one (stage)
        self.t0 = self.tp = time.monotonic(); self.times = {}      # step -> seconds (update.log)
    def add(self, n): self.total += max(0, int(n))
    def stage(self, side, part):
        """a step before the first game ("lead") or after the last one ("tail") is over: part of what is left of that side's units"""
        n = int(getattr(self, side) * part); setattr(self, side, getattr(self, side) - n); self.tick(n)
    def plan(self, items):
        """the checklist ui.py shows: [(key, line)], each line at most 26 characters; item(key) makes one current
        (the lines above it count as done, also any skipped)"""
        self.keys = [k for k, _ in items]
        if self.on: print("\x01L " + json.dumps(items), flush=True)
    def item(self, *keys):
        """the first of these jobs that the checklist has, also as one that takes something out ("rm:sam"), is the current one"""
        k = next((x for key in keys for x in (key, "rm:" + key) if x in getattr(self, "keys", ())), None)
        if self.on and k: print(f"\x01I {k}", flush=True)
    def log(self, kind, text, always=False):
        """a line for the Install screen's live log ("\x01G kind text": add, same, old, del, org, core, ok), at most ~8 a second (a sample
        of a long list; the few that are news, "ok" and always, all of them), so it never slows the work"""
        if not self.on: return
        now = time.monotonic()
        if now - getattr(self, "tl", 0.0) < 0.12 and kind != "ok" and not always: return
        self.tl = now; print(f"\x01G {kind} {text}", flush=True)
    def step(self, text, n=None, count=None, per=1):
        """count: this step does that many things of `per` units each, shown as "done / count" after the text"""
        if n is not None: self.add(n)
        self.cnt = (self.done, count, per) if count else None
        now = time.monotonic()
        if self.text: self.times[self.text] = self.times.get(self.text, 0.0) + now - self.tp
        self.tp = now; self.text = text; self.emit(True)
        card_step()
    def report(self, what):
        """the time each step took, into update.log; the whole time, for the report"""
        self.step(""); took = time.monotonic() - self.t0
        ulog(f"{what} took {mmss(took)}", *[f"  {mmss(v)}  {k}" for k, v in self.times.items() if v >= 0.5])
        return f"{what} took {mmss(took)}"
    def tick(self, n=1):
        self.done += n; self.emit()
    def emit(self, force=False):
        if not self.on: return
        now = time.monotonic()
        if not force and now - self.t < 0.25: return
        self.t = now; tot = max(self.total, self.done, 1); c = getattr(self, "cnt", None)
        txt = self.text + (f"  {min((self.done - c[0]) // c[2], c[1]):,} / {c[1]:,}" if c else "") + getattr(self, "extra", "")      # extra: a download's MB inside Install
        print(f"\x01P {self.done} {tot} {txt}", flush=True)
def mmss(sec):
    sec = int(round(sec)); return f"{sec // 60} min {sec % 60:02d} s" if sec >= 60 else f"{sec} s"
PROG = Progress()

# ---------------------------------------------------------------- fewer writes: an Install only changes what changed
# A rebuild takes the menu's entries out of the manifest but leaves the files where they are (_pending); every entry the new
# build wants again is kept when it is the same (a link to the same file, a copy with the same bytes), and what is still
# pending at the end is deleted. Remove still deletes exactly what the manifest lists.
_pending = {}       # path -> "links" | "files" | "corelinks": ours from the last Install, not wanted again (yet)
_pmenu = {}         # pending path -> its menu (a manifest saved part way still lists them, so Remove can take them out)
_names = {}         # folder -> lower-case names in it (the card's FAT ignores case), read once per folder
_made = set()       # folders known to be there

def _ls(d):
    s = _names.get(d)
    if s is None:
        try: s = {x.lower() for x in os.listdir(d)}
        except OSError: s = set()
        _names[d] = s
    return s

def there(p):
    """os.path.lexists, from one listing per folder"""
    d, b = os.path.split(p); return b.lower() in _ls(d)

def _added(p):
    d, b = os.path.split(p)
    if d in _names: _names[d].add(b.lower())

def _gone(p):
    d, b = os.path.split(p)
    if d in _names: _names[d].discard(b.lower())

def mkdirs(d):
    if d in _made: return
    if not there(d) or not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
        q = d
        while q not in _made and q != os.path.dirname(q):    # each new level now shows in its parent's listing
            _added(q); _made.add(q); q = os.path.dirname(q)
    _made.add(d)

def _drop(p):
    """delete a file of ours from the last Install that this one writes again"""
    _pending.pop(p, None)
    try: os.remove(p)
    except FileNotFoundError: pass
    _gone(p)

_defer = {}         # Hide alternate versions: entries meant for the hidden folder, written once keep_fallbacks has picked
_defer_root = [None]    # the ones that go back into the menu (so those aren't written twice)

# An Install stopped part way (power off, a crash, killed) must not leave files Remove doesn't know: every link and copy is written to
# a journal just before it is made (one line each, straight to the system, so a killed process loses none); load_manifest takes the
# journal's entries in, so Remove deletes them and the next Install keeps or replaces them (no "(2)" copies next to them).
# save_manifest empties it. The journal is forced onto the card every JSYNC lines and at each step: a power cut can leave
# at most the files of the last JSYNC lines unknown.
JOURNAL = os.path.join(HERE, "manifest.journal")
JSYNC = 64
_jmenu = [None]; _jfd = [None]; _jn = [0]
def journal(kind, path, extra=None):
    """kinds: links, files, corelinks (path); cfg (extra = the bytes written, hex), nvm and nvshared (md5 of the template),
    rbf (md5 of the core copied to _Arcade/cores), rbflink (the target of a link to an author's core). The path is the last field (a name may hold a tab)"""
    if not _jmenu[0]: return
    line = f"{kind}\t{_jmenu[0]}\t{path}\n" if extra is None else f"{kind}\t{_jmenu[0]}\t{extra}\t{path}\n"
    try:
        if _jfd[0] is None: _jfd[0] = os.open(JOURNAL, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        os.write(_jfd[0], line.encode("utf-8")); _jn[0] += 1
        if _jn[0] % JSYNC == 0: os.fsync(_jfd[0])
    except OSError: pass
def journal_sync():
    if _jfd[0] is None: return
    try: os.fsync(_jfd[0])
    except OSError: pass
def journal_close():
    if _jfd[0] is None: return
    try: os.close(_jfd[0])
    except OSError: pass
    _jfd[0] = None

# MiSTer mounts the card "sync": every write waits for the card, which makes thousands of small files slow. A job that
# holds the lock runs with the card async (fast_card) and puts it back however it ends. ASYNC holds the mount options to
# go back to while the card is async, so a later start puts them back after a job that was killed outright.
ASYNC = os.path.join(HERE, ".async")
_MS = {"ro": 1, "nosuid": 2, "nodev": 4, "noexec": 8, "sync": 16, "mand": 64, "dirsync": 128, "noatime": 1024, "nodiratime": 2048,
       "relatime": 1 << 21}
_fast = [None]      # (mount point, its options before) while this process has the card async

def card_mount():
    """(mount point, options) of the storage ROOT is on when that is a local device, else None"""
    try:
        root = os.path.realpath(ROOT); best = None
        for l in open("/proc/mounts", encoding="utf-8", errors="replace"):
            x = l.split()
            if len(x) < 4: continue
            mp = x[1].replace("\\040", " ")
            if (root == mp or root.startswith(mp.rstrip("/") + "/")) and (best is None or len(mp) >= len(best[1])): best = (x[0], mp, x[3])
        return (best[1], best[2]) if best and best[0].startswith("/dev/") else None
    except OSError: return None

def remount(mp, opts):
    """mount(2) with MS_REMOUNT: the options as /proc/mounts lists them. True when the mount then has exactly those"""
    try:
        import ctypes
        flags = 32; data = []
        for o in opts.split(","):
            if o in _MS: flags |= _MS[o]
            elif o != "rw": data.append(o)
        ctypes.CDLL(None, use_errno=True).mount(b"none", os.fsencode(mp), None, flags, ",".join(data).encode())
    except (ImportError, OSError, AttributeError): pass
    now = card_mount()
    return bool(now) and now[1] == opts

def card_back():
    """flush, then the card as it was mounted before fast_card. Safe to call twice"""
    if not _fast[0]: return
    mp, opts = _fast[0]
    journal_sync()
    try: os.sync()
    except OSError: pass
    if remount(mp, opts):
        _fast[0] = None
        try: os.remove(ASYNC)
        except OSError: pass
    else:
        ulog(f"{mp} could not be put back to its normal mount ({opts}). Restart the MiSTer before switching it off at the plug.")
        say(f"WARNING: {mp} could not be put back to its normal mount. Restart the MiSTer from its menu before switching it off.")

def card_step():
    """at each step of a job: what the step before wrote is on the card, so a power cut costs one step at most"""
    journal_sync()
    if _fast[0]:
        try: os.sync()
        except OSError: pass

class fast_card:
    """with fast_card(): the card async for the job, when it is a local device mounted sync; otherwise nothing changes"""
    def __enter__(self):
        e = card_mount()
        if not e or "sync" not in e[1].split(","): return self
        mp, opts = e
        try: write_now(ASYNC, opts.encode())
        except OSError: return self
        if remount(mp, ",".join(o for o in opts.split(",") if o != "sync")):
            import atexit
            _fast[0] = (mp, opts); atexit.register(card_back)
        else:
            remount(mp, opts)
            try: os.remove(ASYNC)
            except OSError: pass
        return self
    def __exit__(self, *a): card_back(); return False

def _stopped(sg, frame): raise SystemExit(128 + sg)

CANCELLED = "Install was cancelled. Nothing was changed."
_can_cancel = [False]
class Cancelled(SystemExit): pass

def cancellable(on):
    """from True to False an Install only prepares (checks, downloads): B in the setup (SIGUSR1) ends it there. The menu learns it from
    "\x01C 1" and "\x01C 0"; a press that comes later than that does nothing"""
    import signal
    if not PROG.on or not hasattr(signal, "SIGUSR1"): return
    def cancel(sg, frame):
        if _can_cancel[0]: _can_cancel[0] = False; raise Cancelled(CANCELLED)
    if on: signal.signal(signal.SIGUSR1, cancel)
    _can_cancel[0] = on
    if not on: signal.signal(signal.SIGUSR1, signal.SIG_IGN)       # stays ignored in the fresh process data_first starts
    print(f"\x01C {int(on)}", flush=True)

def card_left_async():
    """a job killed outright left the card async: put it back, unless a job is running now (it holds the lock)"""
    try:
        opts = open(ASYNC, encoding="utf-8").read().strip()
        import fcntl
        with open(os.path.join(HERE, ".lock"), "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            e = card_mount()
            if e and opts and e[1] != opts:
                try: os.sync()
                except OSError: pass
                if not remount(e[0], opts): return
                ulog(f"{e[0]} was left async by a job that was stopped; it is back to its normal mount")
            os.remove(ASYNC)
    except (ImportError, OSError): pass

def write_copy(dst, new):
    """our copy of an MRA (mraknown.Text) in place: untouched, and not even read, when it is known to be the same"""
    if _defer_root[0] and dst.startswith(_defer_root[0] + os.sep): _defer[dst] = ("files", new); return
    if _pending.get(dst) == "files" and KNOWN.same_copy(dst, new): _pending.pop(dst); return
    write_bytes(dst, new.text().encode("utf-8")); KNOWN.made(dst, new)

def write_bytes(dst, data):
    """one of our MRA copies: left alone when the file from the last Install already has these bytes"""
    if _pending.get(dst) == "files" and not os.path.islink(dst):
        try:
            if os.path.getsize(dst) == len(data) and open(dst, "rb").read() == data: _pending.pop(dst); return
        except OSError: pass
    if dst in _pending: _drop(dst)
    journal("files", dst); mkdirs(os.path.dirname(dst)); put(dst, data); _added(dst)

def make_link(to, dst):
    """a relative link: left alone when the last Install's link there already points the same way"""
    if _defer_root[0] and dst.startswith(_defer_root[0] + os.sep): _defer[dst] = ("links", to); return
    if _pending.get(dst) == "links":
        if _LINKTO.get(dst) == to and there(dst): _pending.pop(dst); return     # the manifest says it points there: no readlink
        try:
            if os.readlink(dst) == to: _pending.pop(dst); _LINKTO[dst] = to; return
        except OSError: pass
    if dst in _pending: _drop(dst)
    journal("links", dst); mkdirs(os.path.dirname(dst)); os.symlink(to, dst); _added(dst); _LINKTO[dst] = to

def flush_deferred():
    """the hidden folder's entries keep_fallbacks left there: written now"""
    _defer_root[0] = None
    for p, (kind, v) in list(_defer.items()):
        if kind == "files": write_copy(p, v)
        else: make_link(v, p)
    _defer.clear()

def finish_pending(m, menu=None):
    """end of a rebuild: what the last Install made and this one doesn't want goes (never a path the manifest lists now).
    apply() counted the menu's old entries in (PROG.clean): the kept ones count as done now, the rest one by one, shown as a count"""
    left = [p for p in _pending if p not in m["links"] and p not in m["files"] and p not in m.get("corelinks", {})]
    r = PROG.clean.pop(menu, None)
    if r is None: PROG.add(len(left))
    else: PROG.add(max(0, len(left) - r)); PROG.tick(max(0, r - len(left)))
    if left:
        left.sort(key=in_organized, reverse=True)       # those of the organized folders first: a job of their own when these were turned off
        if menu: PROG.item(f"clean:{menu}" if not in_organized(left[0]) else f"rm:org:{menu}", f"clean:{menu}")
        PROG.step("Cleaning up old entries", count=len(left))
    rest = next((p for p in left if not in_organized(p)), None)
    for p in left:
        if menu and p == rest: PROG.item(f"clean:{menu}")
        try:
            if os.path.islink(p) or os.path.isfile(p): os.remove(p)
        except OSError: pass
        PROG.tick(); PROG.log("old", os.path.splitext(os.path.basename(p))[0])
    _pending.clear(); _pmenu.clear(); _names.clear(); _made.clear()
    return len(left)

# what each part of the record is: a dict of anything, of lists, of text; or a list
_MAN_DICT = ("files", "links", "corelinks", "cfgs", "hidden", "rbfs", "rbflinks", "cfguser", "nvdata", "cfgdata", "cfgwas", "cfgauto", "ownsn", "ownsn_off", "gamefixes", "linkto", "sam", "made_by", "more")
_MAN_LISTS = ("later", "ini", "src", "missing", "nocore", "corewant", "modused", "linkused", "nvshared", "seen_mras", "newgames", "mapsets")
_MAN_NEED = ("ini", "src", "missing", "nocore", "corewant", "hidden", "rbfs", "modused", "nvshared", "cfguser", "nvdata", "files", "links", "corelinks", "cfgs")
def man_bad(m):
    """the parts of a record that have the wrong type (a file saved by hand, or damaged)"""
    def okv(k, v):
        if k in _MAN_DICT: return isinstance(v, dict)
        if k in _MAN_LISTS: return isinstance(v, dict) and all(isinstance(x, list) and (k != "src" or len(x) == 3) and (k != "nvshared" or len(x) == 2) and (k != "later" or len(x) in (2, 3)) for x in v.values())
        if k == "dirs": return isinstance(v, dict) and all(isinstance(x, str) for x in v.values())
        if k == "listed": return isinstance(v, dict) and all(isinstance(x, dict) and all(isinstance(y, list) and len(y) in (1, 3) for y in x.values()) for x in v.values())
        if k in ("ini_backups", "retired"): return isinstance(v, list) and all(isinstance(x, str) for x in v)
        if k == "ini_added": return isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)
        return True
    return [k for k, v in m.items() if not okv(k, v)]

MENUS_REV = 2       # raise it when Install writes the same games' menu entries in another way: the menu then asks for an Install after a script update
def load_manifest():
    m = None; spare = None
    for f in (MAN, MAN + ".bak"):        # damaged or missing (a write cut off): the copy from the save before
        try: x = json.load(open(f))
        except Exception: continue
        if not isinstance(x, dict): continue            # a list or a number (saved by hand): as damaged
        bad = man_bad(x)
        if not bad: m = x; break
        if spare is None and not {"links", "files", "cfgs"} & set(bad): spare = {k: v for k, v in x.items() if k not in bad}     # usable without those parts
    if m is None: m = spare         # wrong types inside: only when the copy before isn't good either
    lost = m is None and (os.path.exists(MAN) or menu_folders_found())     # damaged, or gone while a menu folder of ours is there
    if m is None:
        m = {}
        if lost: ulog("manifest.json can't be read and there is no good manifest.json.bak: looking in the menu folders")
    for k in _MAN_NEED: m.setdefault(k, {})
    if not _LINKTO_READ[0]: _LINKTO_READ[0] = True; _LINKTO.update(m.get("linkto") or {})
    if os.path.exists(JOURNAL): journal_merge(m)
    if lost: recover(m)
    return m

_RECORD = [None, {}]        # the state of the record's files, and the small parts of it as read then
def record(part):
    """a small part of the record ("arcade", "dirs", "newgames", "rbfs", "mapsets", "installed_at"), to look at: the setup asks for them on every page, and the whole
    record is several MB. It is read again when its files have changed; what this gives is a copy"""
    now = [file_state(f) for f in (MAN, MAN + ".bak", JOURNAL)]
    if now[0] is None or now != _RECORD[0]:
        m = load_manifest(); _RECORD[:] = now, {k: m.get(k) or {} for k in ("arcade", "dirs", "newgames", "rbfs", "mapsets", "installed_at")}
    return copy.deepcopy(_RECORD[1][part])

def file_state(p):
    """changes when the file is written or replaced (None: not there)"""
    try: x = os.stat(p)
    except OSError: return None
    return x.st_ino, x.st_size, x.st_mtime_ns

def journal_merge(m):
    """the entries an Install stopped part way made after its last save: ours, so into the record (those still on the card)"""
    n = 0
    try: lines = open(JOURNAL, encoding="utf-8").read().splitlines()
    except OSError: return
    for l in lines:
        x = l.split("\t", 2)
        if len(x) == 3 and x[0] in ("links", "files", "corelinks") and x[1] in DIRS and x[2] not in m.setdefault(x[0], {}) and os.path.lexists(x[2]):
            m[x[0]][x[2]] = x[1]; n += 1
            continue
        x = l.split("\t", 3)
        if len(x) != 4 or x[1] not in DIRS: continue
        kind, menu, extra, p = x
        if kind == "rbf":
            if LOCKED[0]:
                try: os.remove(p + ".tmp")      # a copy cut off (only under the lock: a check beside a running Install leaves its files)
                except OSError: pass
            if os.path.isfile(p) and p not in m["rbfs"]: m["rbfs"][p] = extra; n += 1
            continue
        if kind == "rbflink":
            if os.path.islink(p) and os.readlink(p) == extra and p not in m.setdefault("rbflinks", {}): m["rbflinks"][p] = extra; n += 1
            continue
        if LOCKED[0]:
            try: os.remove(p + ".tmp")          # put_atomic cut off: the file itself was not touched
            except OSError: pass
        if LOCKED[0] and kind in ("cfg", "nvm", "nvshared") and p not in m["cfgs"] and p not in m["nvshared"] and os.path.isfile(p) and os.path.getsize(p) == 0:
            try: os.remove(p); continue      # opened by an older write and cut off before a byte: nobody's file
            except OSError: pass
        if kind in ("cfg", "nvm") and os.path.isfile(p):
            if p not in m["cfgs"]: n += 1
            m["cfgs"][p] = menu
            if kind == "cfg": m.setdefault("cfgdata", {})[p] = extra
            elif extra: m["nvdata"][p] = extra
        elif kind == "nvshared" and os.path.isfile(p) and p not in m["nvshared"]:
            m["nvshared"][p] = [menu, extra]; n += 1
    if n: ulog(f"an Install stopped part way: {n} of its files taken into the record (Remove or the next Install takes care of them)")

def menu_folders_found():
    """a menu folder made by an Install (it has our cores link) with no record: Scripts/vertical_menus deleted and copied again"""
    for menu in DIRS:
        for name in dict.fromkeys((dir_name(menu), DIRS[menu])):
            if name.startswith("_") and os.path.islink(os.path.join(ROOT, name, "cores")): return True
    return os.path.exists(arcade.LIST)

def stale_tmps():
    """the half-written copies a power cut can leave: of the MiSTer.ini backup, our downloader .ini files, save backups and MRAs made here"""
    import glob
    return (MORE_TMP,) + tuple(glob.glob(glob.escape(INI) + ".vertical_menus.*.bak.tmp") + glob.glob(os.path.join(glob.escape(os.path.join(ROOT, "downloader")), "rt-tate_*.ini.tmp"))
                 + glob.glob(os.path.join(glob.escape(NVBK), "nvram-*.tgz.tmp"))
                 + [p for d in (GFIX_BUILT, OWN_MADE) for p in glob.glob(os.path.join(glob.escape(d), "*.tmp"))])

def recover(m):
    """no record at all (manifest.json lost) but menu folders on the card: what Install makes there goes into the
    record, so Remove can delete it; the user's own files and folders stay. Only the menus' own folders, never anything outside them"""
    n = 0; known = {os.path.basename(g["mra"]).lower() for g in games()}
    tag_rx = re.compile(r" \[(CW|CCW)( flip)?\](?=\.mra$)", re.I)       # a copy Install makes: "<game> [CW].mra", "<game> [CCW flip].mra"
    def ours(f):
        """a file name Install can have written: a listed game's, with or without our tag and number"""
        f = re.sub(r" \(\d+\)(?=\.mra$)", "", f, flags=re.I); return f.lower() in known or tag_rx.sub("", f).lower() in known
    tops = ("_Alternatives", ORG_DIR, OTHER, NEW_DIR, ALT_STORE)      # the folders Install makes in a menu; any other is the user's
    for menu, name in [(mm, x) for mm in DIRS for x in dict.fromkeys((dir_name(mm), DIRS[mm]))]:
        d = os.path.join(ROOT, name)
        if not name.startswith("_") or not os.path.isdir(d) or os.path.islink(d): continue
        for root, dirs, files in os.walk(d):
            if root == d: dirs[:] = [x for x in dirs if x in tops or re.match(r"_\d By ", x) or os.path.islink(os.path.join(d, x))]
            for f in files + [x for x in dirs if os.path.islink(os.path.join(root, x))]:
                p = os.path.join(root, f)
                if os.path.islink(p):
                    if f != "cores" and not f.lower().endswith(".mra"): continue        # Install links MRAs and the cores folder only
                    m["links"][p] = menu
                elif f.lower().endswith(".mra") and ours(f): m["files"][p] = menu
                else: continue      # a file the user put there: left alone
                n += 1
            dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(root, x))]
        if any(v == menu for v in m["links"].values()): m.setdefault("dirs", {})[menu] = name
        cl = os.path.join(d, "cores")
        if os.path.islink(cl): m["corelinks"][cl] = menu; m["links"].pop(cl, None)
    if not n: n = recover_list(m)
    if n: n += recover_outside(m)
    if n: m["recovered"] = True; ulog(f"manifest.json was missing or damaged: {n} entries found in the menu folders taken into the record")

def recover_list(m):
    """with recover(): TATE Arcade's list, when there is no menu folder"""
    import zipfile
    try:
        with zipfile.ZipFile(arcade.LIST) as z: x = json.loads(z.read("list.json"))
        menu = next(k for k, v in TAG.items() if any(g.get("copy", {}).get("setname", "").endswith("_" + v) for g in x["games"]))
        m["listed"] = {menu: {os.path.join(x["folder"], g["path"]): [g.get("mra") or "@own/" + os.path.basename(g["path"])] for g in x["games"]}}
    except (OSError, ValueError, KeyError, StopIteration, zipfile.BadZipFile): return 0
    m.setdefault("dirs", {})[menu] = os.path.basename(x["folder"])
    return len(x["games"])

def recover_outside(m):
    """with recover(): our files outside the menu folders. Modified cores in _Arcade/cores that are byte for byte ours
    (vertical_menus/cores), and the .CFG / .nvm files of our flipped copies (their names have our _vcw / [CW flip] tags),
    with what Install writes into them, so Remove deletes those still as written and keeps the changed ones. The scaler
    block in MiSTer.ini is found by its markers (ini_update)"""
    n = 0
    ac = os.path.join(ARC, "cores")
    for f in sorted(os.listdir(MODC)) if os.path.isdir(MODC) else []:
        src, dst = os.path.join(MODC, f), os.path.join(ac, f)
        if f.endswith(".rbf") and dst not in m["rbfs"] and os.path.isfile(dst) and os.path.getsize(dst) == os.path.getsize(src) and md5(dst) == md5(src):
            m["rbfs"][dst] = md5(src); n += 1
    tops = {a + os.sep for a in author_tops()}
    for f in sorted(os.listdir(ac)) if os.path.isdir(ac) else []:
        p = os.path.join(ac, f)
        if f.lower().endswith(".rbf") and os.path.islink(p) and p not in m.setdefault("rbflinks", {}):
            t = os.readlink(p)
            if any(t.startswith(os.path.join("..", "..", x)) for x in tops): m["rbflinks"][p] = t; n += 1
    want = {}
    for menu in DIRS:
        for g in rows(True, pack=True):
            g = menu_row(g, menu); fix = place(g, menu, True); base = os.path.basename(g["mra"])
            bits = g["osd_bits"] if fix in ("osd", "dip") else g["scaler_bits"] if fix == "scaler" else ""
            if bits and (fix != "dip" or g["osd_bits"]):
                want[os.path.join(CFG, gen_setname(g, menu) + g["cfg_suffix"] + ".CFG")] = (menu, cfg_bytes(bits, g.get("rbf") or g["core"]).hex())
            if fix == "nvram" and os.path.isfile(nv_src(g)):
                want[os.path.join(NVR, copy_name(base, menu)[:-4] + ".nvm")] = (menu, md5(nv_src(g)))
            st = start_save(g, menu) if fix == "link" else None
            if st: want[os.path.join(NVR, f"{base[:-4]} [{menu.upper()}].nvm")] = (menu, md5(st))
    import glob
    for b in sorted(glob.glob(glob.escape(INI) + ".vertical_menus.*.bak")):      # our MiSTer.ini backup (Remove deletes it once the block is out)
        if b not in m.setdefault("ini_backups", []): m["ini_backups"].append(b); n += 1
    if not m.get("sam"):            # our SAM list (its first lines): Remove takes it out and puts the user's own list and systems back
        ours, was = sam_list_was()
        if ours: m["sam"] = {"recovered": True, "corelist": was}; n += 1
    if not m.get("arcade") and os.path.exists(INI) and arcade.ini_has(ini_read()): m["arcade"] = {"on": True, "menu": settings().get("menu_rot", "cw")}; n += 1
    if not m.get("arcade") and arcade.opener_ours(): m["arcade"] = {"on": True, "start": False, "menu": settings().get("menu_rot", "cw")}; n += 1
    for p, (menu, h) in want.items():
        if p in m["cfgs"] or not os.path.isfile(p): continue
        m["cfgs"][p] = menu; n += 1
        if p.lower().endswith(".cfg"): m.setdefault("cfgdata", {})[p] = h
        else: m["nvdata"][p] = h
    return n

_LINKTO = {}            # our link -> where it points, as made (kept in the manifest: Install compares with it instead of reading each link)
_LINKTO_READ = [False]

def save_manifest(m, sync=False):
    """sync: on the storage before this returns, for what has to be recorded before files are deleted"""
    m["linkto"] = {k: _LINKTO[k] for k in m["links"] if k in _LINKTO}
    out = m
    if _pending:        # part way through a rebuild: the old entries not written again yet are still on the card, still listed
        out = dict(m); out.update({k: dict(m.get(k, {})) for k in ("links", "files", "corelinks")})
        for p, k in _pending.items():
            if p not in out[k] and _pmenu.get(p): out[k][p] = _pmenu[p]
    tmp = MAN + ".tmp"
    with open(tmp, "w") as f:
        f.write(json.dumps(out, separators=(",", ":")))       # compact, one write: saved several times per Install
        if sync: f.flush(); os.fsync(f.fileno())
    if os.path.exists(MAN): os.replace(MAN, MAN + ".bak")       # the save before, in case this one is cut off or damaged
    os.replace(tmp, MAN); _RECORD[0] = None
    journal_close()
    try: os.remove(JOURNAL)          # everything made so far is in the record now
    except OSError: pass

def record_first(m):
    """save the record before a single write outside the menu folders (MiSTer.ini and its backup, the SAM list, the core
    authors' files): a power cut right after it leaves nothing on the card that Remove doesn't know"""
    if "links" in m: save_manifest(m)      # a real record (tests pass a bare dict)

def settings():
    try: s = json.load(open(SET))
    except Exception: s = {}
    if not isinstance(s, dict): s = {}      # saved by hand as a list or a number: the defaults
    for k, d in (("menu_rot", "cw"), ("organize", []), ("ticks", {}), ("names", {}), ("authors", []), ("authors_offered", [])):
        if k in s and not isinstance(s[k], type(d)): del s[k]      # "ticks": null and the like
    if s.get("menu_rot") not in (None, "cw", "ccw", "0"): del s["menu_rot"]
    for k in ("organize", "authors", "authors_offered"):
        if k in s: s[k] = [x for x in s[k] if isinstance(x, str)]
    if "names" in s: s["names"] = {k: v for k, v in s["names"].items() if isinstance(v, str)}
    if not isinstance(s.get("tally_at_install", {}), dict): del s["tally_at_install"]
    s.setdefault("menu_rot", "cw"); s.setdefault("organize", []); s.setdefault("ticks", {})
    if os.environ.get("VM_TICKS"):     # the menu's preview: ticks not saved yet
        s.update(json.loads(os.environ["VM_TICKS"]))
    return s

def save_settings(s):
    put_atomic(SET, json.dumps(s))

def md5(p): return hashlib.md5(open(p, "rb").read()).hexdigest()

def put(p, data):
    """write a file and close it here, so a full card raises an error (a small write left to the garbage collector fails silently)"""
    if isinstance(data, str): data = data.encode("utf-8")
    with open(p, "wb") as f: f.write(data)

def core_ok(p):
    """a core file that is there and not empty (a power cut right after writing can leave 0 bytes)"""
    try: return os.path.isfile(p) and os.path.getsize(p) > 0
    except OSError: return False

def copy_synced(src, dst):
    """copy a core through dst.tmp, flushed to the card before it takes dst's place"""
    with open(src, "rb") as a, open(dst + ".tmp", "wb") as b:
        shutil.copyfileobj(a, b); b.flush(); os.fsync(b.fileno())
    os.replace(dst + ".tmp", dst)

def put_atomic(p, data, tmp=None):
    """replace a file only once the new one is fully written and flushed to the card (never a 0-byte file in its place)"""
    if isinstance(data, str): data = data.encode("utf-8")
    tmp = tmp or p + ".tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        if os.path.getsize(tmp) != len(data): raise OSError(28, "the file was not fully written (storage full?)", p)
        os.replace(tmp, p)
    except BaseException:
        try: os.remove(tmp)
        except OSError: pass
        raise

def relpath(target, start):
    """os.path.relpath for two absolute, normalised paths (the links Install makes), without its abspath work"""
    if not (target.startswith(os.sep) and start.startswith(os.sep)) or "/." in target + start or "//" in target + start:
        return os.path.relpath(target, start)
    t, s = target.split(os.sep)[1:], start.split(os.sep)[1:]
    if s == [""]: s = []
    i = 0
    while i < len(t) and i < len(s) and t[i] == s[i]: i += 1
    return os.sep.join([".."] * (len(s) - i) + t[i:]) or "."

_TEXT = {}
def read_text(p):
    """an MRA's text, read once per run (Install reads the same official MRA for several steps and both menus)"""
    t = _TEXT.get(p)
    if t is None: t = _TEXT[p] = open(p, encoding="utf-8", errors="replace").read()
    return t
KNOWN = mraknown.Known(read_text)
def mra_md5(p):
    """md5 of an MRA; while an Install runs, from what is known about it"""
    return KNOWN.ask(p, "md5", lambda: md5(p)) if KNOWN.data else md5(p)
def md5_bytes(b): return hashlib.md5(b).hexdigest()

def sha256_file(p):
    """a file's sha256, read a megabyte at a time (a 200 MB cores pack never has to fit in memory)"""
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for piece in iter(lambda: f.read(1 << 20), b""): h.update(piece)
    return h.hexdigest()

_games = None
_games_base = [0]
_reads = threading.RLock(); _whole = [None]      # the setup's update check asks for the games too, beside the setup: read once, used when complete
def games():
    if _games is not None and _whole[0] is _games: return _games
    with _reads: _whole[0] = g = _read_games(); return g
def _read_games():
    global _games
    if _games is None:
        try: _games = [g for g in csv.DictReader(open(os.path.join(HERE, "games.csv"), encoding="utf-8", errors="replace")) if g.get("mra")]
        except (OSError, csv.Error): _games = []
        _games_base[0] = len(_games)
        if _games and os.path.exists(LEARN):
            known = {g["mra"] for g in _games}
            keys = list(_games[0])
            try: lr = [{k: g.get(k) or "" for k in keys} for g in csv.DictReader(open(LEARN, encoding="utf-8", errors="replace")) if g.get("mra")]
            except (OSError, csv.Error): lr = []
            sets = {g["setname"].lower() for g in lr if g["setname"]}; there_ = set(); room = {}
            for g in _games:        # a learned MRA steps aside while the listed one of its set and core is there
                if g["setname"].lower() not in sets or g["mra"].startswith("@own/"): continue
                for k in game_keys(g): room[k] = room.get(k, 0) + 1
                if src_path(g["mra"]): there_ |= game_keys(g)
            for g in lr:
                ks = game_keys(g)
                if g["mra"] in known or ks & there_: continue
                k = next((k for k in ks if k in room), None)
                if k and src_path(g["mra"]):         # and stands in for one listed game, not twice for the same
                    if not room[k]: continue
                    room[k] -= 1
                known.add(g["mra"]); _games.append(g)           # once, also when a file edited by hand has it twice
    return _games

GAMES_MIN = 1          # an empty file; a cut one is told by the row count the data came with
def games_damaged():
    """games.csv missing, empty or cut short: fewer rows than the game data had when it was downloaded (versions.json
    "data_rows"; at least GAMES_MIN). Install refuses then, and Check for updates offers the game data again"""
    games()
    try: want = int(versions().get("data_rows") or 0)
    except (TypeError, ValueError): want = 0
    return _games_base[0] < max(GAMES_MIN, want)

def ulog(*lines):
    """append to update.log (kept to its last 400 lines). A log that can't be written never stops the work it describes"""
    if not lines: return
    stamp_ = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        old = open(ULOG, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(ULOG) else []
        put(ULOG, LF.join((old + [f"{stamp_} {l}" for l in lines])[-400:]) + LF)
    except OSError: pass

# ---------------------------------------------------------------- update handling: new games, official cores
ROT = re.compile(r"<rotation>\s*vertical", re.I)

def watched_dirs():
    """the folders (relative to _Arcade) update_all's new MRAs can land in: those games.csv has games in, and every folder inside a
    top folder it knows (_alternatives, an author's), so a game in a folder of its own is found too. Not inside Arcade (Arcade Offset's
    copies of the same games) beyond the listed ones; linked folders aren't followed. Not an author's own top folder either
    (Rodimus: 1,500 vertical MRAs, most of them other versions of listed games): there only the games.csv rows count"""
    games(); dirs = {os.path.dirname(g["mra"]) for g in games()[:_games_base[0]] if not g["mra"].startswith("@own/") and not author_root(g["mra"])}
    for top in {d.split("/")[0] for d in dirs} - {"", "Arcade"}:
        for base in (ARC, HID):
            for d, subs, _ in os.walk(os.path.join(base, top)):
                subs[:] = [x for x in subs if not x.startswith(".")]
                dirs.add(d[len(base) + 1:].replace(os.sep, "/"))
    return sorted(dirs)

def vertical_now(deadline=None, every=False, full=False):
    """rel path -> [size, mtime, vertical, setname, rbf] of every vertical MRA in the watched folders (in _Arcade or hidden); reads
    only files it hasn't seen with that stamp. every: the landscape ones too (for SEEN: otherwise each start read those ~900 MRAs
    again). full (Install): also reads those an older build recorded without setname and rbf"""
    return once(("vertical", every, full), lambda: vertical_scan(deadline, every, full))

def vertical_scan(deadline, every, full):
    old = load_seen() or {}; out = {}
    for d in watched_dirs():
        for base in (ARC, HID):
            full_d = os.path.join(base, d) if d else base
            try: found = list(os.scandir(full_d))
            except OSError: continue
            for e in found:
                try:
                    if not e.name.lower().endswith(".mra") or not e.is_file(): continue
                except OSError: continue        # a link loop named .mra
                rel = d + "/" + e.name if d else e.name
                try: x = e.stat(); st = [x.st_size, int(x.st_mtime)]
                except OSError: continue        # deleted while update_all runs, or a broken link
                once(("mra", e.path), lambda: st)
                if rel in out: continue
                o = old.get(rel); late = deadline and time.monotonic() > deadline      # a clock jump can't end it
                if o and o[:2] == st and (len(o) >= 5 or not full or late):       # every landscape one stays in SEEN too, so it isn't read again at each
                    out[rel] = o                                                  # Install and a renamed untagged MRA is noticed
                    continue
                if late: raise TimeoutError("scan took too long")
                try:
                    with open(e.path, encoding="utf-8", errors="replace") as f:
                        text = f.read(4096); vert = bool(ROT.search(nocom(text)))
                        if not (mra_tag(text, "setname") and mra_tag(text, "rbf")): text += f.read()
                    out[rel] = st + [vert, mra_tag(text, "setname"), mra_tag(text, "rbf")]
                except OSError: out[rel] = st + [False, "", ""]
    return out if every else {k: v for k, v in out.items() if v[2]}

def load_seen():
    """seen.json's {rel: [size, mtime, vertical, setname, rbf]} (older files lack the last two), or None when it is missing or
    damaged (cut by a power cut: as if missing)"""
    try:
        f = json.load(open(SEEN)).get("files")
        return {k: v for k, v in f.items() if isinstance(v, list) and len(v) >= 3} if isinstance(f, dict) else None
    except Exception: return None

def save_seen(files):
    if files != load_seen(): put_atomic(SEEN, json.dumps({"files": files}))

def learn_row(rel):
    """a games.csv row for a new vertical MRA: the fix of the same set name, else of its core when every known game
    on that core behaves the same, else 'not tested yet'"""
    p = src_path(rel); text = read_text(p)
    setname, core, name = mra_tag(text, "setname"), mra_tag(text, "rbf"), mra_tag(text, "name") or os.path.basename(rel)[:-4]
    c = (core or "").lower()
    listed = games()[:_games_base[0]]       # judged by games.csv only (a learned row is a guess, and may be this game's own)
    base = [g for g in listed if g["setname"] == setname and setname and not g["mra"].startswith("@own/")
            and c in (g["core"].lower(), (g.get("rbf") or "").lower())]       # the same game: same set on the same core (another core's set may differ)
    here = os.path.dirname(rel).lower(); base.sort(key=lambda g: (bool(g.get("modcore")), os.path.dirname(g["mra"]).lower() != here))      # the same folder first
    row = {k: "" for k in games()[0]}
    row.update(mra=rel, setname=setname, core=core, name=name, kind="alternative" if rel.lower().startswith("_alternatives") else "main")
    if base:
        b = base[0]
        row.update({k: v for k, v in b.items() if k not in ("mra", "name", "kind", "cw_source", "ccw", "fallback", "modcore")},
                   cw_source="tested" if b["cw_source"] == "tested" else "update_all: same set as " + os.path.basename(b["mra"]),
                   ccw=b["ccw"] if b["ccw"].startswith(("osd ", "pos ", "cwpos ", "not15")) or b["ccw"] == "nofix" else "")     # also year, maker, genre, adult tag; nofix: no CCW flip, Other
        if b.get("modcore"): row.update(modcore=b["modcore"], fallback=b.get("fallback") or "", ccw=b["ccw"])      # the game runs on a modified core: still does
        if os.path.dirname(b["mra"]).lower() == here: row["kind"] = b["kind"]       # renamed in its folder
        return row
    oncore = [g for g in listed if g["core"] == core and core and not g.get("modcore") and not g["mra"].startswith("@own/")]
    bad = {g["fix"] for g in oncore if g["fix"] in ("parked", "hangs", "broken")}
    if bad and len(bad) == 1 and all(g["fix"] in bad for g in oncore):     # a CRT doesn't hold this core's picture, or it hangs:
        row.update(cw=oncore[0]["cw"], fix=bad.pop(), cw_source="update_all: core pattern",    # the new set is kept out the same way
                   dip_note="every known game on this core is kept out of the menus the same way")
        return row
    if bad or any(g["ccw"].startswith("not15") for g in oncore):            # some games on this core can't be shown: not guessed
        row.update(cw="unknown", fix="none-known", cw_source="update_all: not tested yet")
        return row
    same = {(g["cw"], g["fix"], g["osd_bits"], g["cfg_suffix"], g["ccw"] if g["ccw"].startswith("osd ") else "") for g in oncore
            if g["cw"] in ("up", "down")}
    if len(same) == 1:
        cw, fix, bits, suf, ccw = same.pop()
        if cw == "up" or fix == "osd":       # as-is, or a core option that turns every game on it
            row.update(cw=cw, fix=fix if cw == "down" else "none", osd_bits=bits if fix == "osd" else "", cfg_suffix=suf if fix == "osd" else "", ccw=ccw,
                       cw_source="update_all: core pattern", dip_note="every known game on this core behaves the same")
            return row
    row.update(cw="unknown", fix="none-known", cw_source="update_all: not tested yet")
    return row

def relearn():
    """the learned games judged again when the game data changes (it may know the set now, under another file name, or
    know more games of its core); second copies of listed games are dropped. Once per games.csv"""
    if not learned_ok(): return          # lost or damaged: the first look learns them again, nothing to judge here
    try: ver = md5(os.path.join(HERE, "games.csv")) + "-2"      # the game data as it is (its version can stay the same in a test)
    except OSError: return
    mark = LEARN[:-4] + "-data.txt"
    try: done = open(mark, encoding="utf-8").read().strip()
    except OSError: done = None
    if done == ver: return
    try: old = list(csv.DictReader(open(LEARN, encoding="utf-8", errors="replace")))
    except (OSError, csv.Error): return
    known = {g["mra"] for g in games()[:_games_base[0]]}; copy_of_known = known_copies(); same = other_case(); out = []; changed = []
    for r in old:
        rel = r.get("mra") or ""
        if not rel or rel in known: continue
        if not src_path(rel): out.append(r); continue          # not on the MiSTer now: kept as it was
        if copy_of_known(rel) or same(rel): changed.append(f"{rel}: a second copy of a listed game, dropped"); continue
        try: n = learn_row(rel)
        except OSError: out.append(r); continue
        if (n["cw"], n["fix"], n.get("ccw", "")) != (r.get("cw"), r.get("fix"), r.get("ccw", "")):
            changed.append(f"{rel}: cw {r.get('cw')}, fix {r.get('fix')} -> cw {n['cw']}, fix {n['fix']} ({n['cw_source']})")
        out.append(n)
    keys = list(games()[0])
    if [[r.get(k) or "" for k in keys] for r in out] != [[r.get(k) or "" for k in keys] for r in old]:      # also a newer core file name
        write_learned(out)
        ulog(*[f"learned game judged again: {x}" for x in changed])
        global _games; _games = None
    put(mark, (ver + "\n").encode())

def write_learned(rows_):
    """learned.csv in the current columns (one a newer games.csv dropped is left out, one it added stays empty), written
    in one go and flushed to the card"""
    import io
    keys = list(games()[0]); fh = io.StringIO()
    w = csv.DictWriter(fh, fieldnames=keys, lineterminator=LF, extrasaction="ignore"); w.writeheader()
    w.writerows({k: r.get(k) or "" for k in keys} for r in rows_)
    put_atomic(LEARN, fh.getvalue())

def learned_ok():
    """learned.csv is there and readable: written by every first look (empty when nothing was learned), so a lost or damaged
    one makes the next Install look again. One cut to fewer rows needs nothing: check() finds its games again"""
    try:
        with open(LEARN, encoding="utf-8") as f: return "mra" in (csv.DictReader(f).fieldnames or [])
    except (OSError, csv.Error, UnicodeDecodeError, ValueError): return False

_others = {}
def other_db_core(mra):
    """the core of another database's file for this MRA (TWO_CORES, or a game fix with without "nofix"), or \"\""""
    if not _others:
        _others.update({k: v[0] for k, v in TWO_CORES.items()}); _others.update({gfix_entry(f): f["from_rbf"] for f in game_fixes(True) if f.get("without") == "nofix"})
    return _others.get(mra, "")

def game_keys(g):
    """(set name, core) pairs that mean this listed game: its MRA can name the core it lists, the one it runs on or another database's"""
    return {(g["setname"].lower(), c.lower()) for c in (g["core"], g.get("rbf") or "", other_db_core(g["mra"])) if g["setname"] and c}

def other_case():
    """a test for an MRA path: the file of a listed game under a name that differs only in upper and lower case (two databases can
    spell it differently; the MiSTer's storage takes both for one file)"""
    low = {g["mra"].lower(): g["mra"] for g in games()[:_games_base[0]]}
    def is_listed(rel):
        g = low.get(rel.lower()); a, b = (src_path(rel), src_path(g)) if g and g != rel else (None, None)
        return bool(a and b) and os.path.samefile(a, b)
    return is_listed

def new_in(now):
    """the MRAs in now (vertical_now, every) the list should have and hasn't: those with a vertical tag of a game it doesn't know, and for
    each listed game whose MRA isn't on this MiSTer (renamed, moved, never there) one other MRA of the same set and core, tag or not.
    A second copy of a listed game that is there isn't new. Judged by what is there, never by what was: a first Install, a later
    one and the check give the same answer"""
    known = {g["mra"] for g in games()}; have, own = listed_there(); new = []; gone = {}; same = other_case()
    def key(r):
        v = now[r]
        if len(v) >= 5: return (str(v[3]).lower(), str(v[4]).lower())
        try: t = read_text(src_path(r) or "")       # from an older build's seen.json
        except OSError: return None
        return ((mra_tag(t, "setname") or "").lower(), (mra_tag(t, "rbf") or "").lower())
    for g in games()[:_games_base[0]]:
        if not g["mra"].startswith("@own/"):
            for k in game_keys(g) - have: gone.setdefault(k, []).append(g)      # two listed games can share set and core: one MRA each
    def folder(r, k): return not any(os.path.dirname(g["mra"]).lower() == os.path.dirname(r).lower() for g in gone[k])
    def take(r, k):     # r stands in for one of them, in the same folder when there is one
        g = sorted(gone[k], key=lambda g: os.path.dirname(g["mra"]).lower() != os.path.dirname(r).lower())[0]
        for x in game_keys(g):
            if g in gone.get(x, ()): gone[x].remove(g)
    for g in learned_games():
        if src_path(g["mra"]):
            for k in game_keys(g):
                if gone.get(k): take(g["mra"], k); break
    cand = []
    for r in sorted(now):
        if r in known or os.path.basename(r).lower() in own or not (now[r][2] or len(now[r]) >= 5) or same(r): continue
        k = key(r)
        if k in gone: cand.append((k, r))
        elif now[r][2] and k not in have: new.append(r)
    for k, r in sorted(cand, key=lambda x: (folder(x[1], x[0]), not now[x[1]][2], x[1].count("/"), x[1])):      # the game's own folder first
        if gone[k]: new.append(r); take(r, k)
    return sorted(new)

def learned_games():
    """the learned rows in use"""
    return games()[_games_base[0]:]

def learn(new_rels):
    if not new_rels: return []
    rows_ = [learn_row(r) for r in sorted(new_rels)]
    try: old = list(csv.DictReader(open(LEARN, encoding="utf-8"))) if os.path.exists(LEARN) else []
    except (OSError, csv.Error, UnicodeDecodeError, ValueError): old = []      # damaged: the rows learned again replace it
    have = {g.get("mra") for g in old}; write_learned([g for g in old if g.get("mra")] + [r for r in rows_ if r["mra"] not in have])
    global _games; _games = None
    return rows_

def core_date(folder, name, core):
    """yyyymmdd of a file of this core: the date in its name, else (jotego's cores have none) yyyymmdd-hhmm, when it was downloaded (UTC); "" = another core's file"""
    m_ = re.match(re.escape(core) + r"(?:_(\d{8})[a-z]?)?\.rbf$", name, re.I)
    if not m_: return ""
    if m_.group(1): return m_.group(1)
    try: return time.strftime("%Y%m%d-%H%M", time.gmtime(os.path.getmtime(os.path.join(folder, name))))
    except OSError: return ""

def our_core(g):
    """the core the game has in this project's version: a modified core, or the one of its MRA"""
    return (g.get("modcore") or "").split("_")[0] or g["core"]

_RULES = [None, []]      # official_flips.csv: its state, [(set name, our core, the other core, its first date, fields to use)]
def core_rules():
    """official_flips.csv, one rule per game: "use this author's core if it is there, else ours". A row that can't be read or isn't tested says nothing"""
    now = file_state(OFFICIAL)
    if now != _RULES[0]:
        out = []
        try:
            with open(OFFICIAL, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    try: fields = json.loads(r["fields"]); tested = r["tested"].lower() == "yes"; rule = r["setname"], r["modcore"], r["official_core"], r["min_date"]
                    except (KeyError, TypeError, AttributeError, ValueError): continue
                    if tested and isinstance(fields, dict) and all(rule): out.append((*rule, fields))
        except (OSError, csv.Error, UnicodeDecodeError): pass
        _RULES[:] = now, out
    return _RULES[1]

def official_rows():
    """{(set name, our core): (the other core, fields to use)} for each game that runs on another author's core on this MiSTer (core_rules).
    "mra" in the fields: another MRA, which has to be here too, with its ROMs"""
    cores_dir = os.path.join(ARC, "cores")
    try: have = os.listdir(cores_dir)
    except OSError: return {}
    return once(("official", frozenset(have)), lambda: official_among(have, cores_dir))

def official_among(have, cores_dir):
    out = {}
    for setname, core, other, since, fields in core_rules():
        if not any(core_date(cores_dir, x, other) >= since for x in have): continue
        src = src_path(fields["mra"]) if fields.get("mra") else ""
        if src is None or src and rom_problem(src): continue
        out[(setname, core)] = other, fields
    return out

def official_flips(): return {k: f for k, (_, f) in official_rows().items()}

def moved_titles(ids):
    """[[game, versions]] for "set|modified core" ids: what a user calls the games that change core"""
    sets = {x.split("|")[0] for x in ids}; out = {}
    for g in games():
        if g["setname"] in sets: sets.discard(g["setname"]); t = re.sub(r"\s*[(\[].*$", "", g["name"]); out[t] = out.get(t, 0) + 1
    return sorted(map(list, out.items()))

def switches(m):
    """({"set|modified core"} the official core flips now, the same as of the last Install): they differ = Install has games to move"""
    off = official_flips()
    now = {f"{s}|{c}" for (s, c) in off for g in games() if g["setname"] == s and our_core(g) == c}
    return now, set(m.get("retired", []))

def note_switches(m, now):
    """Install: log the games that change core and record the new state"""
    was = set(m.get("retired", []))
    if now == was: return
    for x in sorted(now - was): ulog(f"{x.split('|')[0]} runs on its author's core now, not on our {x.split('|')[1]}")
    for x in sorted(was - now): ulog(f"{x.split('|')[0]} is back on our {x.split('|')[1]}: its author's core isn't used any more")
    m["retired"] = sorted(now); save_manifest(m)

# "Only games with ROMs" (tick romcheck: a first Install ticks it, ticks saved without it mean off): a game whose MRA asks for a ROM zip, a ROM inside it (by CRC,
# else by name) or a CHD/<file> that isn't on this MiSTer goes to Other / Missing ROMs instead of the list.
# Only the zips' directories are read (no unpacking); each zip's list is cached by path, size and mtime.
ROMCACHE = os.path.join(HERE, "romcheck_cache.json")
_ROMDIRS_ALL = []
def romdirs():
    """romfiles.zip_dirs, looked up once"""
    if not _ROMDIRS_ALL: _ROMDIRS_ALL.extend(romfiles.zip_dirs())
    return _ROMDIRS_ALL

def roms_must(g):
    """a game most cards have no ROMs for: checked whatever the "Only games with ROMs" tick says"""
    return bool(g.get("need_zip")) or is_more(g["mra"])

def adult_on(t=None):
    """"Hide adult games" (tick noadult: a first Install ticks it, ticks saved without it mean off): games.csv column adult (where the tag came from)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("noadult", False))

def issues_on():
    """the games with known faults are wanted: their database is selected under Extra core authors, or set up elsewhere"""
    return ISSUES in settings().get("authors", ()) or ISSUES in authors_where()

def left_out(g, issues):
    """games.csv column issues: "out" is in no menu, "list" only while the games with known faults are wanted. Files left on the card change nothing"""
    return g.get("issues") == "out" or (g.get("issues") == "list" and not issues)

def romcheck_on(t=None):
    t = settings()["ticks"] if t is None else t
    return bool(t.get("romcheck", False))

_rc = None; _rc_dirty = False; _zsets = {}
RC_FORMAT = 3      # of _mra_needs' answers: another one = the MRAs are read again

def _romcache():
    """romcheck_cache.json: {"v": RC_FORMAT, "zips": {path: [size:mtime, crcs, names]}, "mras": {path: [size:mtime, needs]}}"""
    global _rc
    if _rc is None:
        try: d = _read_romcache()
        except Exception: d = {"zips": {}, "mras": {}}
        if d.get("v") != RC_FORMAT: d.update(v=RC_FORMAT, mras={})
        if _rc is None: _rc = d       # the menu may have read it while the start-up thread did
    return _rc

RC_LINE = 32      # paths in one line of the file, which is 3 MB: read line by line, so that a key pressed meanwhile doesn't wait for all of it
def _read_romcache():
    global _rc_dirty
    with open(ROMCACHE, encoding="utf-8") as f:
        head = f.readline()
        if not head.endswith("{\n"):       # all in one line, as up to 1.8.2: saved in lines the next time
            d = json.loads(head); d["zips"]; d["mras"]; _rc_dirty = True; return d
        d = json.loads(head + "}}"); part = d["zips"]
        for line in f:
            if line[:1] == '"': part.update(json.loads("{" + line.rstrip(",\n") + "}"))
            elif "mras" in line: part = d["mras"] = {}
        if not line.startswith("}}"): raise ValueError("cut short")
    return d

def _romcache_text():
    def lines(d):
        e = [f"{json.dumps(k)}: {json.dumps(v)}" for k, v in list(d.items())]
        return ",\n".join(", ".join(e[i:i + RC_LINE]) for i in range(0, len(e), RC_LINE))
    return f'{{"v": {RC_FORMAT}, "zips": {{\n{lines(_rc["zips"])}\n}}, "mras": {{\n{lines(_rc["mras"])}\n}}}}\n'

def _stamp(p, known=None):
    """a file's size and date. known: the one in the cache, good enough while look_once is on (look_changed asks later)"""
    if known and _LOOK["on"] and not _LOOK.get("asked"): _LOOK["kept"][p] = known[0]; return known[0]
    return "{}:{}".format(*mra_stamp(p))

def _zip_list(p):
    """(crcs, lower-case names) of a zip's entries as sets, or None if unreadable; cached by size + mtime"""
    global _rc_dirty
    c = _romcache()["zips"].get(p); key = _stamp(p, c)
    if not c or c[0] != key: _romcache()["zips"][p] = c = [key, *(romfiles.zip_list(p) or (None, None))]; _rc_dirty = True; _zsets.pop(p, None)
    if c[1] is None: return None
    if p not in _zsets: _zsets[p] = (set(c[1]), set(c[2]))
    return _zsets[p]

def _mra_needs(src):
    """romfiles.needs of an MRA file, cached by size + mtime"""
    global _rc_dirty
    c = _romcache()["mras"].get(src); key = _stamp(src, c)
    if c and c[0] == key: return c[1]
    try:
        with open(src, "rb") as f: need = romfiles.needs(f.read())
    except OSError: need = None
    _romcache()["mras"][src] = [key, need]; _rc_dirty = True
    return need

def save_romcache():
    global _rc_dirty
    if _rc_dirty:
        try: put_atomic(ROMCACHE, _romcache_text())
        except OSError: return          # a full or read-only card: the scan is only a cache, the menu goes on
    _rc_dirty = False

AWAY_KEPT = set()      # MRAs whose ROMs are on a USB drive or share that isn't there now: their games stay
def rom_problem(src, extra=()):
    """romfiles.problem of an MRA file; extra: more folders with zips. None as well when what is missing here was in the zips of a
    drive or share that isn't there now (forget_away ends that)"""
    return once(("roms", src, bool(extra)), lambda: _rom_problem(src, extra))

def _zips_here():
    """{zip: its folder, size and date} of the ROM zips on this MiSTer, lower case; the folder that is looked in first counts"""
    out = {}
    for n, d in reversed(list(enumerate(romdirs()))):
        try: found = list(os.scandir(d))
        except OSError: continue
        for e in found:
            try: x = e.stat()
            except OSError: continue
            out[e.name.lower()] = f"{n}:{x.st_size}:{int(x.st_mtime)}"
    return out

def _roms_as(src, need):
    """the zips a game's ROMs are in, as they are now, for a game that needs nothing else: while they stay the same, and its MRA, so does the
    answer that it has them all. None: it has to be looked at"""
    if need is None or need["files"]: return None
    here = once("zips", _zips_here); names = [z for zips, _ in need["roms"] for z in zips]; out = [here.get(z.lower(), "") for z in names]
    return None if any("/" in z or not x and is_file(os.path.join(os.path.dirname(src), z)) for z, x in zip(names, out)) else "|".join(out)

def _rom_problem(src, extra):
    global _rc_dirty
    need = _mra_needs(src); now = _roms_as(src, need) if _ONCE is not None and not extra else None; known = _romcache()["mras"][src]
    if now is not None and known[2:] == [now]: AWAY_KEPT.discard(src); return None
    dirs = romdirs() + [os.path.dirname(src)] + [x for x in extra if x not in romdirs()]
    why = romfiles.problem(need, dirs, _zip_list, is_file); AWAY_KEPT.discard(src)
    if not why:
        if now is not None: known[2:] = [now]; _rc_dirty = True
        return None
    zips = _romcache()["zips"]; away = [d for d in romfiles.AWAY if d not in romdirs()]
    seen = lambda p: os.path.dirname(p) in away and bool(p in zips and zips[p][1] is not None)
    if romfiles.problem(need, dirs + away, lambda p: (set(zips[p][1]), set(zips[p][2])) if seen(p) else _zip_list(p), lambda p: seen(p) or is_file(p)): return why
    AWAY_KEPT.add(src); return None

def forget_away():
    """Scan now: what the zips of a drive or share that isn't there held counts no more"""
    global _rc_dirty
    zips = _romcache()["zips"]
    for p in [p for p in zips if os.path.dirname(p) in romfiles.AWAY and os.path.dirname(p) not in romdirs()]: del zips[p]; _rc_dirty = True
    AWAY_KEPT.clear(); save_romcache()

def forget_scans():
    """Scan everything again: what is known about the MRAs and ROM zips goes"""
    global _rc, _rc_dirty
    KNOWN.forget(); _TEXT.clear(); _zsets.clear(); _MRAC[:] = [True, {}, False]; _rc = {"v": RC_FORMAT, "zips": {}, "mras": {}}; _rc_dirty = False; look_again()
    for p in (MRACACHE, ROMCACHE):
        if os.path.exists(p): os.remove(p)

MAMESETS = {"m": "merged", "s": "split", "n": "non-merged"}

def rom_facts(g, src):
    """for the player: {"zips", "files" (CHDs and the like), "set", "types", "dirs", "now"} of a game whose ROMs are missing.
    games.csv "romset" says where they were found: "0.289 msn" (that MAME release: merged, split, non-merged), "hbmame", "none" (in no MAME release) or "" (not checked)"""
    need = _mra_needs(src) or {"files": [], "roms": []}; why = rom_problem(src) or ""
    zips = list(dict.fromkeys(z for zs, _ in need["roms"] for z in zs if z.lower() not in romfiles.OPTIONAL))
    where = lambda z: "games/" + os.path.dirname(z.strip("/")) if "/" in z.strip("/") else "games/mame"
    rel, _, kinds = (g.get("romset") or "").partition(" "); names = [MAMESETS[k] for k in kinds if k in MAMESETS]
    if rel == "hbmame" or not rel and zips and all(where(z) == "games/hbmame" for z in zips): title, types = "HBMAME ROM set", []
    elif rel == "none": title, types = "Not in a MAME ROM set", []
    elif rel: title, types = f"MAME {rel} ROM set", ["any set type works" if len(names) == 3 else " or ".join(names) + " only"] if names else []
    else: title, types = "MAME ROM set", ["release not checked"]
    one = len({tuple(zs) for zs, _ in need["roms"]}) > 1 and " or " not in why      # a BIOS in a zip of its own: say which one is missing
    now = ("the ROMs are here now" if not why else (why[7:] + " is " if one else "") + "not on this MiSTer" if why.startswith("no zip") else "the zip is damaged" if why.startswith("unreadable")
           else "a file is missing" if why[8:] in need["files"] else "the zip is here, but lacks files this game needs")
    return {"zips": [os.path.basename(z) for z in zips], "files": [os.path.basename(f) for f in need["files"]], "set": title, "types": types,
            "dirs": list(dict.fromkeys([where(z) for z in zips] + [os.path.dirname(f) for f in need["files"]])), "now": now}

_twins = [None, {}]      # the rows (games()), {MRA file name: its rows, when there is more than one}

def file_title(g):
    """a game's name in the lists of missing ROMs: its MRA's. When another folder on this MiSTer has a game with the same MRA name, its core
    too, or its folder when both are on one core"""
    if _twins[0] is not games():
        by = {}
        for x in games(): by.setdefault(os.path.basename(x["mra"]), []).append(x)
        _twins[:] = games(), {k: v for k, v in by.items() if len(v) > 1}
    base = os.path.basename(g["mra"]); t = [x for x in _twins[1].get(base, ()) if x["mra"] != g["mra"] and src_path(x["mra"])]
    return base[:-4] + (f" [{os.path.dirname(g['mra']) or '_Arcade' if any(x['core'] == g['core'] for x in t) else g['core']}]" if t else "")

def rom_list_text(games_):
    """missing_roms_<menu>.txt, to read on a PC: [(game, MRA)] by the files they need"""
    by = {}
    for g, src in games_:
        f = rom_facts(g, src); by.setdefault((" + ".join(f["zips"] + f["files"]) or "?", ", ".join([f["set"]] + f["types"]), ", ".join(f["dirs"]), f["now"]), []).append(file_title(g))
    return ("Games with missing ROMs, by the files they look in. With more than one file: add each one your set has.\n\n"
            + "\n".join(f"{z}\n  found in: {s}\n  put it in: {d}\n  now: {n}\n" + "".join(f"  game: {x}\n" for x in sorted(l)) for (z, s, d, n), l in sorted(by.items(), key=lambda k: k[0][0].lower())))

def no_roms():
    """not one vertical game here has its ROMs (none copied yet, or their drive or share is away): then no game is moved for it,
    or the menus would be empty"""
    for g in games():
        src = src_path(g["mra"])
        if src and (_mra_needs(src) or {}).get("roms") and not rom_problem(src): return False
    return True

def core_files(ours=()):
    """the .rbf files in _Arcade/cores, lower case; None when there are none or it can't be read (then no game is judged by its core).
    ours: file names (lower case) to leave out: the cores we copied, which the running Install may take out again"""
    try: out = [e.name.lower() for e in os.scandir(os.path.join(ARC, "cores")) if e.name.lower().endswith(".rbf") and not e.is_dir(follow_symlinks=False)
                and not (e.is_symlink() and not os.path.exists(e.path))]        # a link whose core is gone (an author's newer file has another name) is no core
    except OSError: return None
    return [f for f in out if f not in ours] or None

def have_core(rbf, files):
    """would the MiSTer find a core for this <rbf>? Its own rule: <rbf> or Arcade-<rbf>, then . or _, case ignored"""
    if not rbf or files is None: return True
    return rbf.lower() in _core_heads(files)

def no_core(g, fix, files):
    """Install finds no core for this game's entry (it goes to Other). files: core_files(), without the ones Install put there.
    The game data's name for the core comes first, so few MRAs are read"""
    if (g.get("modcore") and g["modcore"].lower().startswith(((g.get("rbf") or g["core"]).lower() + "_",))) or have_core(g.get("rbf") or g["core"], files): return False
    src = src_path(g["mra"]); root = author_root(g["mra"])
    if not src or root and author_core(root.split("/")[1], mra_tag(read_text(src), "rbf") or g["core"]): return False
    rbf = entry_rbf(g, src, fix).lower()
    return not have_core(rbf, files) and not (g.get("modcore") and g["modcore"].lower().startswith((rbf + "_", rbf + ".")))

_HEADS = [None, None]
def _core_heads(files):
    """every <rbf> a core file answers to: its name up to each . or _, with and without Arcade- (built once per list)"""
    if _HEADS[0] is not files:
        h = set()
        for f in files:
            for g in ((f, f[7:]) if f.startswith("arcade-") else (f,)):
                h.update(g[:i] for i, c in enumerate(g) if c in "._")
        _HEADS[0], _HEADS[1] = files, h
    return _HEADS[1]

def entry_rbf(g, src, fix):
    """the <rbf> the menu entry will name: ours when the entry is a copy that sets it, else the MRA's"""
    if g.get("rbf") and (fix in ("osd", "dip", "nvram", "scaler") or g["rbf"] == g["core"] or loadfix(g)): return g["rbf"]
    try:
        st = os.stat(src); key = [st.st_size, int(st.st_mtime)]
        c = _mra_cache().get(src)
        if c and c[:2] == key: return c[2]        # this MRA unchanged since a run read it: a stat, not a read
        r = mra_tag(read_text(src), "rbf"); _MRAC[1][src] = key + [r]; _MRAC[2] = True
        return r
    except OSError: return ""

MRACACHE = os.path.join(HERE, "mra_cache.json")
_MRAC = [False, {}, False]      # loaded, {path: [size, mtime, rbf]}, changed
def _mra_cache():
    if not _MRAC[0]:
        _MRAC[0] = True
        try: _MRAC[1] = json.load(open(MRACACHE))
        except Exception: _MRAC[1] = {}
        if not isinstance(_MRAC[1], dict): _MRAC[1] = {}
    return _MRAC[1]

def save_mra_cache():
    if not _MRAC[2]: return
    try:
        with open(MRACACHE + ".tmp", "w") as f: f.write(json.dumps(_MRAC[1], separators=(",", ":")))
        os.replace(MRACACHE + ".tmp", MRACACHE); _MRAC[2] = False
    except OSError: pass

def modcores_on(t=None):
    """the "Modified core files" tick (an install from before the option had them: on)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("modcores", True))

def fbflips_on(t=None):
    """the "Frame-buffer flip cores" tick (on unless unticked; only counts with Modified core files)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("fbflips", True))

def mras_on(t=None):
    """the "Modified MRAs" tick: our own MRAs that run on official cores (ticks from before it existed: as "Modified core files",
    which was the one "Install modified cores" tick)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("mras", modcores_on(t)))

def modsel(t=None):
    """what rows() gets as mod: False (no modified cores), True (all), "nofb" (all but the frame-buffer flips)"""
    t = settings()["ticks"] if t is None else t
    return False if not modcores_on(t) else (True if fbflips_on(t) else "nofb")

LOADFIX = ("RT-jtbubl-McuFix", "RT-jtkchamp-NmiFix", "RT-TaitoF2", "RT-jtslap", "RT-Sega82-MonacoGP", "RT-1945kIII")     # modified cores that fix the game itself, not its flip: an as-is entry uses them too
LOADFIX_SETS = {"RT-TomSVRSqixMcuFix": ("sqix", "sqixr0", "sqixr1", "sqixu")}      # the same, but only for these games of the core (the ones checked as-is)
def loadfix(g):
    return bool(g.get("modcore")) and (g.get("rbf") in LOADFIX or g.get("setname") in LOADFIX_SETS.get(g.get("rbf"), ()))

def is_fb(g):
    """the game's flip stores the picture in a frame buffer (games.csv flip_impl framebuffer)"""
    return (g.get("flip_impl") or "").startswith("framebuffer")

# ---------------------------------------------------------------- game fixes (games that don't load or run right, not flips)
# fixes/game_fixes.json (the project's catalogue of game fixes): per fix the official file
# ("file", from the card root), its known-broken md5s, the md5 of the fixed file, the cores it needs ("requires"), the type
# (replace_file: our file in fixes/files; rbf_swap: the official MRA with <rbf>from_rbf</rbf> -> to_rbf;
# add_switches: the official MRA with its empty <switches></switches> replaced by the block in fix_file), "entry" (the game's
# games.csv mra), "fixed_test" (how the official file looks once fixed upstream: md5:<hex>, re:<regex>, rbf:<name>,
# rbf!=<name>; ";" = any), "crt_verified" (empty = not shipped) and "menus" (optional: only in these menus, ["cw"]). Official files are never changed: the TATE menus get a
# fixed copy. The state of each, at every Install (logged when it changes):
#   needed    the official file is a known-broken one (or missing, for our own MRA entries): the fixed copy is used
#   upstream  the official file is the fixed one (APPLIED) or passes fixed_test: the menu uses the official file again
#   unknown   the official file changed (CHANGED) and doesn't pass fixed_test: the fixed copy is kept, logged for review
#   blocked   a needed core is missing (NO-CORE): the official file is used
#   off       the "Game fixes" tick is off: the official file is used
# "without" (optional; "nofix" is told at gfix_upside): when the official file is used and is still a known-broken one, the game goes to Other / Doesn't start
# instead of the list: "broken" = always, "broken-official" = only where the entry stays on the official core.
# nvram: a start-up save (fix_file) for a game that waits at a first-start screen without one. Only put in when the game has no
# save; a save that is there is never changed. Our own copies ("[CW flip]") have their own save name: handled like the other
# saves (backed up at Remove). A plain link shares the save name of the official entry ("nvshared"): what we put there is
# taken out at Remove only while it is still byte for byte ours; once the game has written to it, it stays.
# derive_patch: our MRA is made at Install from the official MRA and the user's own ROM zip ("derive": which zip part by
# crc, the algorithm, bytes to set, the <patch> to insert; "derived_md5" = the CRT-tested result): no ROM data ships with the
# script. The game's entry gets that MRA only when it can be made and its md5 matches; otherwise (no zip, other crc, tick off,
# official MRA changed, core missing) the entry is left out (the stock entry stays in Other) and the reason is logged.
GFIX = os.path.join(HERE, "fixes")
GFIX_JSON = os.path.join(GFIX, "game_fixes.json")
GFIX_BUILT = os.path.join(HERE, ".gamefixes")     # rbf_swap copies, written at Install (not in fixes/: data updates replace it)
def _groups():
    try:
        with open(GRP, encoding="utf-8") as f: g = json.load(f)
    except (OSError, ValueError): return {}
    return {k: v for k, v in g.items() if isinstance(v, dict)} if isinstance(g, dict) else {}       # a list saved by hand: none
_G = _groups(); HZ50 = _G.get("hz", {}); PARENT = _G.get("parent", {}); SYSTEM = _G.get("system", {}); LAYOUT = _G.get("layout", {}); MAIN_BUTTON = _G.get("main_button", {}); COINS = _G.get("coins", {}); STARTS = _G.get("starts", {})

def no50_on(t=None):
    """More settings "Hide 50 Hz games" (on unless unticked): the games whose core runs at ~50 Hz (groups.json "hz") stay out"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("no50", True))

def noalt_on(t=None):
    """More settings "Hide alternate versions" (off unless ticked)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("noalt", False))      # off by default: the alternates in each menu's _Alternatives folder

def newdir_on(t=None):
    """More settings "New games folder" (on unless unticked)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("newdir", True))

def onemap_on(t=None):
    """the "Consistent controls" tick (off unless picked)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("onemap", False))

def coinstart_on(t=None):
    """"Fix game buttons" (on unless unticked)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("coinstart", True))

def sam_on(t=None):
    """"Super Attract Mode" (off unless ticked)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("sam", False))

HACK = re.compile(r"HBMame|\bhack\b|High Scores|Free Play|Trainer|\[Unlocked\]|homebrew", re.I)     # hacks and homebrew: only in the alternates
def is_hack(mra): return bool(HACK.search(os.path.basename(mra)))

def alt_keep(sets):
    """Hide alternate versions, of [(setname, mra, kind)] in a menu's main list: (the mras it keeps, how many games keep an alternative).
    A game's versions are the sets with the same MAME parent (groups.json). Its main versions (kind isn't "alternative") stay; a game with
    no main version there keeps one alternative: the parent set, else the first by MRA name; hacks and homebrew never (is_hack).
    ui.tally and install use the same rule"""
    groups = {}
    for s_, mra, kind in sets: groups.setdefault(PARENT.get(s_, s_), []).append((s_, mra, kind))
    keep, fallback = set(), 0
    for par, rs in groups.items():
        main = [x for _, x, k in rs if k != "alternative"]
        if main: keep.update(main); continue
        rs = [r for r in rs if not is_hack(r[1])]
        if not rs: continue
        fallback += 1; keep.add(min(rs, key=lambda r: (r[0] != par, r[1]))[1])
    return keep, fallback

def gamefixes_on(t=None):
    """the "Game fixes" tick (on unless unticked)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("gamefixes", True))

_gfix = None
def game_fixes(all_=False):
    """{entry: fix} of the shipped fixes (crt_verified set); all_: every fix, as a list"""
    global _gfix
    if _gfix is None:
        try: _gfix = json.load(open(GFIX_JSON, encoding="utf-8"))["fixes"]
        except (OSError, ValueError, KeyError): _gfix = []
    if all_: return list(_gfix)
    return once("fixes", lambda: {gfix_entry(f): f for f in _gfix if (f.get("crt_verified") or f.get("type") in GFIX_DROP) and gfix_entry(f)})

GFIX_DROP = ("drop_from_menus", "drop")     # an MRA the menus leave out (withdrawn upstream, a duplicate of another set)
def gfix_entry(f):
    """the games.csv mra of a fix: "entry", or the card file under _Arcade"""
    if f.get("entry"): return f["entry"]
    return f["file"][len("_Arcade/"):] if f.get("file", "").startswith("_Arcade/") else ""

def gfix_core(f, g):
    """the modified core this game's fix loads (Air Gallet: the row's own core, also where the entry needs no flip), or \"\""""
    r = f.get("to_rbf") or ""; c = g.get("modcore") or ""      # rows() empties modcore when the modified cores are off
    return c if r and c.lower().startswith((r.lower() + "_", r.lower() + ".")) else ""

_NAMES = {}
def _names_in(d):
    """a folder's file names, listed again only when the folder changes (its mtime): listing _Arcade/cores (hundreds of
    files) once per game fix takes seconds on the MiSTer"""
    try: mt = os.stat(d).st_mtime_ns
    except OSError: return []
    hit = _NAMES.get(d)
    if hit and hit[0] == mt: return hit[1]
    names = [x for x in os.listdir(d) if not x.startswith(".")]
    _NAMES[d] = (mt, names); return names

def _match_in(d, pat):
    """the names in folder d matching a glob pattern (as glob.glob, case-sensitive), kept until the folder changes"""
    names = _names_in(d); key = (d, pat); hit = _NAMES.get(key)
    if hit and hit[0] is names: return hit[1]
    rx = re.compile(__import__("fnmatch").translate(pat)).match
    out = [x for x in names if rx(x)]; _NAMES[key] = (names, out); return out

def gfix_check(f, core="", ours=()):
    """the state of the official file: (NEEDED / APPLIED / CHANGED / MISSING / NO-CORE, its path)
    core: a modified core this Install will put in; ours: the ones an earlier Install put in (lower case), which count only as "core\""""
    def have(r):
        import fnmatch
        d, pat = os.path.split(os.path.join(ROOT, r))
        fs = _match_in(d, pat) if not any(c in d for c in "*?[") else \
             [os.path.basename(p) for p in __import__("glob").glob(os.path.join(ROOT, r))]
        return any(x.lower() not in ours for x in fs) or bool(core) and fnmatch.fnmatch(core, os.path.basename(r))
    p = os.path.join(ROOT, f["file"])
    if not os.path.isfile(p) and f["file"].startswith("_Arcade/"):
        h = os.path.join(HID, f["file"][len("_Arcade/"):]); p = h if os.path.isfile(h) else p
    if not os.path.isfile(p): return "MISSING", p
    if not all(have(r) for r in f.get("requires", [])): return "NO-CORE", p
    h = md5(p)
    if h == f.get("fixed_md5"): return "APPLIED", p
    if h in f.get("broken_md5", []): return "NEEDED", p
    return "CHANGED", p

def gfix_test(rule, text, digest):
    for t in [x.strip() for x in (rule or "").split(";") if x.strip()]:
        if t.startswith("rbf!="):
            r = mra_tag(text, "rbf")
            if r and r.lower() != t[5:].lower(): return True
            continue
        k, _, v = t.partition(":")
        if k == "md5" and digest == v.lower(): return True
        if k == "re" and re.search(v, text): return True
        if k == "rbf" and mra_tag(text, "rbf").lower() == v.lower(): return True
    return False

def gfix_dead(f, src, g, menu, scaler):
    """without our fixed copy the game belongs in Other / Doesn't start: the fix says so ("without") and the file is a known-broken one"""
    if f.get("without") in (None, "", "nofix") or not src or not os.path.isfile(src) or mra_md5(src) not in f.get("broken_md5", []): return False
    return f["without"] == "broken" or not (g.get("modcore") and place(g, menu, scaler) in ("osd", "dip", "nvram"))     # "broken-official": works on our core

def gfix_upside(f, src):
    """without our copy the game can't be turned: the fix says so (without "nofix") and the file names that other core"""
    return f.get("without") == "nofix" and bool(src) and mra_tag(read_text(src), "rbf").lower() == f["from_rbf"].lower()

_gwait = [None, {}]
def fixes_waiting():
    """{entry: fix} of the fixes that wait for their check"""
    all_ = game_fixes(True) if _gwait[0] is not _gfix or _gfix is None else ()
    if _gwait[0] is not _gfix: _gwait[:] = _gfix, {gfix_entry(x): x for x in reversed(all_) if not x.get("crt_verified") and x.get("type") not in GFIX_DROP}
    return _gwait[1]

def gfix_waiting(g, r, src, menu, scaler):
    """a fix that isn't checked yet (not at all, or not in this menu) doesn't go in; when the official file doesn't work without it,
    the game waits in Other / Doesn't start. Only for a game that would be in the list: one already in Other keeps its folder"""
    if r and menu in (r.get("menus") or [menu]): return False
    f = r or fixes_waiting().get(g["mra"])
    return bool(f) and place(g, menu, scaler) in LISTED and gfix_dead(f, src, g, menu, scaler)

def put_made(out, data):
    """write an MRA made here. The menu's background checks come here too, while an Install runs: each process writes its own
    .tmp, and this never makes the script's own folder again once Remove took it"""
    try: os.mkdir(os.path.dirname(out))
    except FileExistsError: pass
    try:
        with open(out, "rb") as f:
            if f.read() == data: return out
    except FileNotFoundError: pass
    put_atomic(out, data, f"{out}.{os.getpid()}.tmp"); return out

def gfix_built(f, data): return put_made(os.path.join(GFIX_BUILT, f["id"] + ".mra"), data)

def gfix_file(f, official):
    """our fixed MRA (an rbf_swap copy is written now), or None"""
    if f["type"] == "replace_file":
        p = os.path.join(GFIX, f["fix_file"]); return p if os.path.isfile(p) else None
    if f["type"] == "rbf_swap" and official and os.path.isfile(official):
        t = open(official, "rb").read().decode("latin-1")     # byte for byte
        data, n = sub1(r"<rbf>\s*" + re.escape(f["from_rbf"]) + r"\s*</rbf>", "<rbf>" + f["to_rbf"] + "</rbf>", t)
        if not n: return None
        return gfix_built(f, data.encode("latin-1"))
    if f["type"] == "add_switches" and official and os.path.isfile(official):     # an empty <switches></switches>: the block its siblings have
        t = open(official, "rb").read().decode("latin-1")
        blk = open(os.path.join(GFIX, f["fix_file"]), "rb").read().decode("latin-1").strip()
        data, n = sub1(r"<switches>\s*</switches>|<switches\s*/>", lambda m: blk, t)
        if not n: return None
        return gfix_built(f, data.encode("latin-1"))
    return None

def _musicbal_decrypt(rom):
    """MAME init_musicbal (speedbal.cpp): address-keyed XOR and bit swap of the main Z80 ROM's first 32 KB"""
    xor = (0x05, 0x06, 0x84, 0x84, 0x00, 0x87, 0x84, 0x84)
    sw = ((1, 0, 7, 2), (2, 7, 0, 1), (7, 2, 1, 0), (0, 2, 1, 7))
    out = bytearray(len(rom))
    for i, b in enumerate(rom):
        a = ((i >> 3) & 1) | (((i >> 5) & 1) << 1) | (((i >> 9) & 1) << 2)
        s = sw[xor[a] & 3]; r = 0
        for o in (s[3], 6, 5, 4, 3, s[2], s[1], s[0]): r = (r << 1) | ((b >> o) & 1)
        out[i] = r ^ xor[a]
    return out

DERIVE = {"musicbal_decrypt": _musicbal_decrypt}

def derive_patch(f, official):
    """a derive_patch fix: (path of our MRA made from the official MRA and the user's own ROM, None) or (None, why)"""
    import zipfile, zlib
    d = f.get("derive") or {}
    if d.get("algo") not in DERIVE: return None, "unknown derive algorithm"
    zp = next((os.path.join(r, d["zip"]) for r in romdirs() if os.path.isfile(os.path.join(r, d["zip"]))), None)     # SD, USB or network share
    if not zp: return None, d["zip"] + " is not on this MiSTer"
    try:
        z = zipfile.ZipFile(zp)
        inf = next((i for i in z.infolist() if "%08x" % i.CRC == d["crc"].lower()), None)     # by crc, whatever its name
        if inf is None: return None, f"{d['zip']} has no {d['part']} with crc {d['crc']}"
        made = os.path.join(GFIX_BUILT, f["id"] + ".mra")
        if f.get("derived_md5") and os.path.isfile(made) and md5(made) == f["derived_md5"]: return made, None      # what it would be made into
        rom = z.read(inf)
    except (OSError, zipfile.BadZipFile, KeyError, RuntimeError) as e: return None, f"{d['zip']} can't be read ({e})"
    if "%08x" % (zlib.crc32(rom) & 0xffffffff) != d["crc"].lower(): return None, f"{d['part']} in {d['zip']} fails its crc"
    st = int(d.get("start", "0"), 16); data = DERIVE[d["algo"]](rom[st:st + int(d["length"], 16)])
    for off, v in d.get("poke", {}).items(): data[int(off, 16)] = int(v, 16)
    text = open(official, encoding="utf-8", newline="").read()
    text, n = sub1(r"<name>.*?</name>", "<name>" + d["name"] + "</name>", text, re.S)
    hexl = "\n".join(" ".join("%02X" % x for x in data[i:i + 32]) for i in range(0, len(data), 32))
    blk = d.get("comment", "") + '        <patch offset="' + d.get("offset", "0x00000") + '">\n' + hexl + "\n        </patch>\n"
    if not n or text.count(d["insert_before"]) < 1: return None, "the official MRA doesn't have the expected layout"
    text = text.replace(d["insert_before"], blk + d["insert_before"], 1)
    raw = text.encode("utf-8")
    if f.get("derived_md5") and md5_bytes(raw) != f["derived_md5"]: return None, "the made MRA differs from the tested one (md5)"
    return gfix_built(f, raw), None

def gfix_state(f, on=True, core="", ours=()):
    """(state, why, the MRA the menu should use: None = the game's own source)"""
    chk, off = gfix_check(f, core, ours)
    official = off if os.path.isfile(off) else None
    if f.get("type") == "derive_patch":       # never the official file in its place: made from the user's ROM, or left out
        if not on: return "off", "Game fixes is turned off", None
        if chk == "NO-CORE": return "blocked", "needs " + ", ".join(f.get("requires", [])), None
        if chk == "MISSING": return "blocked", "the official MRA is not on this MiSTer", None
        if chk != "NEEDED":
            if gfix_test(f.get("fixed_test"), read_text(off), md5(off)):
                return "upstream", "fixed upstream (" + f["fixed_test"] + ")", None
            return "blocked", "the official MRA changed: not made until it is tested again", None
        ours, why = derive_patch(f, official)
        if not ours: return "blocked", why, None
        return "needed", "made from the ROM file on this MiSTer: " + f["derive"]["zip"], ours
    if f.get("type") in GFIX_DROP:
        if not on: return "off", "Game fixes is turned off", official
        if not official: return "retired", "the file is gone from this MiSTer", None
        if chk == "NO-CORE": return "blocked", "needs " + ", ".join(f.get("requires", [])), official     # the entry that takes its place isn't here
        return "dropped", "left out of the menus: " + (f.get("problem") or "a duplicate or withdrawn MRA"), None
    if f.get("type") == "nvram":              # third value: the save to put in, not an MRA
        if not on: return "off", "Game fixes is turned off", None
        if chk == "MISSING": return "blocked", "the official file is not on this MiSTer", None
        if chk == "NO-CORE": return "blocked", "needs " + ", ".join(f.get("requires", [])), None
        tmpl = os.path.join(GFIX, f["fix_file"])
        if not os.path.isfile(tmpl) or md5(tmpl) != f.get("nvram_md5"): return "blocked", "the script's save file is missing or damaged", None
        sz = re.search(r'<nvram\b[^>]*\bsize="(\d+)"', read_text(off))
        if not sz or int(sz.group(1)) != os.path.getsize(tmpl): return "blocked", "the official MRA's save size changed", None
        return "needed", "a start-up save, put in only when the game has none", tmpl
    if not on: return "off", "Game fixes is turned off", official
    if chk == "NO-CORE": return "blocked", "needs " + ", ".join(f.get("requires", [])), official
    if chk == "APPLIED": return "upstream", "the official file is the fixed one", official
    if chk == "MISSING":
        if gfix_entry(f).startswith("@own/"): return "needed", "the official file is not on this MiSTer", None
        return "blocked", "the official file is not on this MiSTer", None
    text = read_text(off)
    if chk == "CHANGED" and gfix_test(f.get("fixed_test"), text, md5(off)):
        return "upstream", "fixed upstream (" + f["fixed_test"] + ")", official
    ours = gfix_file(f, official)
    if not ours: return "blocked", "the fixed file could not be made", official
    if chk == "NEEDED": return "needed", "the official file is the known-broken one", ours
    return "unknown", "the official file changed but doesn't look fixed: the fixed copy is kept", ours

def gfix_report(on=None):
    """every catalogue fix with its state on this MiSTer"""
    on = gamefixes_on() if on is None else on
    out = []
    for f in game_fixes(True):
        if not f.get("crt_verified") and f.get("type") not in GFIX_DROP: out.append(dict(f, state="not shipped", why="not checked on a CRT yet")); continue
        st, why, _ = gfix_state(f, on); out.append(dict(f, state=st, why=why))
    return out

_listed = None
def core_available(f):
    """the core is in vertical_menus/cores, or the release has it (cores/cores.txt: Install downloads it first)"""
    global _listed
    if core_ok(os.path.join(MODC, f)): return True
    if _listed is None:
        try: _listed = set(open(os.path.join(MODC, "cores.txt"), encoding="utf-8").read().split())
        except OSError: _listed = set()
    return f in _listed

# an MRA that two databases offer, for two cores that both turn the picture: {mra: (the other core, the fields of its row)}
TWO_CORES = {"Bomb Jack.mra": ("bombjack", {"core": "bombjack", "osd_bits": "23-23=1", "dip_default": "", "dip_note": "Flip Screen=On"})}
def its_core(g):
    """the row for the core that the MRA on this MiSTer names"""
    other, fields = TWO_CORES.get(g["mra"]) or ("", {}); src = src_path(g["mra"]) if other else None
    return dict(g, **fields) if src and entry_rbf(g, src, "link").lower() == other else g

def rows(mod, mras=True, pack=False, more=None):
    """games.csv as used: a game on one of our modified cores uses its stock-core fallback when the option is off
    or the core file isn't in Scripts/vertical_menus/cores ("skip": the official MRA has its own row already);
    it uses the official core once official_flips.csv says that core flips it.
    pack True: count every modified core as there (the menu's numbers before the cores are downloaded).
    mras False ("Modified MRAs" off): our MRAs on official cores are left out (the official MRA has its own row, else it is the fallback).
    more: More vertical games is on (None: as in the settings); its games are left out until their files are here"""
    here = more_here() if (more_on() if more is None else more) else more_here() & more_everyone(); flips = official_rows()
    return list(once(("rows", mod, bool(mras), pack, frozenset(here), id(games()), id(flips)), lambda: (rows_with(mod, mras, pack, here, flips), games()))[0])      # games(): kept, so that its id stays its own

def rows_with(mod, mras, pack, here, flips):
    """the rows: here: the games of More vertical games that are here; flips: official_rows()"""
    out = []; off = {k: f for k, (_, f) in flips.items() if not is_more(f.get("mra")) or f["mra"] in here}; how = "official core flips it (official_flips.csv)"
    have = {g["mra"] for g in games()}; twin = {f["mra"]: (s, c) for s, c, _, _, f in core_rules() if is_more(f.get("mra")) and (s, c) not in off}      # not while ours is in the list
    patch = {f["mra"]: f for f in off.values() if f.get("mra") in have}      # the official MRA has its own row: fix that one
    for g in games():
        if is_more(g["mra"]) and g["mra"] not in here: continue
        if not mras and g["mra"].startswith("@own/") and not g.get("modcore"):
            if g.get("fallback"): out.append(dict(g, **json.loads(g["fallback"])))
            continue
        core = our_core(g); o = off.get((g["setname"], core))
        if o is not None and (g.get("modcore") or o.get("mra") in patch and o["mra"] != g["mra"]):
            if o.get("mra") in patch and o["mra"] != g["mra"]: continue      # our MRA steps aside for the official one
            if (g.get("rbf") or "").lower() == core.lower(): g = dict(g, rbf="")      # the entry named the modified core: the MRA's own <rbf> again
            out.append({**g, "flip_impl": "", **o, "modcore": "", "cw_source": how}); continue
        if g["mra"] in patch and not g.get("modcore"):
            out.append({**g, **patch[g["mra"]], "cw_source": how}); continue
        if g.get("modcore") and (not (mod and (pack or core_available(g["modcore"]))) or (mod == "nofb" and is_fb(g))):
            fb = g.get("fallback") or "skip"
            if fb == "skip": continue
            g = dict(g, **json.loads(fb), modcore="")
        out.append(its_core(g))
    shown = {(g["setname"], our_core(g)) for g in out} if twin else ()
    return same_once([g for g in out if twin.get(g["mra"]) not in shown] if twin else out)

def menu_row(g, menu):
    """the game's row as this menu uses it: games.csv ccw "osd lo-hi=v" = the stock picture is wrong in both menus (Tac/Scan: sideways),
    so CCW has a core setting of its own next to the CW one. "osd lo-hi=v hdmi lo-hi=v": the core turns its HDMI picture with another option (Battlantis)"""
    c = g.get("ccw") or ""
    if menu == "ccw" and c.startswith("osd "):
        crt, _, hdmi = c[4:].partition(" hdmi "); g = dict(g, cw="up", fix="osd", osd_bits=hdmi if hdmi and hdmi_screen() else crt, ccw="")
    # "pos lo-hi=v" (CCW) / "cwpos lo-hi=v" (CW): the picture is the right way up as stock in that menu, but sits too low on a CRT: our own
    # copy (own setname) with the core's picture position option set; the MRA's own DIPs, no flip
    for m, k in (("ccw", "pos "), ("cw", "cwpos ")):
        if menu == m and c.startswith(k): g = as_shipped(g, menu, c[len(k):], "picture position")
    return screen_row(g, menu) if g.get("crt_bits") else g

def as_shipped(g, menu, bits, note):
    """the row of a game that is the right way up as shipped, as our own copy with these core options set"""
    return dict(g, cw="down" if menu == "cw" else "up", fix="osd", osd_bits=bits, dip_default="", dip_note=note, ccw="", posonly="1")

SCREEN = [None]      # this Install's Screen type, True: an HDMI screen
def hdmi_screen():
    if SCREEN[0] is None: SCREEN[0] = arcade_hdmi()
    return SCREEN[0]

def screen_row(g, menu):
    """games.csv crt_bits "lo-hi=v": core options for a CRT (a refresh rate it holds better). An HDMI screen gets the core's own, 0. Both are our own
    copy with the same setname: what else the player set in it stays when the Screen type changes"""
    bits = re.sub(r"=\d+", "=0", g["crt_bits"]) if hdmi_screen() else g["crt_bits"]; g = dict(g, crt_bits="", screen_bits=bits)
    if place(g, menu, True) == "link": return as_shipped(g, menu, bits, "for a CRT")
    return dict(g, osd_bits="+".join(x for x in (g["osd_bits"], bits) if x))

def needs_flip(g, menu):
    """True = the picture must turn 180 for this menu, False = shows right as it is, None = unknown"""
    if g["cw"] not in ("up", "down"): return None
    return (g["cw"] == "down") if menu == "cw" else (g["cw"] == "up")

def one_way(g, menu):
    """games.csv ccw: "only" = not in CW at all (our CCW copy of a game that is right as it is in CW), "never" = not in CCW at all"""
    return g.get("ccw") == ("only" if menu == "cw" else "never")

LISTED = ("link", "dip", "osd", "nvram", "scaler")      # the places (place) that are in the list or the menu

def place(g, menu, scaler):
    """where a game goes: 'link' / 'dip' / 'osd' / 'nvram' / 'scaler' (main list) or 'nofix' / 'scaler-off' / 'untested' / 'hangs' / 'broken' / 'not15' (Other)"""
    g = menu_row(g, menu)
    if g["fix"] == "own": return "one-way"      # our own MRA on our core takes its place in both menus (the fallback brings it back)
    if g["fix"] == "hangs": return "hangs"      # its core froze the MiSTer while loading it
    if g["fix"] == "broken": return "broken"    # doesn't start on its stock core (black screen)
    if g["fix"] == "parked": return "parked"    # a CRT doesn't hold its sync or shows nothing, or it isn't a game: in no menu and no Other folder
    if g["fix"] == "horizontal": return "horizontal"    # the core puts out a landscape picture: in no menu and no Other folder
    if one_way(g, menu): return "one-way"
    nf = needs_flip(g, menu)
    if nf is None: return "untested"
    if g.get("ccw") == "not15" and not (nf and g["scaler_bits"]): return "not15"     # its core sends more than 15 kHz (or no safe signal): only through our scaler section
    if not nf: return "nofix" if menu == "ccw" and g.get("ccw") == "nofix" else "link"   # ccw=nofix: horizontal game, sideways on CCW too
    if g["fix"] in ("osd", "dip"): return g["fix"]
    if g["fix"] == "nvram" and os.path.isfile(nv_src(g)): return "nvram" if nv_verified(g) else "untested"   # never an untested save
    if g["scaler_bits"]: return "scaler" if scaler else "scaler-off"
    return "nofix"

OWN_MADE = os.path.join(HERE, ".mra_made")     # own MRAs made on this MiSTer (not in mra/: data updates replace it)
_ownmade = {}
def made_mra(name):
    """an own MRA that is not shipped, because the official MRA holds the game's sound samples (mra/made.json): the official
    MRA on this MiSTer with a few lines changed, kept in .mra_made/. None when the official file is missing or is not
    the tested one (the md5 of the made file says so)"""
    if "recipes" not in _ownmade:
        try: _ownmade["recipes"] = json.load(open(os.path.join(OWN, "made.json"), encoding="utf-8"))
        except (OSError, ValueError): _ownmade["recipes"] = {}
    r = _ownmade["recipes"].get(name) if isinstance(_ownmade["recipes"], dict) else None
    if not isinstance(r, dict) or not isinstance(r.get("edits"), list): return None
    out = os.path.join(OWN_MADE, name)
    try:
        if os.path.isfile(out) and _ownmade.get(name) == stamp(out): return out
        if os.path.isfile(out) and md5(out) == r.get("md5"): _ownmade[name] = stamp(out); return out
        off = next((q for q in (os.path.join(b, str(r.get("from", ""))) for b in (ARC, HID)) if os.path.isfile(q)), None)
        if not off: return None
        data = open(off, "rb").read()
        for old, new in r["edits"]:
            if data.count(old.encode()) != 1: return None
            data = data.replace(old.encode(), new.encode())
        if md5_bytes(data) != r.get("md5"): return None
        put_made(out, data); _ownmade[name] = stamp(out)
    except (OSError, ValueError, TypeError, AttributeError): return None
    return out

_LOOK = {"on": False, "dirs": {}, "kept": {}}
def look_once(on=True):
    """the setup counts games: each folder is listed once instead of asking the card for every game and zip (a lookup in a folder of
    thousands of files is slow there), and a file listed in the caches counts as unchanged until look_changed has asked"""
    _LOOK.update(on=on, dirs={}, kept={})

def look_again():
    """an Install, Remove or Scan now: the folders are listed again. The files changed since are found by their size and date"""
    _LOOK["dirs"].clear(); _LOOK["kept"].clear(); _LOOK["asked"] = True

def is_file(p):
    if not _LOOK["on"]: return os.path.isfile(p)
    d, b = os.path.split(p); s = _LOOK["dirs"].get(d)
    if s is None:
        try:
            with os.scandir(d) as found: s = {e.name.lower() for e in found if not e.is_symlink() or os.path.isfile(e.path)}
        except OSError: s = set()
        _LOOK["dirs"][d] = s
    return b.lower() in s

def look_changed():
    """the files look_once took as unchanged that aren't: they are read again when next asked for"""
    out = []
    for p, key in list(_LOOK["kept"].items()):
        try: now = _stamp(p)
        except OSError: now = ""
        if now != key: out.append(p)
    changed_since(out); return out

def changed_since(paths):
    for p in paths:
        _LOOK["kept"].pop(p, None)
        for k in ("mras", "zips"): _rc and _rc[k].pop(p, None)

def src_path(rel):
    """the game's MRA where it is now: in _Arcade, or in the hidden folder; one of ours: shipped, or made here; one of More vertical games: in more/"""
    if rel.startswith("@own/"):
        p = os.path.join(OWN, rel[5:]); return p if os.path.isfile(p) else made_mra(rel[5:])
    if is_more(rel):
        p = os.path.join(MORE, rel[6:]); return p if os.path.isfile(p) else None
    return once(("src", rel), lambda: arcade_path(rel))

def arcade_path(rel):
    for base in (ARC,) if author_root(rel) else (ARC, HID):
        p = os.path.join(base, rel)
        if is_file(p): return p
    return None

def gen_setname(g, menu):
    """the setname of a flipped copy with its own .CFG: games.csv "own_set" when another core has the same setname (Chequered
    Flag FF / TomSVR: they would share one .CFG), else the game's; the data build fails on a clash"""
    return new_setname(g.get("own_set") or g["setname"] or g["core"], menu)

def new_setname(s, menu):
    t = "_" + TAG[menu]
    return (s[:31 - len(t)] + t) if s else ""

def kept_setname(g, sn, menu):
    """the setname of a copy that only needs to start from the defaults (an as-is game, or a DIP or test-menu flip, whose
    original has saved settings or an ini section that would change it): it names the core, because a set on two cores
    must not share one .CFG with the other core's flipped copy (Ikari Warriors, Alcon / ASO)"""
    t = "_a" + hashlib.md5((g.get("rbf") or g["core"] or "").lower().encode()).hexdigest()[:4] + "_" + TAG[menu]
    return sn[:31 - len(t)] + t

UNKNOWN_FLIP = "(the flip option of this core is not known)"
def ownsn_seed(m, menu):
    """the record of which copies have a setname of their own (see own_choice), for an Install before that record: read
    from the entries the last Install made"""
    rec = m.setdefault("ownsn", {})
    def iscopy(p): return os.path.basename(p).startswith(os.path.basename(m["src"][p][0])[:-4] + f" [{menu.upper()}]")    # not its source's name
    for p, mm in list(m["files"].items()):      # older records have "shared" for these: "copy"
        if mm == menu and m["src"].get(p) and "_Organized" not in p and iscopy(p) and rec.get(menu + "\t" + m["src"][p][0]) == "shared":
            rec[menu + "\t" + m["src"][p][0]] = "copy"
    if any(k.startswith(menu + "\t") for k in rec): return
    pat = re.compile(r"_a[0-9a-f]{4}_" + TAG[menu] + r"$")
    for p, mm in list(m["files"].items()):
        if mm != menu or not m["src"].get(p) or "_Organized" in p: continue
        try: sn = mra_tag(read_text(p), "setname")
        except OSError: continue
        rec[menu + "\t" + m["src"][p][0]] = "own" if sn and pat.search(sn) else "copy" if iscopy(p) else "shared"
    for p, mm in list(m["links"].items()):
        if mm != menu or "_Organized" in p or not os.path.islink(p): continue
        t = os.path.realpath(p)
        if t.startswith(os.path.realpath(ARC) + os.sep): rec.setdefault(menu + "\t" + os.path.relpath(t, os.path.realpath(ARC)).replace(os.sep, "/"), "shared")

_renamed = {}       # (set name, core) -> the record key of an entry whose MRA is gone (filled once per Install)
def renamed_key(m, menu, g):
    """the record key of the same game under the MRA name it had before update_all renamed it, or None"""
    if menu not in _renamed:
        d = _renamed[menu] = {}; by = {x["mra"]: x for x in games()}
        for k in m.get("ownsn", {}):
            mra = k[len(menu) + 1:]
            if k.startswith(menu + "\t") and not mra.startswith("@own/") and mra in by and not src_path(mra):
                for c in game_keys(by[mra]): d.setdefault(c, k)
    return next((_renamed[menu][c] for c in sorted(game_keys(g)) if c in _renamed[menu]), None)

def _hash(*ps):
    h = hashlib.md5(); n = 0
    for p in ps:
        try: b = open(p, "rb").read()
        except OSError: continue
        h.update(os.path.basename(p).encode() + b"\0" + b); n += 1
    return h.hexdigest() if n else None

def shared_stamp(setname, mra):
    """what the original game's saved settings are now: {"cfg" / "dip" / "nvram": md5}, only those that are there"""
    b = os.path.basename(mra)[:-4]
    x = {"cfg": _hash(*cfg_files(setname)), "dip": _hash(os.path.join(CFG, "dips", b + ".dip")), "nvram": _hash(os.path.join(NVR, b + ".nvm"))}
    return {k: v for k, v in x.items() if v}

def ownsn_off(m, menu):
    """a menu goes: the record of its choices stays, with a stamp of each game's shared settings, so the next Install can tell options
    saved in the entries (they count again) from settings changed in the original game meanwhile (judged again).
    The other menu's as-is and DIP entries share the .CFG too: what was saved while that one was installed isn't a change"""
    rec = m.get("ownsn", {}); by = {g["mra"]: g["setname"] or g["core"] for g in games()}; cfg_files("", fresh=True); now = {}
    def st(mra):
        if mra not in now: now[mra] = shared_stamp(by.get(mra, ""), mra)
        return now[mra]
    off = m.setdefault("ownsn_off", {}); off[menu] = {}
    for k, v in rec.items():
        if not k.startswith(menu + "\t") or v == "own": continue
        mra = k[len(menu) + 1:]; x = st(mra)
        if x: off[menu][k] = x
        for o in DIRS:
            if o != menu and o in off and rec.get(o + "\t" + mra) in ("shared", "copy"):
                y = dict(off[o].get(o + "\t" + mra) or {}); y.pop("cfg", None)
                if x.get("cfg"): y["cfg"] = x["cfg"]
                off[o][o + "\t" + mra] = y

KNOWN_DIP_FLIP = "dip: a saved DIP setting has the flip switch changed"
def own_choice(m, menu, g, why, link=True):
    """a copy keeps the choice of the Install before: options saved in the TATE entry (it shares the original's saves)
    aren't taken for the original's at the next Install, and a copy keeps its setname or file name, with the options and
    saves made under it. link: an as-is entry (a link, or a copy of its own name: "copy"). Returns the reasons, or "".
    The record: "own" (own setname), "copy" (own name, the original's setname) or "shared"; it outlives Remove (ownsn_off)"""
    key = menu + "\t" + g["mra"]; rec = m.setdefault("ownsn", {}); old = key if key in rec else renamed_key(m, menu, g); prev = rec.get(old)
    if old != key and prev == "copy": prev = "shared"       # the new name has no .dip of its own yet
    parts = [w for w in why.split("; ") if w]
    changed = ()        # the shared settings changed while this menu was away: judged as at a first Install
    off = m.get("ownsn_off", {}).get(menu)
    if off is not None and prev in ("shared", "copy"):
        was = off.get(old) or {}; now = shared_stamp(g["setname"] or g["core"], g["mra"]); changed = {k for k in ("cfg", "dip", "nvram") if was.get(k) != now.get(k)}
        o = "ccw" if menu == "cw" else "cw"
        if o + " there" not in _renamed: _renamed[o + " there"] = o not in m.get("ownsn_off", {}) and installed(m, o)      # once per Install
        if _renamed[o + " there"] and rec.get(o + "\t" + g["mra"]) in ("shared", "copy"): changed.discard("cfg")
    def counts(w): return w.split(":")[0] in changed or w == KNOWN_DIP_FLIP or (w.startswith("cfg:") and not w.endswith(UNKNOWN_FLIP))
    if prev == "shared": parts = [w for w in parts if counts(w)]       # saves shared with the original, made since: only a known flip setting makes a copy
    elif prev == "copy":
        parts = [w for w in parts if not w.startswith("cfg:") or counts(w)]     # it shares the .CFG as well
        if link and not parts: parts.append("copy: its own copy from an earlier Install")
    elif prev == "own" and not any(w.startswith("cfg:") for w in parts): parts.append("cfg: its own setname from an earlier Install")
    rec[key] = "own" if any(w.startswith("cfg:") for w in parts) else "copy" if link and parts else "shared"
    return "; ".join(parts)

def copy_name(mra, menu):
    return f"{mra[:-4]} [{menu.upper()} flip].mra"

NO_BIT0 = {"Seta", "RT-SMSSysE-GameFlip", "RT-Tank-AddFlip", "Arcade-SNKTripleZ80", "RT-RingKing", "RT-MCR3Scroll-AddFlip", "RT-NextSpaceMD-AddFlip", "RT-CrazyKong", "Arcade-Alpha68kN", "RT-TimePilot", "RT-TimePilot84", "RT-jtmzone", "RT-DataEastLiberation-BW", "PinballAction", "RT-MCR2", "RT-Starforce", "RT-jtsbaskt", "Arcade-PWB351024A", "RT-PWB351024A"}    # CFG with bit 0 (O0,Reset) clear: checked on a CRT

def cfg_bytes(bits, core=""):
    """'lo-hi=v', or several joined with + -> 16-byte status word with only those options set (bit 0 = reset, as Main writes it)"""
    n = 0 if core in NO_BIT0 else 1
    for b in bits.split("+"): rng, v = b.split("="); n |= int(v) << int(rng.split("-")[0])
    return n.to_bytes(16, "little")

def flip_word(specs):
    """(mask, value) of 'lo-hi=v' settings in the status word"""
    mask = val = 0
    for lo, hi, v in re.findall(r"(\d+)(?:-(\d+))?=(\d+)", "+".join(specs)):
        lo = int(lo); mask |= ((1 << (int(hi or lo) - lo + 1)) - 1) << lo; val |= int(v) << lo
    return mask, val

_flips = {}
def flip_specs(g):
    """every flip setting a settings file of this game can hold: the rows that share its name for the file, each with its stock-core
    fallback and with the official core's setting of official_flips.csv (used or not on this MiSTer)"""
    if not _flips:
        off = {(s, c): f for s, c, _, _, f in core_rules()}
        for x in games():
            alt = [x, off.get((x["setname"], our_core(x)), {})]
            try: alt += [json.loads(x["fallback"])] if x.get("fallback") else []
            except ValueError: pass
            _flips.setdefault(x.get("own_set") or x["setname"] or x["core"], set()).update(
                b for r in alt if isinstance(r, dict) for k in ("osd_bits", "scaler_bits", "ccw", "crt_bits") if r.get(k) for b in re.findall(r"\d+(?:-\d+)?=\d+", str(r[k])))
    return _flips.get(g.get("own_set") or g["setname"] or g["core"], set())

def stamp(p):
    st = os.stat(p); return [st.st_size, int(st.st_mtime)]

def mra_stamp(p):
    """stamp of a game's MRA; an Install asks the card once"""
    return once(("mra", p), lambda: stamp(p))

def same_once(rows_):
    """one row for an MRA listed twice: the same file in two rows (a modified game's official MRA that was also learned), or the same
    bytes in two folders games.csv both lists (_Raiden DX and _RaidenDX: same file name, set name and core). The first row stays;
    others with the same set name differ and stay. Only those few files are read"""
    by = {}; drop = set()
    for i, g in enumerate(rows_):
        if g["setname"] and not g["mra"].startswith("@own/"):
            by.setdefault((g["setname"].lower(), g["core"].lower(), os.path.basename(g["mra"]).lower()), []).append(i)
    for same in by.values():
        if len(same) < 2: continue
        have = set()
        for i in same:
            p = src_path(rows_[i]["mra"])
            try: h = mra_md5(p) if p else None
            except OSError: h = None
            if h in have: drop.add(i)
            elif h: have.add(h)
    return [g for i, g in enumerate(rows_) if i not in drop] if drop else rows_

def uniq(m, dst):
    """two games with the same file name (alternatives of different sets), or a name that is not ours
    already there: number it"""
    base, n = dst[:-4], 2
    while dst in m["links"] or dst in m["files"] or (dst not in _pending and there(dst)):     # ours are out of the manifest by now: a rebuild takes them out first (pending)
        dst = f"{base} ({n}).mra"; n += 1
    return dst

def link(m, menu, target, dst):
    to = relpath(target, os.path.dirname(dst))
    if dst not in m["links"] and dst not in _pending and there(dst) and os.path.islink(dst) and os.readlink(dst) == to: return dst     # the same link, there before us: it stays, and Remove leaves it
    dst = uniq(m, dst)
    make_link(to, dst)
    m["links"][dst] = menu
    return dst          # numbered when the name was taken: the Organized folders link to this one

def bare_title(p):
    """an entry's file name without .mra and the tags in brackets at its end"""
    return re.sub(r"(\s*\[[^\]]*\])+$", "", os.path.splitext(os.path.basename(p))[0])

def menu_titles(m, menu):
    """the games the last Install put into this menu, its folder or TATE Arcade's list (those in Other aren't in it)"""
    return {bare_title(p) for p in main_list(m, menu) + list(m.get("listed", {}).get(menu, ()))}

def other_link(m, menu, other, cat, src, base_name):
    link(m, menu, src, os.path.join(other, CAT[cat], base_name))

def copy_cores(m, used):
    """put the modified cores the menus use into _Arcade/cores; never overwrites (a file already there stays the user's)"""
    dst_dir = os.path.join(ARC, "cores"); n = 0
    for f in sorted(used):
        src, dst = os.path.join(MODC, f), os.path.join(dst_dir, f)
        if os.path.exists(dst):     # ours from before, or the user's own: stays (a deleted one of ours is copied again), unless
            try: cut = dst in m["rbfs"] and core_ok(src) and os.path.getsize(dst) != os.path.getsize(src)      # it is ours and cut short
            except OSError: cut = False
            if not cut or md5(src) != m["rbfs"][dst]: continue
        h = md5(src) if os.path.isfile(src) else ""
        journal("rbf", dst, h); copy_synced(src, dst)
        m["rbfs"][dst] = h; n += 1
        PROG.log("core", f.split("_")[0])
    ex = extra_cores()       # tag the ones that add a flip the original board never had
    m["rbfs_extra"] = sorted(d for d in m["rbfs"] if os.path.basename(d).split("_")[0] in ex)
    if n: say(f"_Arcade/cores: added {n} modified cores")

def remove_cores(m, keep=()):
    """take out the modified cores we copied (only ours, and only if unchanged), except those still used"""
    n = 0
    for p, h in list(m["rbfs"].items()):
        if os.path.basename(p) in keep: continue
        if os.path.isfile(p) and (md5(p) == h or not core_ok(p)):     # unchanged, or left empty by a power cut
            os.remove(p)
            n += 1
        del m["rbfs"][p]
    if n: say(f"_Arcade/cores: removed {n} modified cores Install added")

# ---------------------------------------------------------------- cores in an author's own top folder
# Some authors install into a top folder of their own (Rodimus: /media/fat/_RodimusCores/_Arcade/*.mra, its cores in
# _RodimusCores/cores). games.csv names such an MRA from _Arcade: ../_RodimusCores/_Arcade/<file>. The MiSTer looks for
# an MRA's core in <its top folder>/cores, and a menu's cores folder is a link to _Arcade/cores, so Install puts a link to
# each core these games need into _Arcade/cores (only where no core there answers to the <rbf>), made again at each Install
# so it follows the author's newest file, and taken out with the menus. Seven of the cores have the name of an official one
# (Galaxian, Pacman): games.csv gives those a name of their own (core and rbf Rodimus-Galaxian), and link and entry use it.
def author_root(rel):
    """"../_Top/_Arcade" for an MRA path (or folder) in an author's own top folder, else None"""
    x = rel.replace(os.sep, "/").split("/")
    return "/".join(x[:3]) if len(x) >= 3 and x[0] == ".." and x[1].startswith("_") and x[2] == "_Arcade" else None

def author_tops():
    """the author top folders games.csv names (_RodimusCores)"""
    return sorted({author_root(g["mra"]).split("/")[1] for g in games() if author_root(g["mra"])})

def author_core(top, rbf):
    """the file in <top>/cores the MiSTer would load for this <rbf> (its rule: name, then . or _; the last by name), or None"""
    want = rbf.lower(); best = None
    for f in _dir(os.path.join(ROOT, top, "cores")):
        k = f.lower()
        if k.endswith(".rbf") and k.startswith(want) and k[len(want):len(want) + 1] in (".", "_") and (best is None or f > best): best = f
    return best

def author_links(m, menu):
    """the links in _Arcade/cores to the author cores this menu's games need; drops ours no menu needs, or that point at an older file"""
    ac = os.path.join(ARC, "cores"); links = m.setdefault("rbflinks", {}); want = {}
    ourl = {os.path.basename(p).lower() for p in links}; others = [f for f in (core_files() or []) if f not in ourl]
    for g in games():
        root = author_root(g["mra"])
        if not root: continue
        src = src_path(g["mra"]); theirs = (mraknown.Text(KNOWN, src).tag("rbf") if src else "") or g["core"]; rbf = theirs if g.get("modcore") else g.get("rbf") or theirs     # a modified core is a file of its own: the link is for the author's core, used without ours
        if not rbf or (others and have_core(rbf, others)): continue      # a core in _Arcade/cores answers to it: the MiSTer takes that one
        f = author_core(root.split("/")[1], theirs)
        if f: want[os.path.join(ac, rbf + f[len(theirs):])] = os.path.join("..", "..", root.split("/")[1], "cores", f)
    m.setdefault("linkused", {})[menu] = sorted(want)
    author_links_settle(m, want)

def author_links_settle(m, want=None):
    """make the wanted links, take out ours that no installed menu needs (want: this menu's, with the others' records)"""
    links = m.setdefault("rbflinks", {}); used = {p for v in m.get("linkused", {}).values() for p in v}; want = want or {}
    for p, t in list(links.items()):
        if p in used and (p not in want or want[p] == t): continue
        if os.path.islink(p) and os.readlink(p) == t: os.remove(p)
        del links[p]
    n = 0
    for p, t in sorted(want.items()):
        if p in links or os.path.lexists(p): continue        # a file of the user's with that name: theirs, and the MiSTer finds it
        journal("rbflink", p, t); os.symlink(t, p); links[p] = t; n += 1
    if n: say(f"_Arcade/cores: linked {n} cores from other top folders")

# ---------------------------------------------------------------- More vertical games (Options, Extra core authors)
# Games on cores that no database of update_all has. more_games.json (game data) lists each file: name, size, sha256, the addresses it can come from
# and, for a core, the <rbf> it answers to. games.csv names the MRA of such a game "@more/<file>". Install downloads what isn't here: a core to
# _Arcade/cores, an MRA to more/ next to this file. m["more"] has the sha256 of each file it put there: only these are replaced or taken out, and only
# while unchanged. A file that doesn't come never stops Install: its games are left out, and the next Install tries again.
# "everyone" in more_games.json names the MRAs that come with the switch off too: a game that takes the place of this project's own (core_rules).
MORE = os.path.join(HERE, "more")
MORE_LIST = os.path.join(HERE, "more_games.json")
MORE_TMP = os.path.join(HERE, ".more.part")
MORE_ROOM = 64 << 20        # stays free on the card for the rest of Install

def more_on(t=None):
    """the "More vertical games" tick; off when there is no menu they could be in"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("more") and (t.get("cw") or t.get("ccw")))

def is_more(mra): return str(mra).startswith("@more/")

_MORE = [None, None]      # more_games.json: its state and what is in it
def more_list():
    """more_games.json, None when it is missing or damaged"""
    now = file_state(MORE_LIST)
    if now is None or now != _MORE[0]:
        try:
            with open(MORE_LIST, encoding="utf-8") as f: x = json.load(f)
            files = [{"name": os.path.basename(e["name"]), "rbf": e.get("rbf"), "size": int(e["size"]), "sha256": str(e["sha256"]), "urls": list(e["urls"])} for e in x["files"]]
            _MORE[:] = now, {"files": files, "everyone": {"@more/" + n for n in x.get("everyone") or ()}}
        except (OSError, ValueError, KeyError, TypeError, AttributeError): _MORE[:] = now, None
    return _MORE[1]

def more_everyone():
    """the games of more_games.json that don't wait for the switch"""
    return (more_list() or {}).get("everyone", set())

def more_files():
    """{path on this MiSTer: its entry in more_games.json}, None when the list is missing or damaged. A core comes before its games"""
    x = more_list()
    return x and {os.path.join(ARC, "cores", f["name"]) if f["rbf"] else os.path.join(MORE, f["name"]): f for f in x["files"]}

def more_games(t=None):
    """the switch's games for the menus ticked in t (both while none is): some are the right way up in one menu only"""
    return [g for g in more_rows(t) if g["mra"] not in more_everyone()]

def more_rows(t=None):
    menus = ticked_menus(settings()["ticks"] if t is None else t) or list(DIRS)
    return [g for g in games() if is_more(g["mra"]) and any(not one_way(g, menu) for menu in menus)]

def more_wanted(t):
    """the games whose files belong on this MiSTer with these ticks"""
    return more_rows(t) if more_on(t) else [g for g in more_rows(t) if g["mra"] in more_everyone()] if ticked_menus(t) else []

def more_here():
    """the MRAs (games.csv) of the games whose MRA and core are on this MiSTer"""
    there = [g for g in games() if is_more(g["mra"]) and src_path(g["mra"])]; cores = core_files() or [] if there else []
    return {g["mra"] for g in there if have_core(g["core"], cores)}

def more_count(t=None):
    """(how many of the switch's games for the ticked menus have their files here, how many there are)"""
    listed = {g["mra"] for g in more_games(t)}
    return len(more_here() & listed), len(listed)

def more_sync(m, t=None):
    """download the files the ticks t need and that aren't here, take out the others. No ticks: take all of ours out"""
    global _games
    try: more_match(m, more_wanted(t) if t is not None else [])
    except OSError as e: ulog(f"More vertical games: stopped ({e})")
    _games = None           # a game of the list can stand in for a learned one, or the other way round
    if t is not None and more_on(t): say("More vertical games: {} of {}".format(*more_count(t)))

def more_match(m, wanted):
    """wanted: the games whose files belong on this MiSTer"""
    listed = more_files() if wanted else {}; rec = m.setdefault("more", {})
    if listed is None: ulog("More vertical games: more_games.json can't be read, the files here stay as they are"); return
    cores, mras = {g["core"] for g in wanted}, {os.path.join(MORE, g["mra"][6:]) for g in wanted}
    want = {p: f for p, f in listed.items() if p in mras or f["rbf"] in cores}
    now = {p: sha256_file(p) if core_ok(p) else "" for p in {*rec, *want}}
    ours = {p for p in rec if now[p] in ("", *rec[p])}
    want = {p: f for p, f in want.items() if not f["rbf"] or more_core_wins(f, {os.path.basename(p) for p in ours})}
    todo = {p: f for p, f in want.items() if now[p] != f["sha256"] and (p in ours or not os.path.lexists(p))}
    if todo:
        for p, f in todo.items(): rec[p] = [x for x in (now[p], f["sha256"]) if x]      # both, until it is known which one is there
        save_manifest(m, sync=True)
        got = more_download(todo)
        for p, f in todo.items():
            rec[p] = [f["sha256"]] if p in got else [now[p]]
            if not rec[p][0]: del rec[p]
    waiting = [f["rbf"] for p, f in want.items() if f["rbf"] and not core_ok(p)]
    for p in [p for p in rec if p not in want]:
        if any(have_core(r, [os.path.basename(p).lower()]) for r in waiting): continue       # the older core stays until the new one is here
        if p in ours and os.path.isfile(p): os.remove(p); ulog(f"More vertical games: removed {os.path.relpath(p, ROOT)}")
        del rec[p]
    if os.path.isdir(MORE) and not _dir(MORE): os.rmdir(MORE)

def more_core_wins(f, ours):
    """the listed core is the one the MiSTer would load: no other file of that core is here, or only older ones with a date in their name (the
    MiSTer takes the last by name). Those stay, untouched, and are used again when ours goes. ours: names of the files put there by Install"""
    try: there = [n for n in os.listdir(os.path.join(ARC, "cores")) if n not in ours and n.lower().endswith(".rbf") and have_core(f["rbf"], [n.lower()])]
    except OSError: return True
    return all(re.search(r"_\d{8}[a-z]?\.rbf$", n, re.I) and n < f["name"] for n in there)

def more_download(todo):
    """the files of todo, each from the first address that has the right one; the paths that came. Two connection failures in a row end it"""
    got = set(); failed = 0
    for n, (p, f) in enumerate(todo.items(), 1):
        PROG.step(f"More vertical games: file {n} of {len(todo)}")
        if shutil.disk_usage(HERE).free < f["size"] + MORE_ROOM: ulog("More vertical games: not enough room on the storage, the rest isn't downloaded"); break
        for url in f["urls"]:
            why, connected = more_fetch(url, p, f); failed = 0 if connected else failed + 1
            if not why: got.add(p); ulog(f"More vertical games: downloaded {os.path.relpath(p, ROOT)}"); break
            ulog(f"More vertical games: {os.path.basename(p)} didn't come from {url} ({why})")
            if failed == 2: ulog("More vertical games: no connection, the next Install tries again"); return got
    return got

def more_fetch(url, dst, f):
    """one file from one address, checked before it takes its place: (what went wrong or "", the server answered)"""
    import http.client
    try:
        fetch(url, MORE_TMP, timeout=None)
        if os.path.getsize(MORE_TMP) != f["size"] or sha256_file(MORE_TMP) != f["sha256"]: return "not the tested file", True
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(MORE_TMP, "rb+") as x: os.fsync(x.fileno())
        os.replace(MORE_TMP, dst)
        return "", True
    except FileNotFoundError: return "the server doesn't have it", True
    except (OSError, http.client.HTTPException) as e: return str(e)[:120] or type(e).__name__, False
    finally:
        if os.path.exists(MORE_TMP): os.remove(MORE_TMP)

# ---------------------------------------------------------------- saved settings of the original game
# An as-is entry is a link: it shares the original MRA's config/dips/<MRA name>.dip and config/nvram/<MRA name>.nvm, and the
# <setname>.CFG (or <setname>_v<N>.CFG). A save that turns the picture (Batrider USA's 2023 .dip with Flip on) turns our entry too. Such an entry
# becomes its own copy, "<name> [CW].mra" (own .dip/.nvm; with a CFG reason also its own setname <set>_vcw), which starts
# from the MRA's defaults. Checked at every Install; an entry keeps the choice of the Install before (own_choice), so options
# saved in it stay. Saves stay the user's: Install changes only the flip bits of a .CFG it wrote (newer data, or Modified
# core files switched), and keeps every other option in it.
_flipinfo = None
def flip_info():
    """{core: [osd 'lo-hi=v', ...]} of our core flips, the cores whose flip is a test-menu save, {(setname, core): dip_default}"""
    global _flipinfo
    if _flipinfo is None:
        osd, nv, dip = {}, set(), {}
        for g in rows(True):
            c = g.get("rbf") or g["core"]
            if g["fix"] == "osd" and g["osd_bits"]: osd.setdefault(g["core"], set()).add(g["osd_bits"]); osd.setdefault(c, set()).add(g["osd_bits"])
            if (g["ccw"] or "").startswith("osd "): osd.setdefault(g["core"], set()).update(g["ccw"][4:].split(" hdmi ")); osd.setdefault(c, set()).update(g["ccw"][4:].split(" hdmi "))
            if g["fix"] == "nvram": nv.update({g["core"], c})
            if g["fix"] == "dip" and g["dip_default"]: dip[(g["setname"], g["core"])] = g["dip_default"]   # per core: an [MD] twin has its own DIP layout
        _flipinfo = ({k: sorted(v) for k, v in osd.items()}, nv, dip)
    return _flipinfo

def hexbytes(v):
    """an MRA switches default as bytes: "ff,7f", "FF 00" and "ffff" (byte pairs) all count"""
    out = []
    for x in re.split(r"[,\s]+", v.strip()):
        if x.lower().startswith("0x"): x = x[2:]
        if len(x) > 2 and len(x) % 2 == 0: out += [x[i:i + 2] for i in range(0, len(x), 2)]
        elif x: out.append(x)
    try: return bytes(int(x, 16) for x in out)
    except ValueError: return b""

_cfgnames = {}
def cfg_files(sn, fresh=False):
    """the saved core settings of a setname: <setname>.CFG and <setname>_v<N>.CFG (a core with a config version, e.g. IGSPGM
    _v1). All of them count: which version the installed core reads is not known here. One folder listing per Install."""
    if fresh or not _cfgnames:
        _cfgnames.clear(); _cfgnames[""] = []
        for f in sorted(os.listdir(CFG)) if os.path.isdir(CFG) else []:
            k = re.fullmatch(r"(.+?)(_v\d+)?\.CFG", f)
            if k: _cfgnames.setdefault(k.group(1), []).append(f)
    return [os.path.join(CFG, f) for f in _cfgnames.get(sn, [])] if sn else []

INI_RISK = None      # the user's own risky [setname] sections, read once per run
def saved_setting(g, text, launch_name):
    """why the original game's saved settings would change this as-is entry (text: mraknown.Text), or "" (reasons: dip, cfg, nvram)"""
    global INI_RISK
    osd, nvcores, dipflip = flip_info(); why = []
    dp = os.path.join(CFG, "dips", launch_name[:-4] + ".dip")
    if os.path.isfile(dp):
        have = open(dp, "rb").read()
        sw = text.dips(); base = hexbytes(sw) if sw else b""
        flip = hexbytes(dipflip.get((g["setname"], g["core"]), ""))
        if sw is not None and not base and flip: base = bytes(len(flip))     # default="DSW" (Kid no Hore Hore bootlegs): all zeros
        if base and flip and len(flip) == len(base):        # the flip DIP is known: only its bits
            mask = bytes(a ^ b for a, b in zip(base, flip))
            if any((h ^ b) & k for h, b, k in zip(have, base, mask)): why.append("dip: a saved DIP setting has the flip switch changed")
        elif base and have[:len(base)] != base: why.append("dip: saved DIP settings differ from the MRA's defaults")
        elif not base and any(have): why.append("dip: saved DIP settings")
    sn = text.tag("setname") or g["setname"]
    for cp in cfg_files(sn):
        if not os.path.isfile(cp): continue
        have = int.from_bytes(open(cp, "rb").read()[:16], "little")
        known = osd.get(g.get("rbf") or g["core"]) or osd.get(g["core"])
        if known:
            for b in [x for k in known for x in k.split("+")]:
                rng, _ = b.split("="); lo, hi = map(int, rng.split("-"))
                if (have >> lo) & ((1 << (hi - lo + 1)) - 1): why.append(f"cfg: the saved core settings have the flip option on (bits {rng})"); break
        elif have & ~1: why.append("cfg: saved core settings (the flip option of this core is not known)")
        if any(w.startswith("cfg:") for w in why): break
    if INI_RISK is None: INI_RISK = {s.lower() for s in scaler_risk(ini_read())} if os.path.exists(INI) else set()
    if sn.lower() in INI_RISK: why.append(f"cfg: the MiSTer.ini section [{sn}] sends it through the scaler with no 15 kHz mode")
    np_ = os.path.join(NVR, launch_name[:-4] + ".nvm")
    if os.path.isfile(np_) and (g["core"] in nvcores or (g.get("rbf") or "") in nvcores):
        why.append("nvram: a saved EEPROM/NVRAM of a game whose flip is kept there")
    return "; ".join(why)

def case_rename(m, menu, old, name):
    """a menu folder whose new name differs only in capitals: renamed in place (through a temporary name), and every path
    in the record moved with it, so this Install finds its entries (otherwise half the menu came back as "(2)" copies)"""
    a, b = os.path.join(ROOT, old), os.path.join(ROOT, name)
    if os.path.isdir(a) and not os.path.islink(a):
        names = os.listdir(ROOT)
        if old in names and name not in names:       # a case-sensitive file system with both names would need a real rename
            tmp = b + ".vm-rename"; os.rename(a, tmp); os.rename(tmp, b)
        elif old in names and name in names: return  # two folders (case-sensitive card): the normal rename handles it
    pa = a + os.sep
    def mv(p): return b + os.sep + p[len(pa):] if p.startswith(pa) else p
    for k in ("links", "files", "corelinks", "src", "linkto"):
        if isinstance(m.get(k), dict): m[k] = {mv(p): v for p, v in m[k].items()}
    for k in list(_LINKTO): _LINKTO[mv(k)] = _LINKTO.pop(k)
    m.setdefault("dirs", {})[menu] = name; _names.clear(); _made.clear()
    save_manifest(m)
    ulog(f"{menu}: folder renamed {old} -> {name} (capitals only)")

def moved_menus(m):
    """a menu folder renamed, hidden (".[ TATE CW ]") or moved into another folder by hand gets its recorded name back, so Install and
    Remove find it. Another folder is only looked for when none of the recorded entries are left at their place: while some are, one
    with the same entries is a copy the user keeps. Two such folders, or something else under the name: nothing is touched"""
    homes = {}; recorded = {}
    for menu in DIRS:
        home = os.path.join(ROOT, m.get("dirs", {}).get(menu) or DIRS[menu]) + os.sep
        rel = [p[len(home):] for k in ("files", "links") for p, mm in m[k].items() if mm == menu and p.startswith(home)]
        if rel: homes[menu] = home; recorded[menu] = rel
    def holds(d, menu):
        some = recorded[menu][::max(1, len(recorded[menu]) // 50)]
        return sum(os.path.lexists(os.path.join(d, r)) for r in some) >= 0.8 * len(some)
    def subs(d):
        try: return [e.path for e in os.scandir(d) if e.name[:1] in "_." and e.is_dir(follow_symlinks=False)]
        except OSError: return []
    for menu, home in homes.items():
        if any(os.path.lexists(home + r) for r in recorded[menu]): continue
        tops = [d for d in subs(ROOT) if d != ARC]
        found = [d for d in tops + [y for x in tops for y in subs(x)] if holds(d, menu) and d + os.sep not in homes.values()]
        if not found: continue
        name = os.path.relpath(home, ROOT); at = ", ".join(os.path.relpath(d, ROOT) for d in found)
        prune_dirs(home[:-1])        # the old name made again, empty
        if len(found) > 1 or os.path.lexists(home[:-1]): ulog(f"{menu}: the menu folder {name} was moved or renamed by hand (now {at}?): left as it is"); continue
        try: os.rename(found[0], home[:-1])
        except OSError as e: ulog(f"{menu}: the menu folder is {at} now, it can't be moved back ({e})"); continue
        ulog(f"{menu}: the menu folder {name} was {at} (moved or renamed by hand): moved back"); say(f"{at}: the {menu.upper()} folder, moved or renamed by hand: back to {name}")
    if len(homes) == 2 and all(holds(homes[o], menu) and not holds(homes[menu], menu) for menu, o in (("cw", "ccw"), ("ccw", "cw"))):
        ulog("the CW and CCW menu folders look swapped by hand: left as they are")
    _names.clear(); _made.clear()

def make_cores_link(m, menu, d):
    """the menu folder d and its link "cores", where the MiSTer looks for the games' cores"""
    cores = os.path.join(d, "cores")
    mkdirs(d)
    if _pending.get(cores) == "corelinks":
        _pending.pop(cores)
        if os.path.islink(cores): m.setdefault("corelinks", {})[cores] = menu    # ours from the last Install: kept
    if cores not in m.get("corelinks", {}) and not os.path.lexists(cores):      # none (the folder or the link deleted by hand): made again
        journal("corelinks", cores); os.symlink(os.path.relpath(os.path.join(ARC, "cores"), d), cores); _added(cores); m.setdefault("corelinks", {})[cores] = menu

# ---------------------------------------------------------------- TATE Arcade only: a list in place of the menu folder
# With "TATE Arcade only" a menu has no folder. Its entries are in tate_arcade/list.zip, each with the path it would have: list.json names
# the official MRA, the changes to make in it (mracopy.make), the core options that turn the picture and the first save. MRAs of our own and
# the saves are in the zip too, so newer game data can't take them away before the next Install. tate_arcade/copies.py puts the entry together
# when its game starts, in memory, under the entry's file name and with its set name: the MiSTer finds the same .dip, .CFG, .nvm, button map
# "options" is the .CFG a game starts from (crt_bits), written only while it has none, so what the player saves there stays.
# and MiSTer.ini section as for the folder's entry. m["listed"]: {menu: {path: [official MRA, size, time]}} (without the last two: not changed);
# m["later"]: {path: [menu, what Install would put in it]}, the settings and saves that only appear when a game is played.
_list = [None]      # what install(listed=True) made, until list_write

def list_made(m, e, menu, d, entries, made, used, later):
    """the list of the entries e: those the folder's main list would have, and its alternates"""
    shown = set(main_list(e, menu)); out = []; record = {}; parts = {}
    def part(kind, data):
        name = f"{kind}/{md5_bytes(data)}"; parts[name] = data; return name
    for (dst, g, _), x in zip(entries, made):
        if dst not in shown: continue
        game = {"path": relpath(dst, d)}
        if x["src"].startswith(HERE + os.sep): game["text"] = part("mra", read_text(x["src"]).encode("utf-8"))
        else: game["mra"] = x["src"][len(HID if x["src"].startswith(HID + os.sep) else ARC) + 1:].replace(os.sep, "/")
        if x["save"]: game["save"] = part("nvm", open(x["save"], "rb").read())
        game.update({k: x[k] for k in ("copy", "bits", "options", "ourcore") if x[k]})
        out.append(game); record[dst] = e["src"].get(dst) or [g["mra"]]
    parts["list.json"] = json.dumps({"folder": d, "arcade": ARC, "hidden": HID, "cores": MODC, "saves": NVR, "config": CFG, "games": out}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return {"menu": menu, "record": record, "parts": parts, "used": used, "later": later}

def list_write(m):
    """put the new list in its place, whole or not at all"""
    import io, zipfile
    new = _list[0]; same = KNOWN.same_list(new["parts"], arcade.LIST); buf = io.BytesIO()
    if not same:
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in sorted(new["parts"].items()): z.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_DEFLATED, 1)
    m.setdefault("listed", {})[new["menu"]] = new["record"]; m.setdefault("later", {}).update(new["later"])
    if any(p.startswith(NVR + os.sep) for p in new["later"]) and not os.path.isdir(NVR): m["made_nvr"] = True
    save_manifest(m, sync=True)
    if not same: put_atomic(arcade.LIST, buf.getvalue()); KNOWN.list_made(new["parts"], arcade.LIST)

def adopt_later(m):
    """settings and saves that games of the list made since Install are ours like the ones Install writes for a folder. What is recorded for a
    .CFG is empty: it was saved without the flip, so a folder's Install sets the bits in it. One that has a "start" is what it started from"""
    for p, (menu, was, *how) in m.get("later", {}).items():
        if p in m["cfgs"] or p in m["nvshared"] or not os.path.isfile(p): continue
        if how == ["shared"]:
            if md5(p) == was: m["nvshared"][p] = [menu, was]
        else:
            m["cfgs"][p] = menu
            if p.lower().endswith(".cfg"): m.setdefault("cfgdata", {})[p] = was if how else ""
            else: m["nvdata"][p] = was

def drop_unused_saves(m, menu):
    """the settings and saves of this menu that are still as Install wrote them, and the record of the ones that are gone"""
    for p in [p for p, mm in m["cfgs"].items() if mm == menu]:
        if as_written(m, p): os.remove(p)
        if not os.path.lexists(p): del m["cfgs"][p]; m.get("cfgdata", {}).pop(p, None); m["nvdata"].pop(p, None)
    nvshared_drop(m, menu)

def folder_drop(m, menu):
    """TATE Arcade has the list: the menu's folder goes, with its cores and the settings files nobody changed. Settings and saves that
    somebody did change stay: the games use them from the list too"""
    mine = [(key, p) for key in ("links", "files") for p, mm in m[key].items() if mm == menu]
    cores = [p for p, mm in m.get("corelinks", {}).items() if mm == menu]
    PROG.item(f"clean:{menu}"); PROG.step("Taking out the menu folder")
    for key, p in mine:
        if os.path.islink(p) or os.path.isfile(p): os.remove(p)
        PROG.log("del", os.path.splitext(os.path.basename(p))[0]); del m[key][p]; m["src"].pop(p, None)
    for p in cores:
        if os.path.islink(p): os.remove(p)
        del m["corelinks"][p]
    _names.clear(); _made.clear()
    drop_unused_saves(m, menu)
    m["modused"].pop(menu, None); remove_cores(m, keep={f for v in m["modused"].values() for f in v})
    tops = top_dirs(p for _, p in mine)
    for name in {*tops, *top_dirs(cores), dir_name(menu)}: prune_dirs(os.path.join(ROOT, name))       # also a new name's folder that an Install stopped part way left without games
    for name in tops: say(f"{name}: taken out, its games are in TATE Arcade")

def list_drop(m):
    """the menu folder is there and TATE Arcade uses it, or is off: the list goes"""
    adopt_later(m)
    for k in ("listed", "later"): m.pop(k, None)
    save_manifest(m)
    if os.path.exists(arcade.LIST): os.remove(arcade.LIST)

def install(menu, scaler=False, mod=None, roms=None, gfix=None, adult=None, mras=None, no50=None, noalt=None, newdir=None, coinstart=None, listed=False, show_alts=True):
    """build a menu: decide what each game needs, and write its entry. listed: write no folder; the entries it would have are the list of
    TATE Arcade (list_made), under the same names, so every setting and save goes with the game from one to the other. show_alts: that list
    shows the alternates too (Games to show)"""
    m = load_manifest(); name = dir_name(menu); d = os.path.join(ROOT, name)
    adopt_later(m)
    old = m.get("dirs", {}).get(menu) or (DIRS[menu] if installed(m, menu) else None)   # installs before names: the default
    if old and old != name and installed(m, menu): say(f"{old}: rename -> {name}")
    if old and old != name and old.lower() == name.lower():      # only the capitals change: the card's FAT sees one folder
        case_rename(m, menu, old, name); old = name
    old_ini = list(m["ini"].get(menu, []))
    _renamed.clear()
    ownsn_seed(m, menu); before = menu_titles(m, menu)
    M = menu.upper()
    PROG.item(f"build:{menu}", f"arcade:{menu}"); PROG.step(f"{M}: reading the game list")
    _jmenu[0] = menu
    if listed:      # a folder from before stays until TATE Arcade has the list (folder_drop): its names count as free here
        e = {"links": {}, "files": {}, "src": {}}      # the record of the entries: here, not in m
        for key in ("links", "files"): _pending.update({p: key for p, mm in m[key].items() if mm == menu})
    else:
        e = m
        remove_menu(m, menu, quiet=True, keep_cfg=True, keep_cores=True, rebuild=True)
        make_cores_link(m, menu, d)
    m.setdefault("dirs", {})[menu] = name
    cfg_files("", fresh=True)
    alts = "_Alternatives"; later = {}; other = other_dir(d)
    cnt = dict.fromkeys(("link", "dip", "osd", "nvram", "scaler", "nofix", "scaler-off", "untested", "hangs", "broken", "missing", "noroms", "norom_other", "nocore"), 0)
    author_links(m, menu)        # cores in an author's own top folder (Rodimus), before the check below
    ours = {os.path.basename(p).lower() for p in m["rbfs"]}      # cores from an earlier Install: judged by this one's rows, not by the file
    corefs = core_files(ours); nocore = []; corewant = set()      # a game whose core isn't in _Arcade/cores can't start: Other, until a core comes
    if roms is None: roms = romcheck_on()
    if roms and no_roms():
        roms = False; say("No ROMs found: every game stays in the list (Only games with ROMs)")
    if adult is None: adult = adult_on()
    issues = issues_on()
    noroms = []; needzip = []; away = 0
    ini_add = []; entries = []; made = []; missing = []
    if mod is None: mod = modsel()
    if mras is None: mras = mras_on()
    used = set(); restored = []; nvkept = []; nvback = []; cfgback = []; flipset = []; isolated = []; unread = []
    if gfix is None: gfix = gamefixes_on()
    if no50 is None: no50 = no50_on()
    if noalt is None: noalt = noalt_on()
    if newdir is None: newdir = newdir_on()
    if coinstart is None: coinstart = coinstart_on()
    store = os.path.join(d, ALT_STORE); seen_now = set()
    astore = store if noalt else os.path.join(d, "_Alternatives")      # where the alternates go: hidden (Hide alternate versions) or the folder
    _defer.clear(); _defer_root[0] = d if listed else astore
    gfx = game_fixes(); gstate = m.setdefault("gamefixes", {}); glog = []
    def put_save(g, dst, tmpl):
        """config/nvram/<our copy>.nvm from our template tmpl; a save that is there, or was backed up, is kept"""
        nvp = os.path.join(NVR, os.path.basename(dst)[:-4] + ".nvm"); SAVES_USED.add(nvp)
        if listed:      # put in when the game is first played
            if nvp in m["cfgs"] or not os.path.lexists(nvp): later[nvp] = [menu, md5(tmpl)]
            if not os.path.lexists(nvp) and nv_saved(nvp) is None: return
        gone = nvp in m["cfgs"] and not os.path.exists(nvp)    # ours, deleted since: put it back
        if gone: restored.append(nvp)
        stale = (nvp in m["cfgs"] and os.path.isfile(nvp)
                 and md5(nvp)[:16] in NV_SUPERSEDED.get(g["setname"], ()))   # our wrong template, never played
        if stale: cnt["nvfix"] = cnt.get("nvfix", 0) + 1
        elif (nvp in m["cfgs"] and m["nvdata"].get(nvp) and os.path.isfile(nvp) and m["nvdata"][nvp] != md5(tmpl)
              and md5(nvp) == m["nvdata"][nvp]):          # a corrected template in newer game data, and ours never played: replaced
            journal("nvm", nvp, md5(tmpl)); put_atomic(nvp, open(tmpl, "rb").read())
            m["nvdata"][nvp] = md5(tmpl); cnt["nvnew"] = cnt.get("nvnew", 0) + 1
            return
        if os.path.lexists(nvp) and nvp not in m["cfgs"]: nvkept.append(nvp)     # there before us: never touched and never ours, not even when it is identical
        if gone or stale or (nvp not in m["cfgs"] and not os.path.lexists(nvp)):    # never overwrite a saved one
            if not os.path.isdir(NVR): m["made_nvr"] = True     # so revert takes the folder away again
            if stale: nv_backup([nvp], f"Install: replacing the old save template {os.path.basename(nvp)}")
            back = None if stale else nv_saved(nvp)     # removed earlier and backed up then: the user's own copy
            if back is not None and md5_bytes(back) != md5(tmpl): nvback.append(nvp)
            os.makedirs(NVR, exist_ok=True)
            journal("nvm", nvp, md5(tmpl) if not stale or nvp in m["nvdata"] else "")
            put_atomic(nvp, back if back is not None else open(tmpl, "rb").read())
            m["cfgs"][nvp] = menu
            if not stale or nvp in m["nvdata"]: m["nvdata"][nvp] = md5(tmpl)     # the user's own copy put back differs from this, so it counts as changed and stays
    nvstart = {}        # games.csv mra -> our start-up save (game fixes of type nvram)
    todo = list(rows(mod, mras=mras)); ng = 0 if listed else len(org_groups()); PROG.stage("lead", 1)
    est = PROG.est.pop(menu, None)
    if est is None: est = len(todo) * (PROG.GAME + ng); PROG.add(est)     # apply() plans both menus at the start, so the bar doesn't jump back
    PROG.step(f"{M}: installing MRAs", count=len(todo), per=PROG.GAME)
    for g in todo:
        PROG.tick(PROG.GAME)
        g = menu_row(g, menu)
        src = src_path(g["mra"]); fixed = False; fcore = ""
        if src and not g["mra"].startswith("@own/"): seen_now.add(g["mra"])      # an official MRA on this MiSTer (New games folder)
        r = gfx.get(g["mra"])
        if gfix_waiting(g, r, src, menu, scaler): g = dict(g, fix="broken")
        if r and menu not in (r.get("menus") or [menu]): r = None     # checked in the other menu only: the official file here
        if r and r.get("to_rbf") in LOADFIX: r = None          # the row itself names our core (and falls back with the modified cores tick)
        if r and r["type"] in GFIX_DROP:
            st, why, _ = gfix_state(r, gfix)
            if gstate.get(g["mra"]) != st: glog.append(f"game fix {r['id']} {g['mra']}: {st} ({why})")
            gstate[g["mra"]] = st
            if st == "dropped": cnt["dropped"] = cnt.get("dropped", 0) + 1; continue
            if gfix_dead(r, src, g, menu, scaler): g = dict(g, fix="broken")
            r = None
        if left_out(g, issues): continue
        if adult and g.get("adult"): cnt["adult"] = cnt.get("adult", 0) + 1; continue     # Hide adult games: not in the menu, folders or Other
        if r and r["type"] == "nvram":
            st, why, tmpl = gfix_state(r, gfix)
            if gstate.get(g["mra"]) != st: glog.append(f"game fix {r['id']} {g['mra']}: {st} ({why})")
            gstate[g["mra"]] = st
            if st == "needed": nvstart[g["mra"]] = tmpl
            r = None
        if r:
            fcore = gfix_core(r, g); st, why, use = gfix_state(r, gfix, fcore, ours)
            if gstate.get(g["mra"]) != st: glog.append(f"game fix {r['id']} {g['mra']}: {st} ({why})")
            gstate[g["mra"]] = st
            if use: src = use                       # the fixed copy, or the official file (upstream / off / blocked)
            elif st != "needed": src = None         # an own entry with no official file to fall back on
            fixed = st in ("needed", "unknown") and use is not None
            if fixed and use != src_path(g["mra"]): g = dict(g, gfixed=True)      # a fixed (patched) copy: counts as the script's own files
            if not fixed and gfix_upside(r, src): g = dict(g, fix="none-known", scaler_bits="")     # Other / Upside down
            if not fixed and gfix_dead(r, src, g, menu, scaler): g = dict(g, fix="broken")     # no fixed copy, and the official file doesn't work: Other / Doesn't start
        if not src:         # waited for: the game's own file, or the official one that a fixed copy is made for
            cnt["missing"] += 1; missing.append(r["file"][len("_Arcade/"):] if r and g["mra"].startswith("@own/") and r.get("file", "").startswith("_Arcade/") else g["mra"]); continue
        try: KNOWN.of(src)
        except OSError as e:            # one damaged or unreadable MRA: left out and named, the Install goes on
            unread.append(f"{g['mra']} ({e.strerror or e})"); continue
        base_name = os.path.basename(g["mra"]); fix = place(g, menu, scaler)
        if fix == "parked": cnt["parked"] = cnt.get("parked", 0) + 1; continue
        if fix == "horizontal": cnt["horizontal"] = cnt.get("horizontal", 0) + 1; continue
        if fix == "one-way": continue
        rbf = entry_rbf(g, src, fix) if fix not in ("hangs", "broken") else ""
        if not have_core(rbf, corefs) and not (g.get("modcore") and g["modcore"].lower().startswith((rbf.lower() + "_", rbf.lower() + "."))):
            other_link(e, menu, other, "nocore", src, base_name); cnt["nocore"] += 1; nocore.append([g["mra"], rbf]); continue
        if rbf and not g.get("modcore"): corewant.add(rbf)
        nz = g.get("need_zip") or ""; must = roms_must(g)
        why = rom_problem(src, romfiles.AWAY if must else ()) if roms or must else None
        away += src in AWAY_KEPT and bool(roms or must)
        if why and nz: needzip.append(f"{g['name']}: {nz}")
        if why:                                        # Other / Missing ROMs
            other_link(e, menu, other, "noroms", src, base_name)
            if fix in LISTED: cnt["noroms"] += 1; noroms.append((g, src))      # with its ROMs it is in the list
            else: cnt["norom_other"] += 1
            continue
        if no50 and g["setname"] in HZ50 and fix not in ("nofix", "scaler-off", "untested", "hangs", "broken", "not15"):
            cnt["hz50"] = cnt.get("hz50", 0) + 1; continue      # Hide 50 Hz games: a 60 Hz-only screen may not hold them
        ourcore = bool(g.get("modcore")) and fix not in ("nofix", "scaler-off", "untested", "hangs", "broken", "not15") \
            and bool(g["mra"].startswith("@own/") or fix != "link" or loadfix(g) or (fixed and fcore))       # an as-is official MRA keeps its core
        if ourcore: used.add(g["modcore"])
        if fix in ("nofix", "scaler-off", "untested", "hangs", "broken", "not15"):        # shows upside down: Other folder, not the list
            cnt[fix] = cnt.get(fix, 0) + 1; cat = "not15" if g.get("ccw") == "not15" else "scaler" if fix == "scaler-off" else fix
            if g.get("rbf") and g["rbf"] == g["core"] and not fixed:      # the MRA names the wrong core, which hangs: a copy with the right one
                new = mraknown.Text(KNOWN, src, rbf=g["rbf"])
                if new.fits():
                    od = os.path.join(other, CAT[cat]); dst = uniq(e, os.path.join(od, base_name))
                    write_copy(dst, new)
                    e["files"][dst] = menu; e["src"][dst] = [g["mra"]] + stamp(src_path(g["mra"]) or src); continue
            other_link(e, menu, other, cat, src, base_name); continue
        home = d if g["kind"] in ("main", "main-" + menu) else store if noalt else os.path.join(d, alts)
        st = start_save(g, menu) if fix == "link" and not fixed else None
        copy = {}       # the changes in the entry's MRA (mracopy.make's arguments); bits: core options that turn the picture; save: its first save
        bits = options = ""; save = None; screen = g.get("screen_bits") or ""
        def edited(**edits):
            """the entry's MRA with these changes as well, None when it has no place for one: then they don't count"""
            new = text.plus(**{**copy, **edits})
            if not new.fits(): return None
            copy.update({k: v for k, v in edits.items() if v}); return new
        def entry(dst, how):
            old = bare_title(dst) in before or noalt and dst.startswith(store + os.sep); PROG.log("same" if old else "add", os.path.basename(g["mra"])[:-4], always=bool(before) and not old)
            entries.append((dst, g, how)); made.append({"src": src, "copy": copy, "bits": "+".join(x for x in bits.split("+") if x not in screen.split("+")), "options": options, "save": save, "ourcore": g["modcore"] if ourcore else ""})
        def file_entry(dst, new, count, how):
            """an entry that is a copy of the game's MRA"""
            write_copy(dst, new)
            e["files"][dst] = menu; e["src"][dst] = [g["mra"]] + mra_stamp(src_path(g["mra"]) or src); cnt[count] += 1
            entry(dst, how)
        text = mraknown.Text(KNOWN, src)
        if (fix != "link" or coinstart) and g["setname"] in mracopy.BUTTONS and text.alters(pad=g["setname"]): copy["pad"] = g["setname"]; text = text.plus(**copy)
        if coinstart:
            rule = [MAIN_BUTTON.get(g["setname"]), PARENT.get(g["setname"], g["setname"]) in LAYOUT]
            if text.alters(buttons=rule): copy["buttons"] = rule; text = text.plus(**copy); cnt["coinstart"] = cnt.get("coinstart", 0) + 1
        if st:      # as-is, but with blank NVRAM it waits at a first-start notice: its own copy, with a save of the game's own defaults
            dst = uniq(e, os.path.join(home, f"{base_name[:-4]} [{menu.upper()}].mra"))
            new = edited(setname=gen_setname(g, menu)); save = st
            put_save(g, dst, st); cnt["startsave"] = cnt.get("startsave", 0) + 1
            file_entry(dst, new, "link", "as-is"); continue
        if fix == "link":
            local = g["mra"].startswith("@own/") or fixed or src.startswith(HERE + os.sep)       # from the script folder: copied in
            # a copy that names another core: the MRA names the wrong one, which hangs (meathax's _Meatcores Arbalester / Meta Fox say
            # jtarblst), or a core that fixes the game itself
            rbf = g["rbf"] if not local and g.get("rbf") and (g["rbf"] == g["core"] or loadfix(g)) and text.plus(rbf=g["rbf"]).fits() else None
            why = own_choice(m, menu, g, saved_setting(g, text, base_name))       # the original's saves reach this entry too (same name and setname)
            if not (local or rbf or why or copy):
                dst = link(e, menu, src, os.path.join(home, base_name)); cnt["link"] += 1; entry(dst, "as-is"); continue
            new = edited(setname=kept_setname(g, text.tag("setname") or g["setname"], menu) if "cfg:" in why else None, rbf=rbf)
            if new is None: new, why = edited(rbf=rbf), ""
            if "cfg:" in why: drop_cfg(m, new.tag("setname"))
            dst = uniq(e, os.path.join(home, f"{base_name[:-4]} [{menu.upper()}].mra" if why else base_name))
            if why: cnt["isolated"] = cnt.get("isolated", 0) + 1; isolated.append(f"{g['mra']}: {why}")
            file_entry(dst, new, "link", "as-is"); continue
        dst = uniq(e, os.path.join(home, f"{base_name[:-4]} [{menu.upper()}].mra" if g.get("posonly") else copy_name(os.path.basename(g["mra"]), menu)))
        if fix == "nvram":     # a plain copy: the core names the game's EEPROM file after the MRA file,
            new = text         # so the copy gets its own, with the game's test-menu flip set
            if g.get("rbf"):   # on a modified core that honours the setting (Psikyo SH2)
                new = edited(rbf=g["rbf"])
                if new is None: other_link(e, menu, other, "nofix", src, base_name); cnt["nofix"] += 1; continue
            save = nv_src(g); put_save(g, dst, save)
        elif fix == "dip":
            sw = os.path.join(SWD, g["setname"] + ".xml")
            new = edited(dip_default=g["dip_default"], rbf=g.get("rbf") or None, switches=open(sw, encoding="utf-8").read().strip() if os.path.isfile(sw) else None)
            if new is None: other_link(e, menu, other, "nofix", src, base_name); cnt["nofix"] += 1; continue
            if g["osd_bits"]:   # a core option the DIP needs too (Batrider: Rotate Screen = No + Screen Flip DIP)
                ns = gen_setname(g, menu)
                new = edited(setname=ns); bits = g["osd_bits"]
        else:   # osd or scaler: own setname, so the .CFG (and ini section) apply to our copy only
            ns = gen_setname(g, menu)
            new = edited(setname=ns, dip_default=g["dip_default"] if fix == "osd" else None, rbf=g.get("rbf") or None)   # dip_default: a core option kept in the DIPs (Bomb Jack *Flip fix); rbf: a test core that can turn it (Exerion CCW)
            if new is None: other_link(e, menu, other, "nofix", src, base_name); cnt["nofix"] += 1; continue
            bits = g["osd_bits"] if fix == "osd" else g["scaler_bits"]
        if fix in ("nvram", "dip") and not bits:     # the official setname: saved core settings or an ini section of the
            why = own_choice(m, menu, g, "; ".join(w for w in saved_setting(g, new, base_name).split("; ") if w.startswith("cfg:")), link=False)   # original reach it too
            if why:
                own = edited(setname=kept_setname(g, new.tag("setname") or g["setname"], menu))
                if own is not None:
                    new = own; drop_cfg(m, new.tag("setname"))
                    cnt["isolated"] = cnt.get("isolated", 0) + 1; isolated.append(f"{g['mra']}: {why}")
        if bits:
            cfgp = os.path.join(CFG, ns + g["cfg_suffix"] + ".CFG"); SAVES_USED.add(cfgp)
            want = cfg_bytes(bits, g.get("rbf") or g["core"]); wrote = m.setdefault("cfgdata", {})
            exists = os.path.lexists(cfgp)
            if listed and (cfgp in m["cfgs"] or not exists): later[cfgp] = [menu, cfg_bytes(screen, g["core"]).hex(), "start"] if screen else [menu, want.hex()]       # MiSTer_kiosk sets the bits: a file comes when the player saves options
            if listed and flip_word([screen])[1]: options = [os.path.basename(cfgp), cfg_bytes(screen, g["core"]).hex()]
            try: cur = open(cfgp, "rb").read()
            except OSError: cur = None
            mine = cfgp in m["cfgs"] and (exists or cfgp not in m["cfguser"])      # not ours while a Remove's question is open: Put back or Fresh decides
            if listed and not cur and (mine or nv_saved(cfgp) is None or not (CFG_BACK and cfgp in m["cfguser"] or (m.get("cfgauto") or {}).get(cfgp) == menu)): pass
            elif listed and mine and cur.hex() == wrote.get(cfgp): pass
            elif mine and not cur:      # deleted since (0 bytes: a full card cut it): put back
                os.makedirs(CFG, exist_ok=True); journal("cfg", cfgp, want.hex()); put_atomic(cfgp, want)
                wrote[cfgp] = want.hex(); restored.append(cfgp)
            elif mine and cur.hex() == wrote.get(cfgp):      # still what we wrote: today's settings
                if cur != want: journal("cfg", cfgp, want.hex()); put_atomic(cfgp, want); wrote[cfgp] = want.hex()
            elif cur and (not mine or wrote.get(cfgp, want.hex()) != want.hex()):
                # saved by the user, or left by an install whose record is gone: the game's flip bits become today's (the ones of a
                # core it no longer runs on cleared), every other option stays; our own file with unchanged flip bits is left as the user saved it
                was = int.from_bytes(bytes.fromhex(wrote[cfgp]), "little") & ~1 if mine else 0
                mask = flip_word(flip_specs(g) | set(bits.split("+")))[0]
                n = (int.from_bytes(cur, "little") & ~(mask | was)) | flip_word(bits.split("+"))[1]
                new_b = n.to_bytes(max(len(cur), (n.bit_length() + 7) // 8), "little")      # its length kept when the bits fit
                if new_b != cur:
                    if mine: journal("cfg", cfgp, want.hex())
                    else: flipset.append(f"{cfgp}: {cur.hex()} -> {new_b.hex()}")
                    put_atomic(cfgp, new_b)
                if mine: wrote[cfgp] = want.hex()
            elif not exists:
                auto = (m.get("cfgauto") or {}).get(cfgp) == menu      # Put back chosen at an earlier Install, its game not listed then
                back = nv_saved(cfgp) if (CFG_BACK and cfgp in m["cfguser"]) or auto else None     # changed by the user, deleted with the menu
                if auto: del m["cfgauto"][cfgp]; m.get("cfgwas", {}).pop(cfgp, None) if back is None else None
                was = (m.get("cfgwas") or {}).get(cfgp)
                if back is not None and was is not None and was != want.hex():     # our bits then differ from today's (Modified core files
                    n = (int.from_bytes(back, "little") & ~(int.from_bytes(bytes.fromhex(was), "little") & ~1)) | int.from_bytes(want, "little")   # switched): replaced, the user's options kept
                    back = n.to_bytes(max(len(back), (n.bit_length() + 7) // 8), "little")
                if back is not None: cfgback.append(cfgp)
                os.makedirs(CFG, exist_ok=True); journal("cfg", cfgp, want.hex()); put_atomic(cfgp, want if back is None else back)
                m["cfgs"][cfgp] = menu; wrote[cfgp] = want.hex()
            if fix == "scaler": ini_add.append(ns)
        file_entry(dst, new, "link" if g.get("posonly") else fix,
                   "as-is" if g.get("posonly") else {"dip": "DIP switch", "osd": "core flip", "nvram": "test menu flip", "scaler": "scaler ini"}[fix])
    PROG.total += len(todo) * PROG.GAME + len(entries) * ng - est            # the Organized links: one per game the menu got, in each group
    PROG.step(f"{M}: placing alternate versions"); entries, hid, fall = keep_fallbacks(e, d, astore, entries)     # games with no main version: one copy in the list
    if noalt: cnt["althid"], cnt["altfall"] = hid, fall
    def own(g): return bool((g.get("rbf") and not author_root(g["mra"])) or g.get("modcore") or g.get("gfixed") or g["mra"].startswith("@own/"))     # needs a modified core or one of our MRAs
    vis = [(g, how) for dst, g, how in entries if not ((noalt or listed and not show_alts) and dst.startswith(astore + os.sep))]      # alternates that aren't shown don't count
    cnt["upright"] = sum(1 for g, how in vis if how == "as-is" and not own(g)); cnt["custom"] = sum(1 for g, _ in vis if own(g))
    cnt["bysettings"] = len(vis) - cnt["upright"] - cnt["custom"]       # the Done window shows these three
    m.setdefault("mapsets", {})[menu] = sorted({(x["copy"].get("setname") or mraknown.Text(KNOWN, x["src"]).tag("setname") or "").lower() for (dst, _, _), x in zip(entries, made)
                                                if not (listed and not show_alts and dst.startswith(astore + os.sep))} - {""})
    PROG.item(f"cfg:{menu}")
    if listed: _defer.clear(); _defer_root[0] = None
    else: flush_deferred()
    PROG.step(f"{M}: writing flip settings")
    shared = set()
    for (dst, g, _), x in zip(entries, made):
        tmpl = nvstart.get(g["mra"])
        if not tmpl: continue
        x["save"] = tmpl
        if os.path.basename(dst) != os.path.basename(g["mra"]): put_save(g, dst, tmpl); continue     # our copy: its own save name
        nvp = os.path.join(NVR, os.path.basename(dst)[:-4] + ".nvm"); shared.add(nvp)                # the official entry's save name
        if listed and (nvp in m["nvshared"] or not os.path.lexists(nvp)): later[nvp] = [menu, md5(tmpl), "shared"]
        if listed or os.path.lexists(nvp): continue                  # the player's save, or ours from before: never touched
        if not os.path.isdir(NVR): m["made_nvr"] = True
        os.makedirs(NVR, exist_ok=True); journal("nvshared", nvp, md5(tmpl)); put_atomic(nvp, open(tmpl, "rb").read())
        m["nvshared"][nvp] = [menu, md5(tmpl)]
        ulog(f"{menu}: start-up save put in (there was none): {nvp}")
    nvshared_drop(m, menu, keep=shared)
    if flipset: say(f"  {len(flipset)} settings files from before: flip bits set"); ulog(f"{menu}: flip bits set in settings files that were there before", *[f"  {x}" for x in flipset])
    if cfgback: say(f"  changed settings put back: {len(cfgback)}"); ulog(f"{menu}: changed settings put back: {len(cfgback)}", *[f"  {p}" for p in cfgback])
    asked = [p for p, mm in m["cfguser"].items() if mm == menu]
    if asked and not CFG_BACK:      # Fresh: also for the files still waiting
        for p in [p for p, mm in m.get("cfgauto", {}).items() if mm == menu]: del m["cfgauto"][p]; m.get("cfgwas", {}).pop(p, None)
    for p in asked:      # asked once, at the first Install after
        del m["cfguser"][p]
        if CFG_BACK and p not in cfgback and not os.path.lexists(p) and nv_saved(p) is not None: m.setdefault("cfgauto", {})[p] = menu    # Put back, but its game isn't in the menu now: put back when it returns
        else: m.get("cfgwas", {}).pop(p, None)
    for p in cfgback: m.get("cfgwas", {}).pop(p, None)
    wait = [p for p in asked if m.get("cfgauto", {}).get(p) == menu]
    if wait: say(f"  changed settings kept until their games return: {len(wait)}"); ulog(f"{menu}: changed settings kept until their games return: {len(wait)}", *[f"  {p}" for p in wait])
    m["missing"][menu] = missing
    was = {x[0]: x[1] for x in m["nocore"].get(menu, [])}; now_ = dict(nocore)
    m["nocore"][menu] = nocore; m["corewant"][menu] = sorted(corewant)
    ulog(*[f"{menu}: no {now_[x]} core in _Arcade/cores, moved to Other / Doesn't start: {x}" for x in sorted(set(now_) - set(was))],
         *[f"{menu}: {was[x]} core found, back in the list: {x}" for x in sorted(set(was) - set(now_)) if have_core(was[x], corefs)])
    nlst = os.path.join(HERE, f"missing_cores_{menu}.txt")    # the games whose core isn't on this MiSTer (core, MRA)
    if nocore: put(nlst, "\n".join(f"{r}\t{x}" for x, r in nocore) + "\n")
    elif os.path.exists(nlst): os.remove(nlst)
    save_romcache()
    lst = os.path.join(HERE, f"missing_roms_{menu}.txt")      # the files each Missing ROMs game needs
    if noroms: put(lst, rom_list_text(noroms))
    elif os.path.exists(lst): os.remove(lst)
    if not listed: m["modused"][menu] = sorted(used)
    if restored: say(f"  restored {len(restored)} deleted flip settings/save files"); ulog(*[f"restored {p}" for p in restored])
    if nvback: say(f"  {len(nvback)} save files put back from the backup taken at Remove"); ulog(*[f"save put back from backup: {p}" for p in nvback])
    if nvkept: ulog(*[f"save file already there, not made by Install, left as it is: {p}" for p in nvkept])
    if glog: ulog(*[f"{menu}: {x}" for x in glog])
    if isolated:
        ulog(*[f"{menu}: own setname, the original's saved settings or ini section would change it: {x}" for x in isolated])
        put(os.path.join(HERE, f"own_copies_{menu}.txt"), "\n".join(isolated) + "\n")
    elif os.path.exists(os.path.join(HERE, f"own_copies_{menu}.txt")): os.remove(os.path.join(HERE, f"own_copies_{menu}.txt"))
    unk = [k for k, v in gstate.items() if v == "unknown"]
    if unk: say(f"  {len(unk)} game fixes: official file changed, not known to be fixed: the fixed copy kept (see update.log)")
    unv = [g["mra"] for g in rows(mod, mras=mras) if g["fix"] == "nvram" and os.path.isfile(nv_src(g)) and not nv_verified(g)]
    if unv: ulog(*[f"{menu}: save not verified on a CRT, game left in Other: {x}" for x in unv])
    PROG.item(f"cores:{menu}")
    if used and not listed: PROG.step(f"{M}: copying modified cores"); copy_cores(m, used)
    lost = [] if listed else sorted(f for f in used if not os.path.isfile(os.path.join(ARC, "cores", f)))      # an entry must not name a core that isn't there
    if lost: say(f"  WARNING: {len(lost)} modified cores are not in _Arcade/cores, their games won't start: {', '.join(lost)}. Run Install again."); ulog(f"{menu}: cores missing after Install: {', '.join(lost)}")
    remove_cores(m, keep={f for v in m["modused"].values() for f in v})
    PROG.item(f"ini:{menu}"); PROG.step(f"{M}: writing MiSTer.ini")
    if ini_add: ini_sections(m, menu, ini_add)
    elif m["ini"].get(menu): del m["ini"][menu]; ini_update(m)      # none needed any more: our sections for this menu go
    dropped = sorted(set(old_ini) - set(ini_add))       # games that no longer need the scaler: only their sections go
    if dropped and old_ini and scaler:
        say(f"  MiSTer.ini: {len(dropped)} scaler sections no longer needed taken out ({', '.join(dropped[:6])}{', ...' if len(dropped) > 6 else ''})")
        ulog(*[f"MiSTer.ini: [{x}] no longer needs the scaler, its section taken out" for x in dropped])
    if listed:
        org = {}; new = new_folder(m, menu, d, store, entries, seen_now, newdir, links=False); PROG.tick(PROG.clean.pop(menu, 0))
        _pending.clear(); _names.clear()
        _list[0] = list_made(m, e, menu, d, entries, made, sorted(used), later)
    else:
        PROG.item(f"org:{menu}"); org = organize(m, menu, d, entries)
        PROG.step(f"{M}: New games folder")
        new = new_folder(m, menu, d, store, entries, seen_now, newdir)
        olds = [x for x in dict.fromkeys(([old] if old else []) + top_dirs(_pending)) if x != name]
        for x in olds: arcade_follow(os.path.join(ROOT, x), d)
        finish_pending(m, menu)
        for x in [name] + olds: prune_dirs(os.path.join(ROOT, x))
    PROG.step(f"{M}: saving the list of what Install made")
    m.get("ownsn_off", {}).pop(menu, None)      # the menu is there again: the record counts as it is
    save_manifest(m)
    main = cnt["link"] + cnt["dip"] + cnt["osd"] + cnt["nvram"] + cnt["scaler"] - cnt.get("althid", 0)     # the hidden alternates aren't in the list
    told = "TATE Arcade's list" if listed else name
    say(f"{told}: {main} games ({cnt['dip']} DIP flip, {cnt['osd']} core flip"
        + (f", {cnt['nvram']} test menu flip" if cnt["nvram"] else "")
        + (f", {cnt['scaler']} scaler" if cnt["scaler"] else "") + ")")
    if listed and not show_alts and main > len(vis): say(f"  {main - len(vis)} of them are alternate versions, not shown (Games to show: main)")
    say(f"{told}: {cnt['upright']} already {M}, {cnt['bysettings']} by settings, {cnt['custom']} via modified cores")
    say(f"  {'Not in the list' if listed else 'Other folder'}: {cnt['nofix'] + cnt['scaler-off'] + cnt['untested'] + cnt['hangs'] + cnt.get('broken', 0) + cnt.get('not15', 0) + cnt['noroms'] + cnt['norom_other'] + cnt['nocore']} games"
        + (f" ({cnt['noroms']} with missing ROMs, see Scripts/vertical_menus/missing_roms_{menu}.txt)" if cnt["noroms"] else ""))
    if away: say(f"  {away} games kept: their ROMs are on a drive that isn't there now")
    if needzip: say(f"  ROM zip not on this MiSTer: {', '.join(needzip)} (back in the list when Install finds it)")
    if nocore: say(f"  {len(nocore)} games with no core on this MiSTer ({', '.join(sorted({x[1] for x in nocore}))}; they come back when Install finds one)")
    if org: say(f"  Organized folders: {len(org)} groups")
    if cnt.get("althid"): say(f"  {cnt['althid']} alternate versions {'left out' if listed else 'only in the Organized folders'} (Hide alternate versions)"
                              + (f"; {cnt['altfall']} games keep one, having no main version here" if cnt.get("altfall") else ""))
    if cnt.get("hz50"): say(f"  {cnt['hz50']} 50 Hz games left out (Hide 50 Hz games)")
    if new: say(f"  {'New since last Install' if listed else NEW_DIR}: {len(new)} games")
    if cnt["missing"]: say(f"  not on this MiSTer: {cnt['missing']}")
    if unread:
        say(f"  WARNING: {len(unread)} MRA file{'s' * (len(unread) > 1)} can't be read, left out: {', '.join(unread[:5])}{', ...' if len(unread) > 5 else ''}")
        ulog(*[f"{menu}: MRA can't be read, left out: {x}" for x in unread])
    if cnt.get("nvfix"): say(f"  corrected test-menu saves: {cnt['nvfix']} (the earlier copy was the wrong region)")
    if cnt.get("nvnew"): say(f"  {cnt['nvnew']} test-menu saves updated to the newer game data (never played)")
    if cnt.get("isolated"): say(f"  {cnt['isolated']} games start from the defaults: the original's saved settings or ini section would change them"
                                f" (list: Scripts/vertical_menus/own_copies_{menu}.txt)")
    if cnt.get("coinstart"): say(f"  {cnt['coinstart']} games have their buttons put right (Fix game buttons)")
    if cnt.get("startsave"): say(f"  {cnt['startsave']} games get a start-up save, so they don't wait for P1 Start")
    if cnt.get("not15"): say(f"  {cnt['not15']} games in Other / {CAT['not15'][1:]}: their core doesn't send a 15 kHz picture, don't load them on a 15 kHz CRT")
    risk_warn(menu)
    if cnt.get("parked"): say(f"  {cnt['parked']} left out (no steady picture on a 15 kHz CRT, or not a game)")
    if cnt.get("horizontal"): say(f"  {cnt['horizontal']} game{'s' if cnt['horizontal'] > 1 else ''} left out (the core shows it in landscape)")
    if cnt.get("adult"): say(f"  {cnt['adult']} adult games left out (Hide adult games)")
    if mod == "nofb":
        nfb = sum(1 for g in games() if is_fb(g) and g.get("modcore") and needs_flip(g, menu))
        if nfb: say(f"  {nfb} frame-buffer flip games on their stock core (Frame-buffer flip cores off)")
    if cnt.get("dropped"): say(f"  {cnt['dropped']} games left out (game fixes: a duplicate or withdrawn MRA)")

GROUPS = {   # folder name -> how to file a game (list of sub-folder names)
    "A-Z": lambda g, fix: [az(g["name"])],
    "Year": lambda g, fix: [g["year"][:4]] if g["year"][:4].isdigit() else ["Unknown"],
    "Decade": lambda g, fix: [g["year"][:3] + "0s"] if g["year"][:4].isdigit() else ["Unknown"],
    "Manufacturer": lambda g, fix: [x.strip() for x in g["manufacturer"].split("|") if x.strip()] or ["Unknown"],
    "System": lambda g, fix: [SYSTEM.get(g["setname"]) or "Other boards"],     # the board (CPS1, PGM, Sega System 16...): groups.json
    "Genre": lambda g, fix: [x.split(" - ")[0].strip() for x in g["category"].split("|") if x.strip()] or ["Unknown"],
    "Core": lambda g, fix: [g["core"]],
    "Players": lambda g, fix: [g["players"].split(" ")[0] + " player" + ("s" if g["players"][:1] not in ("1", "") else "")] if g["players"] else ["Unknown"],
    "Fix": lambda g, fix: [fix],
}
ORDER = list(GROUPS)

def az(name):
    c = (name or "?")[0].upper()
    return c if c.isalpha() else "0-9"

def clean(name):
    name = re.sub(r'[\\/:*?"<>|]', "-", name).strip(" .")
    return name[:60] or "Unknown"

# m["src"] keeps the official MRA's size/time (not a game fix's copy, which Install writes again each time), so check() sees only
# what update_all changed
def move_entry(m, src, dst):
    """move one of our menu entries (a copy, or a link: made again relative to its new folder); the new path"""
    dst = uniq(m, dst)
    for key in ("links", "files"):
        if src not in m[key]: continue
        if src in _defer:           # not written yet: straight to its new place
            kind, v = _defer.pop(src)
            if kind == "files": write_copy(dst, v)
            else: make_link(os.path.relpath(os.path.normpath(os.path.join(os.path.dirname(src), v)), os.path.dirname(dst)), dst)
        else:
            if key == "links":
                to = os.path.normpath(os.path.join(os.path.dirname(src), os.readlink(src)))
                make_link(os.path.relpath(to, os.path.dirname(dst)), dst); os.remove(src); _gone(src)
            else:
                if dst in _pending: _drop(dst)
                mkdirs(os.path.dirname(dst)); os.replace(src, dst); _gone(src); _added(dst)
        m[key][dst] = m[key].pop(src)
        if src in m["src"]: m["src"][dst] = m["src"].pop(src)
    return dst

def keep_fallbacks(m, d, store, entries):
    """Hide alternate versions, after the menu is built: a game with no main version here keeps one alternative in the menu (alt_keep).
    Returns the entries (moved ones with their new path), how many alternatives stay hidden, how many games kept one"""
    rows_ = [(g["setname"], g["mra"], "alternative" if dst.startswith(store + os.sep) else "main") for dst, g, _ in entries]
    keep, fallback = alt_keep(rows_); out = []; hid = 0     # the same names as ui.tally gives it, so both pick the same one
    for dst, g, how in entries:
        if dst.startswith(store + os.sep):
            if g["mra"] in keep: dst = move_entry(m, dst, os.path.join(d, os.path.basename(dst)))
            else: hid += 1
        out.append((dst, g, how))
    prune_dirs(store)
    return out, hid, fallback

def new_folder(m, menu, d, store, entries, seen_now, on, links=True):
    """the New games folder: links to the menu's games whose official MRA no Install before found on this MiSTer (update_all brought
    it), refilled at each Install; nothing on the first Install. Tick changes add nothing: the record only grows. links: False without
    a menu folder, where the new games are only named"""
    prev = m.setdefault("seen_mras", {}).get(menu)
    old = set(prev or ()); m["seen_mras"][menu] = sorted(old | seen_now)
    new = [] if prev is None else [(dst, g) for dst, g, _ in entries if not dst.startswith(store + os.sep)
                                   and g["mra"] in seen_now and g["mra"] not in old]
    if not on: new = []
    for dst, g in new if links else (): link(m, menu, dst, os.path.join(d, NEW_DIR, os.path.basename(dst)))
    m.setdefault("newgames", {})[menu] = sorted(os.path.basename(x)[:-4] for x, _ in new)
    return new

def org_groups():
    return [k for k in settings().get("organize", []) if k in GROUPS]

def new_since_install():
    """{menu: [names]} in the New games folders the last Install filled"""
    return {k: v for k, v in record("newgames").items() if v}

def organize(m, menu, d, entries):
    """sub-folders by year, maker, ... that link to the menu's own entries (no extra MRA copies)"""
    want = org_groups(); out = {}
    for k in want:
        top = os.path.join(d, ORG_DIR, f"_{ORDER.index(k)} By {k}"); seen = set()     # _Organized/_0 .. _8, like _Alternatives
        PROG.step(f"{menu.upper()}: linking files, By {k}")
        for dst, g, fix in entries:
            PROG.tick()
            for sub in dict.fromkeys(GROUPS[k](g, fix)):
                f = os.path.join(top, "_" + clean(sub)); seen.add(f); p = os.path.join(f, os.path.basename(dst))
                PROG.log("same" if p in _pending else "org", clean(sub) + "/" + os.path.basename(dst)[:-4]); link(m, menu, dst, p)
        out["By " + k] = len(seen)
    return out

def top_dirs(paths):
    """the menu folders that these entries are in: the name a menu had, also when Install stopped on its way to a new one"""
    return sorted({os.path.relpath(p, ROOT).split(os.sep)[0] for p in paths if p.startswith(ROOT + os.sep)} - {os.path.basename(ARC)})

def prune_dirs(d):
    """remove empty folders under (and including) d, deepest first; leaves anything the user added"""
    if not os.path.isdir(d): return
    for root, dirs, files in os.walk(d, topdown=False):
        try:
            if not os.listdir(root): os.rmdir(root); _made.discard(root); _names.pop(root, None); _gone(root)
        except OSError: pass

# ---------------------------------------------------------------- hiding the rest of _Arcade
def arcade_units(m=None):
    """what _Arcade shows besides our menus: its .mra/.mgl files and its _folders"""
    out = set()
    if not os.path.isdir(ARC): return out
    for e in os.scandir(ARC):
        if e.name.startswith("."): continue
        if e.is_dir(follow_symlinks=False):
            if e.name.startswith("_"): out.add(e.name)
        elif e.name.lower().endswith((".mra", ".mgl")): out.add(e.name)
    return out

def rm(p):
    if os.path.isdir(p) and not os.path.islink(p): shutil.rmtree(p)
    else: os.remove(p)

def merge(src, dst, src_wins):
    """move src to dst; where both have the same file, keep src's (src_wins) or dst's. Returns files moved."""
    if os.path.isdir(src) and not os.path.islink(src):
        if os.path.lexists(dst) and not (os.path.isdir(dst) and not os.path.islink(dst)):
            if src_wins: os.remove(dst)
            else: shutil.rmtree(src); return 0
        if not os.path.lexists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True); os.rename(src, dst); return 1
        n = sum(merge(os.path.join(src, e), os.path.join(dst, e), src_wins) for e in os.listdir(src))
        os.rmdir(src); return n
    if os.path.lexists(dst):
        if not src_wins: os.remove(src); return 0
        rm(dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True); os.rename(src, dst); return 1

def apply_hidden(m, hide):
    """hide (or show again) everything in arcade_units(); returns (moved now, came back from update_all, shown again)"""
    hid = m["hidden"]; moved = renewed = back = 0
    try: inhid = set(os.listdir(HID))       # our own folder: what a stopped Install moved before its record was saved
    except OSError: inhid = set()
    for u in sorted(arcade_units(m) | set(hid) | inhid):
        vis, hp = os.path.join(ARC, u), os.path.join(HID, u)
        if hide:
            if os.path.lexists(vis):
                if u in hid and os.path.lexists(hp): renewed += 1
                if u == "_Organized" and os.path.lexists(hp): rm(hp)   # Arcade Organizer rebuilt it: take the new one
                merge(vis, hp, src_wins=True)
                moved += 1
            if os.path.lexists(hp) or os.path.lexists(vis): hid[u] = 1
            else: hid.pop(u, None)                            # update_all removed it
        else:
            if os.path.lexists(hp):
                merge(hp, vis, src_wins=False)    # a copy update_all put back is newer: keep it
                back += 1
            hid.pop(u, None)
    if os.path.isdir(HID) and not hide: prune_dirs(HID)
    return moved, renewed, back

# ---------------------------------------------------------------- MiSTer.ini scaler sections
CR, LF = chr(13), chr(10); CRLF = CR + LF

def ini_read():
    """byte-exact round trip, any line endings. Without the lines that are laid over it while TATE Arcade was opened from Scripts"""
    return arcade.ini_own()

def ini_write(text):
    if arcade.ini_laid(): arcade.ini_lift(); open(arcade.UNLOCK, "w").close()      # over SSH while the list is open from Scripts: it closes
    put_atomic(INI, text.encode("latin-1"))

# Main_MiSTer applies every matching section in file order, so a [setname] section keeps [MiSTer]'s video_mode unless it has
# its own. With vga_scaler=1 the VGA output carries that mode: a global HDMI mode (640x480 = 31.5 kHz, 1080p = 67 kHz) would
# go to the CRT. So each of our sections names a 15 kHz video_mode (also when the global one is 15 kHz:
# a core's own section or a * section could set another before ours).
NTSC15 = "640,30,60,70,240,4,4,14,12587"      # 15.73 kHz / 60 Hz: Main's own 15 kHz mode (video.cpp tvmodes), also the usual [Menu] one
PRESET_KHZ = (45.0, 48.4, 31.5, 31.3, 64.0, 37.9, 31.5, 37.5, 67.5, 56.3, 47.7, 36.7, 88.8, 106.6, 88.8)    # video_mode=0-14

def ini_num(s):
    """(number, rest) as MiSTer's strtoul(s, &end, 0) reads it; no number: (0, s)"""
    x = re.match(r"\s*([+-]?)(0[xX][0-9a-fA-F]+|0[0-7]*|[1-9][0-9]*)", s or "")
    if not x: return 0, s or ""
    t = x.group(2); n = int(t, 16) if t[:2].lower() == "0x" else int(t, 8) if t[0] == "0" else int(t)
    return (-n & 0xffffffff if x.group(1) == "-" else n), s[x.end():]

def ini_int(v): return ini_num(v)[0]

def mode_khz(v):
    """line rate (kHz) of a video_mode value as MiSTer reads it (video.cpp parse_custom_video_mode): preset number, w,h,Hz or a
    modeline; None = not set, or a value MiSTer rejects (it then falls back to its HDMI mode)"""
    tok = [x for x in (v or "").split(",") if x]; n = []
    for x in tok:
        k, rest = ini_num(x)
        if rest or not x.strip(): break
        n.append(k)
    c = len(n); hz = None
    if c == 2 and len(tok) > 2:
        try: hz = float(tok[2]); c = 3
        except ValueError: pass
    if any(x.lower() not in ("+vsync", "-vsync", "+hsync", "-hsync", "cvt", "cvtrb", "pr") for x in tok[c:]): return None
    if c == 1: return PRESET_KHZ[n[0]] if n[0] < len(PRESET_KHZ) else None
    if c == 3: return n[1] * (hz or n[2]) * 1.04 / 1000                      # CVT: about 4% blanking lines
    if c in (9, 11) and sum(n[:4]): return n[8] / sum(n[:4])                 # pixel clock in kHz / pixels per line
    return None

def is15(v):
    k = mode_khz(v); return k is not None and 14.5 <= k <= 16.5

PRESET_31 = {2: (720, 480), 3: (720, 576), 6: (640, 480)}       # the 31 kHz ones: width, height
def is31(v):
    """a 31 kHz mode with room for 640x480 (31.47 kHz VGA and its near relatives), without pixel repetition"""
    k = mode_khz(v)
    if k is None or not 31 <= k <= 32: return False
    tok = [x.strip().lower() for x in v.split(",") if x.strip()]; n = [ini_int(x) for x in tok]
    if "pr" in tok or len(tok) == 3: return False                # w,h,Hz: MiSTer works out the rate, so it isn't known here
    w, h = PRESET_31.get(n[0], (0, 0)) if len(tok) == 1 else (n[0], n[4])
    return w >= 640 and h >= 480

BOM = "\xef\xbb\xbf"       # how a byte order mark (Notepad's "UTF-8 with BOM") looks in the file as read here
@functools.lru_cache(maxsize=4)        # the setup asks about ten times for each page it draws, nearly always for the same text
def ini_blocks(text):
    """MiSTer.ini's sections as Main_MiSTer reads them (cfg.cpp), our own block left out: [names] in file order, each with its
    (key, value) lines. A [name] line starts one (the ] may be missing, spaces inside the brackets are kept); a "+name" line
    makes the lines after it reach that name too (MiSTer: a + header counts while no section matches); a key ends at = or
    a space; ; starts a comment. What it gives is kept for the next call: only read it"""
    out = []; cur = None
    if text.startswith(BOM): text = text[3:]          # MiSTer skips it
    for l in strip_blocks(text).splitlines():
        l = l.split(";")[0].strip()
        if not l or l.startswith("#"): continue
        if l.startswith("["):
            n = l[1:]; cur = {"names": [n[:n.index("]")] if "]" in n else n], "kv": []}; out.append(cur); continue
        if l.startswith("+"):
            cur = {"names": (cur["names"] if cur else []) + [l[1:].strip()], "kv": [], "plus": True}; out.append(cur); continue
        kv = re.match(r"([^=\s]+)\s*(?:=|\s)\s*(.*)$", l)
        if kv and cur is not None: cur["kv"].append((kv.group(1).lower(), kv.group(2).strip()))
    return out

def ini_values(text, *sections):
    """{key: value} as Main ends up with them for these sections (later lines win), our own block left out"""
    want = {x.lower() for x in sections}; out = {}
    for b in ini_blocks(text):
        if want & {n.lower() for n in b["names"]}: out.update(b["kv"])
    return out

def ini_reach(name):
    """the names a section name reaches, as MiSTer matches it: (exact name, prefix before the last * or None); None when it
    can match nothing (spaces inside the brackets, a * before the last one)"""
    if name != name.strip() or not name: return None
    if "*" not in name: return name.lower(), None
    pre = name[:name.rindex("*")]
    return None if "*" in pre else (name.lower(), pre.lower())

def scaler_mode(text):
    """(the video_mode lines our scaler sections get, the global mode's kHz or None). Always written: a
    core's own section, a +name or a * section can set another mode before ours, and ours come last in the file"""
    g = ini_values(text, *GENERAL_SECTIONS)
    k = None if ini_int(g.get("direct_video")) == 1 else mode_khz(g.get("video_mode"))     # direct video: the scaler's mode isn't used
    own = ini_values(text, "menu").get("video_mode", "")                      # the user's own 15 kHz menu mode, proven on their CRT
    mode = g["video_mode"] if is15(g.get("video_mode")) else own if is15(own) else NTSC15
    # video_mode_ntsc / _pal replace it with vsync_adjust on: named too, so no other section's can reach ours
    return [f"video_mode={mode}"] + [f"{x}={g[x] if mode == g.get('video_mode') and is15(g.get(x)) else mode}" for x in MODES_50_60], k

MODES_50_60 = ("video_mode_ntsc", "video_mode_pal")
GENERAL_SECTIONS = ("mister", "arcade", "arcade_vertical")      # MiSTer applies these to every arcade game
VIDEO_KEYS = ("vga_scaler", "video_mode", "direct_video", "vsync_adjust") + MODES_50_60
def ini_risky(v):
    """these settings (as MiSTer ends up with them) send a mode a 15 kHz CRT can't show to the VGA output"""
    return bool(ini_int(v.get("vga_scaler"))) and ini_int(v.get("direct_video")) != 1 and bool(ini_bad_modes(v))

def ini_bad_modes(v):
    """the mode lines that have to change for a 15 kHz picture: video_mode, and with vsync_adjust on the _ntsc and _pal ones that are set"""
    return [x for x in ("video_mode",) + MODES_50_60 if not is15(v.get(x)) and (x == "video_mode" or v.get(x) and ini_int(v.get("vsync_adjust")))]

def scaler_risk(text):
    """the user's own sections that end up with vga_scaler=1 and no 15 kHz video_mode, worked out on top of the general
    sections in file order as MiSTer does: the general ones that make it so (when together they are risky) and every
    other section that sets one of the video lines itself and can match a name. Our own block left out"""
    names = dict.fromkeys(n for b in ini_blocks(text) for n in b["names"])
    gen = ini_values(text, *GENERAL_SECTIONS); gen_bad = ini_risky(gen); out = []
    for s in names:
        k = s.lower(); own = ini_values(text, k)
        if not any(x in own for x in VIDEO_KEYS): continue
        if k == "menu" and arcade_picture(ini_values(text, "mister", k))[0] == "31": continue       # a menu on a 31 kHz screen; it reaches no game
        if k in GENERAL_SECTIONS:       # only the one that turns the scaler on or sets the wrong mode, not a 15 kHz [MiSTer]
            if gen_bad and (ini_int(own.get("vga_scaler")) or any(x in own and x in ini_bad_modes(gen) and not is15(own[x]) for x in ("video_mode",) + MODES_50_60)): out.append(s)
        elif ini_reach(s) and ini_risky(ini_values(text, *GENERAL_SECTIONS, k)): out.append(s)
    return out

def risk_warn(menu):
    """the user's own risky sections, each with its games by name. A section named after a game: our entries get their own
    setname (saved_setting), the official files keep it. MiSTer also matches a section to the core's own name and takes
    everything before the last * as a prefix: such sections reach the as-is entries too. The scaler
    entries name their own mode (scaler_mode). An HDMI screen shows every mode, a 31 kHz one what [MiSTer] sends"""
    if not os.path.exists(INI) or arcade_on_hdmi(load_manifest()): return
    picture = arcade_picture(arcade_setup(), arcade_hdmi())[0]
    if picture == "hdmi": return
    text = ini_read(); bad = [s for s in scaler_risk(text) if picture != "31" or s.lower() != "mister"]
    if not bad: return
    by = {}; cores = {}
    for g in games():
        n = re.sub(r" [\[(].*", "", g["name"]); by.setdefault(g["setname"].lower(), set()).add(n)
        for c in (g.get("core") or "", g.get("rbf") or ""):
            if c: cores.setdefault(c.lower(), set()).add(n)
    def names(ns): ns = sorted(n for n in ns if n); return " / ".join(ns[:4]) + (" ..." if len(ns) > 4 else "")
    count = {}
    for b in ini_blocks(text):
        n = b["names"][-1].lower(); count[n] = count.get(n, 0) + 1      # the name this line brought in ([x] or +x)
    sm = scaler_mode(text)[0]
    def fix(s):         # at the end of the section: MiSTer takes the last line of each kind
        need = ini_bad_modes(ini_values(text, *GENERAL_SECTIONS, s.lower())); ls = [l for l in sm if l.split("=")[0] in need]
        return (f"    To fix it, add {'this line' if len(ls) == 1 else 'these lines'} at the end of "
                + (f"the last [{s}] (there are {count[s.lower()]})" if count.get(s.lower(), 0) > 1 else f"[{s}]") + f": {'  and  '.join(ls)}  (other sections are left as they are)")
    gen = [s for s in bad if s.lower() in GENERAL_SECTIONS]
    if gen:
        say(f"  WARNING: MiSTer.ini's {' and '.join(f'[{s}]' for s in gen)} section{'s turn' if len(gen) > 1 else ' turns'} the scaler on with no 15 kHz mode, for every game.")
        say(f"    The entries in the list are affected too: don't load games on a 15 kHz CRT until it is changed.")
        say(fix(gen[-1]))
    other = []       # sections that reach no game of the list (a computer core's, say): named in the log, no warning
    for s in [s for s in bad if s not in gen]:
        k = s.lower(); r = ini_reach(s)
        if r and r[1] is not None:
            pre = r[1]
            hit = {n for sn, ns in by.items() if sn.startswith(pre) for n in ns} | {n for c, ns in cores.items() if c.startswith(pre) for n in ns}
            if not hit: other.append(s); continue
            say(f"  WARNING: MiSTer.ini has a [{s}] section ({names(hit)}) that turns the scaler on with no 15 kHz mode.")
            say(f"    MiSTer reads it as " + (f"every name that starts with \"{pre}\"" if pre else "every name") + ", the entries in the list too: don't load them on a 15 kHz CRT.")
        elif k.startswith("video="):
            say(f"  WARNING: MiSTer.ini has a [{s}] section that turns the scaler on with no 15 kHz mode.")
            say(f"    It reaches every game with a {s[6:]} picture, the entries in the list too: don't load them on a 15 kHz CRT.")
        elif k in cores:
            say(f"  WARNING: MiSTer.ini has a [{s}] section (the core of {names(cores[k] | by.get(k, set()))}) that turns the scaler on with no 15 kHz mode.")
            say(f"    It reaches that core's entries in the list too: don't load them on a 15 kHz CRT.")
        elif k in by:
            say(f"  WARNING: MiSTer.ini has a [{s}] section ({names(by[k])}) that turns the scaler on with no 15 kHz mode.")
            say(f"    Don't load that game on a 15 kHz CRT until it is changed, from the list or from _Arcade.")
        else: other.append(s); continue
        say(fix(s))
    if other: say(f"  MiSTer.ini sections with the scaler on and no 15 kHz mode, for no game in the list: {' '.join(f'[{s}]' for s in other)}")

# horizontal games shown upright through the scaler: 4:3 lying down across the tube. Their .CFG picks [ARC1], this is its ratio
AR_LYING = ("atetrisa", "atetrisb")
def lying_ar(mode):
    """custom_aspect_ratio_1 for such a game in a w,..,h,.. modeline: the scaler counts square pixels, the tube is 4:3 whatever the mode"""
    v = [x.strip() for x in (mode or "").split(",")]
    try: w, h = int(v[0]), int(v[4] if len(v) >= 9 else v[1])
    except (ValueError, IndexError): w, h = 640, 240
    a, b = w * 9, h * 16; x, y = a, b
    while y: x, y = y, x % y
    return f"{a // x}:{b // x}"

def direct_video(*sections):
    """direct_video as MiSTer ends up with it for these sections of MiSTer.ini"""
    return ini_int(ini_values(ini_read(), *sections).get("direct_video")) if os.path.exists(INI) else 0

def scaler_cant():
    """why the scaler can't turn a game here ("": it can). direct_video sends the picture past it"""
    if not os.path.exists(INI): return "No MiSTer.ini found"
    direct = direct_video(*GENERAL_SECTIONS)        # 2: MiSTer picks it for each game, so it may
    return f"Not with direct_video={direct}" if direct else ""

def scaler_on(t):
    """Scaler games selected and MiSTer can turn them: otherwise they would show upside down, so they go to Other as with the
    option off"""
    return bool(t.get("scaler")) and not scaler_cant()

def ini_sections(m, menu, setnames):
    if not os.path.exists(INI): say("  no MiSTer.ini found, scaler entries not added"); return
    m["ini"][menu] = setnames; ini_update(m)
    say(f"  MiSTer.ini: {len(setnames)} [setname] sections with vga_scaler=1 (between the vertical_menus markers)")
    mode, k = scaler_mode(ini_read()); t = settings()["ticks"]
    hdmi = arcade_on(t) and arcade_hdmi(t, m) and not arcade_cant(True)       # this Install turns it on after the menus
    if not hdmi and not (k and 14.5 <= k <= 16.5) and ini_int(ini_values(ini_read(), *GENERAL_SECTIONS).get("direct_video")) != 1:
        say(f"  MiSTer.ini's video_mode is {f'about {k:.0f} kHz' if k else 'not set or not 15 kHz'}: a 15 kHz CRT can't show that, so the scaler sections use {mode[0]}")

def ini_update(m):
    """the marked blocks at the end of MiSTer.ini: TATE Arcade's lines, then both menus' scaler sections; each only when needed.
    Takes out exactly what it added last time, so the file goes back byte for byte."""
    if not os.path.exists(INI): return
    text = ini_read(); ia = m.get("ini_added")
    added, tail = ia if isinstance(ia, list) else ["", ""]
    if added and added in text:
        i = text.rindex(added); rest = text[i + len(added):]
        # the file had no line end at its end (tail ""), and the user added lines after our block: keep them on lines of their own
        sep = (CRLF if CRLF in added else LF) if not tail and rest and not rest.startswith((CR, LF)) and text[:i] else ""
        text = text[:i] + tail + sep + rest
        if MARK_B in text or arcade.ini_has(text): text = strip_blocks(text)      # an older block whose start marker was deleted by hand
    else:   # edited since (or an older version's blocks): take out our marked blocks, never a section of the user's
        text = strip_blocks(text, tail if added else None)
    own = text          # the user's file without our block: what Remove gives back, so what the backup holds
    names = m["ini"].get("cw", []) + m["ini"].get("ccw", []); blocks = []
    m["ini_added"] = ["", ""]; eol = CRLF if CRLF in text else LF
    v = ini_values(text, "mister", "menu"); hdmi = arcade_on_hdmi(m)
    picture = arcade_picture(v, hdmi)[0] if m.get("arcade", {}).get("on") else ""
    auto = arcade_direct_auto()
    osd = arcade.OSD_ROTATE[m["arcade"]["menu"]] if hdmi and ini_int(v.get("osd_rotate")) not in (1, 2) else 0
    if picture and m["arcade"].get("start", True): blocks.append(arcade.ini_block(eol, picture, osd, auto))
    elif picture: put_changed(arcade.OPEN_INI, arcade.ini_block("\n", picture, osd, auto) + "\n")      # only while it is open: arcade_open.py
    if names:
        mode = "".join(eol + l for l in scaler_mode(text)[0])
        used_mode = scaler_mode(text)[0][0].split("=", 1)[1]
        lying = {new_setname(g["setname"], "cw") for g in games() if g["setname"] in AR_LYING and "+" in g["scaler_bits"]}
        ar = f"{eol}custom_aspect_ratio_1={lying_ar(used_mode)}"
        if hdmi: mode = ""; ar = f"{eol}custom_aspect_ratio_1=3:4"      # an HDMI screen keeps its own mode, and its pixels are square
        blocks.append(eol.join([MARK_A] + [f"[{s}]{eol}vga_scaler=1{mode}{ar if s in lying else ''}" for s in dict.fromkeys(names)] + [MARK_B]))
    if blocks:
        body = text.rstrip(CRLF); tail = text[len(body):]
        added = "".join(eol + eol + b for b in blocks) + (tail if tail else eol)
        text = body + added; m["ini_added"] = [added, tail]
    bks = [b for b in m.get("ini_backups", []) if os.path.exists(b)]      # one copy of the user's own file, kept up to date:
    if blocks:
        bk = bks[0] if bks else INI + ".vertical_menus." + time.strftime("%Y%m%d-%H%M%S") + ".bak"     # edited since the last Install: the edits too
        try: old = open(bk, "rb").read()
        except OSError: old = None
        new = own.encode("latin-1")
        if old is not None and old.strip() and ini_damaged(new, old):      # MiSTer.ini emptied or zero-filled (power cut, full card): the good copy stays
            ulog(f"MiSTer.ini looks damaged (empty, zero-filled or no [MiSTer] section, {len(new)} bytes): the backup kept as it was: {bk}")
        elif old != new:
            m["ini_backups"] = [bk] + [b for b in bks if b != bk]; record_first(m)     # listed before it is made
            put_atomic(bk, new)
        m["ini_backups"] = [bk] + [b for b in bks if b != bk]
    if text != ini_read():
        record_first(m)     # the record lists the block before the file has it
        ini_write(text)
    if not blocks: drop_ini_backups(m)       # no block left: the file is all the user's own, the backup is out of date from now on

def ini_damaged(cur, old):
    """MiSTer.ini (bytes) looks damaged next to its backup: empty, zero-filled, its [MiSTer] section gone, or much smaller and
    cut off mid-line (a power cut). A smaller file that still has it and ends its last line is the user's own edit (comments
    taken out), not damage"""
    has = lambda b: re.search(rb"^(?:\xef\xbb\xbf)?[ \t]*\[mister\][ \t]*(;[^\n]*)?\r?$", b, re.I | re.M) is not None     # \r: a CRLF file
    cut = len(cur) < len(old) * 3 // 4 and old.endswith(b"\n") and not cur.endswith(b"\n")
    return not cur.strip() or b"\0" in cur or (has(old) and not has(cur)) or cut

def drop_ini_backups(m):
    """delete our MiSTer.ini backups once MiSTer.ini has no block of ours, unless MiSTer.ini looks damaged (ini_damaged: then
    the backup is the user's good copy and stays). Returns the backups kept"""
    bks = [b for b in m.get("ini_backups", []) if os.path.exists(b)]
    if not bks: m["ini_backups"] = []; return []
    try: cur = ini_read() if os.path.exists(INI) else ""
    except OSError: cur = ""
    if MARK_A in cur or MARK_B in cur or arcade.ini_has(cur): return bks
    try: same = open(bks[0], "rb").read() == cur.encode("latin-1")
    except OSError: same = False
    try: old = open(bks[0], "rb").read()
    except OSError: old = b""
    if not same and ini_damaged(cur.encode("latin-1"), old):
        ulog(f"MiSTer.ini is empty, zero-filled or has no [MiSTer] section: backups kept: {', '.join(bks)}"); return bks
    for b in bks:
        try: os.remove(b)
        except OSError: pass
    m["ini_backups"] = []
    return []

# ---------------------------------------------------------------- boot refresh (user-startup.sh)
def boot_line():
    vm = os.path.join(HERE, "vm.py")
    return f'[ -e "{vm}" ] && (sleep 30; nice python3 "{vm}" refresh --if-changed) >/dev/null 2>&1 &  {BOOT_TAG}'

def boot_hook(m):
    """take out the boot line of an older version; True when there was one"""
    text = open(STARTUP, "rb").read().decode("latin-1") if os.path.exists(STARTUP) else ""
    if BOOT_TAG not in text: return False
    b = m.pop("boot", {}); add = b.get("added")
    if b.get("created") and text.strip() == ("#!/bin/sh" + LF + boot_line()).strip():
        os.remove(STARTUP)
        if b.get("mkdir") and not os.listdir(os.path.dirname(STARTUP)): os.rmdir(os.path.dirname(STARTUP))
        return True
    if add and add in text: i = text.rindex(add); new = text[:i] + text[i + len(add):]
    else: new = "".join(l for l in text.splitlines(True) if BOOT_TAG not in l)
    put(STARTUP, new.encode("latin-1"))
    return True

# ---------------------------------------------------------------- remove / revert
def nvshared_drop(m, menu, keep=()):
    """take out this menu's start-up saves that share the official entry's save name, only those nobody has played on (still
    byte for byte what we put in); any other stays and isn't ours any more"""
    for p, (mm, h) in list(m["nvshared"].items()):
        same = os.path.isfile(p) and md5(p) == h
        if mm != menu or (p in keep and same): continue
        if same and p not in keep: os.remove(p)
        elif os.path.isfile(p): ulog(f"{menu}: start-up save has been played on, left as it is: {p}")
        del m["nvshared"][p]

def remove_menu(m, menu, quiet=False, keep_cfg=False, keep_cores=False, rebuild=False, planned=False):
    """rebuild (Install): the entries leave the manifest but stay on the card as _pending, for the new build to keep or delete"""
    n = 0; mine = [(key, p) for key in ("links", "files") for p, mm in m[key].items() if mm == menu]
    if not rebuild:
        adopt_later(m); listed = m.get("listed", {}).pop(menu, None)
        if "later" in m: m["later"] = {p: x for p, x in m["later"].items() if x[0] != menu}
    if not rebuild: m.get("mapsets", {}).pop(menu, None)
    if not rebuild and (mine or listed): ownsn_off(m, menu)        # first: a Remove stopped part way has it too
    if not rebuild: PROG.item(f"rm:{menu}")
    if not rebuild and mine: PROG.step(f"Removing {DIRS_SHORT.get(menu, menu)}", None if planned else len(mine))
    for key, p in mine:
        if rebuild: _pending[p] = key; _pmenu[p] = menu
        else:
            try: os.remove(p)
            except FileNotFoundError: pass
            PROG.tick(); PROG.log("del", os.path.splitext(os.path.basename(p))[0] + "  " + menu.upper())
        del m[key][p]; m["src"].pop(p, None); n += 1
    for p, mm in list(m.get("corelinks", {}).items()):
        if mm != menu: continue
        if rebuild: _pending[p] = "corelinks"; _pmenu[p] = menu
        elif os.path.islink(p): os.remove(p)
        del m["corelinks"][p]
    changed = [] if keep_cfg else cfg_changed(m, menu); kept = [] if DEL_CFG else changed; unsure = []
    if not keep_cfg:
        unsure = [p for p, mm in m["cfgs"].items() if mm == menu and os.path.isfile(p) and not origin_known(m, p)]
        nv_backup([p for p, mm in m["cfgs"].items() if mm == menu and p not in kept and p not in unsure and not as_written(m, p)], f"Remove {menu}")     # one still as written needs no backup (it would come back as a "changed" save)
        if DEL_CFG:
            m["cfguser"].update({p: menu for p in changed if p.lower().endswith(".cfg")})
            m.setdefault("cfgwas", {}).update({p: m.get("cfgdata", {}).get(p, "") for p in changed if p.lower().endswith(".cfg")})     # our bits in it (Put back replaces them)
            for p in [p for p, mm in m.get("cfgauto", {}).items() if mm == menu]: del m["cfgauto"][p]; m["cfguser"].setdefault(p, menu)      # still waiting from a Put back: part of the next question
            if changed: save_manifest(m, sync=True)        # Put back can offer them from here on, also when this Remove is stopped
        nvshared_drop(m, menu)
    for p, mm in list(m["cfgs"].items()):
        if mm != menu or keep_cfg or p in kept: continue       # kept: still listed as ours, so a later Remove asks again
        if p in unsure: ulog(f"{menu}: left as it is, it may have been there before Install: {p}")
        elif os.path.isfile(p):
            os.remove(p)
            n += 1
        del m["cfgs"][p]; m.get("cfgdata", {}).pop(p, None); m["nvdata"].pop(p, None)
    if m.get("made_nvr") and not any(v for v in m["cfgs"] if v.startswith(NVR + os.sep)):
        try:
            os.rmdir(NVR)
            m.pop("made_nvr")
        except OSError: pass        # not empty: the core saved other games' EEPROMs there since
    if m["ini"].get(menu) and not rebuild:      # a rebuild sets its sections itself: MiSTer.ini written once, and only when it changes
        del m["ini"][menu]; ini_update(m)
    m["missing"].pop(menu, None)
    if not keep_cores:       # a rebuild (install) settles the cores after it, so they aren't deleted and copied again
        m["nocore"].pop(menu, None); m["corewant"].pop(menu, None)
        m["modused"].pop(menu, None); remove_cores(m, keep={f for v in m["modused"].values() for f in v})
        m.get("linkused", {}).pop(menu, None); author_links_settle(m)
    d_ = m.get("dirs", {}).get(menu) or DIRS[menu]       # where it was made (installs before names: the default)
    if not rebuild:
        PROG.step("Removing empty folders")
        for x in dict.fromkeys([d_, dir_name(menu)] + top_dirs(p for _, p in mine)): prune_dirs(os.path.join(ROOT, x))       # also the names an Install stopped part way came from and went to
    if not quiet and n: say(f"{d_}: removed {n} files")
    if changed: say(f"  {len(changed)} settings and save files changed since Install: " + ("kept" if kept else "deleted (with a backup)"))
    if unsure: say(f"  {len(unsure)} save files left as they are: they may have been there before Install (list: update.log)")
    if not quiet: m.get("dirs", {}).pop(menu, None)

def revert():
    m = load_manifest(); moved_menus(m)
    had = [b for b in m.get("ini_backups", []) if os.path.exists(b)]
    PROG.add(len(m["links"]) + len(m["files"]))       # both menus counted at the start: the bar doesn't jump back
    for menu in DIRS: remove_menu(m, menu, planned=True)
    button_maps(m, False); sam_off(m); arcade_remove(m); more_sync(m)
    _, _, back = apply_hidden(m, False)
    if back: say(f"_Arcade: {back} hidden games/folders shown again")
    if boot_hook(m): say("linux/user-startup.sh: the script's old boot-check line taken out")
    if os.path.exists(INI) and (MARK_A in ini_read() or MARK_B in ini_read()): ini_update(m)      # a block the record doesn't know (both records damaged)
    bks = drop_ini_backups(m)
    for p in (INI + ".tmp", SAM_LIST + ".tmp", SAM_INI + ".tmp", os.path.join(HERE, ".vm-write-test"), os.path.join(ROOT, ".vm-write-test")) + stale_tmps():     # left by a stopped Install
        if os.path.isfile(p):
            try: os.remove(p)
            except OSError: pass
    save_manifest(m)
    if had and not bks: say("MiSTer.ini: this script's lines taken out, the rest is as it was; its backup was removed")
    elif bks: say("MiSTer.ini looks damaged (empty, or its [MiSTer] section is gone): its backup is kept: " + ", ".join(bks))
    s = settings(); s["ticks"] = {}; save_settings(s)
    for f in (LEARN, SEEN):
        if os.path.exists(f): os.remove(f)
    PROG.done = PROG.total; PROG.step("Done"); say(PROG.report("Remove"))

# ---------------------------------------------------------------- Extra core authors (Options)
# Downloader (and update_all) read every *.ini in /media/fat/downloader/ and every /media/fat/downloader_*.ini as drop-in
# databases besides downloader.ini (Downloader config_reader._discover_fs_drop_in_files). Install writes one file of its own
# per selected author, downloader/rt-tate_<owner>.ini; a database already set up anywhere else (same db_id or db_url) is
# never touched and gets no file. Remove deletes only these files, and the folder only if Install made it and it is empty.
DL_DIR = os.path.join(ROOT, "downloader")
AUTH_PRE = "rt-tate_"
ISSUES = "rtype-cpu/MiSTer-RT-Cores-DB-Issues"      # the RT-Cores games with known faults: never selected by default or by All authors
AUTH_ON = ("rtype-cpu/MiSTer-RT-Cores-DB",)     # selected by default, until an Install or Remove has settled it: from then on the user's choice stands (settings.json "authors_offered"). Every other author starts off
AUTH_LIST = os.path.join(HERE, "authors.json")
Author = collections.namedtuple("Author", "db name owner cw ccw cores url untagged former ini")      # cw, ccw: the games it adds to each menu

_AUTHLIST = [None, []]
def authors():
    """authors.json (game data), the authors that can be picked: db (the name of the database), name, author, cw, ccw, cores and url; "untagged": the
    database tags no file, a filter in downloader.ini's [mister] section ("arcade-cores") would leave out every one; "former": names and addresses it
    had before, lower case: an .ini with one of them sets the author up as well; "ini": the end of our .ini's name, when not the owner of the database.
    An entry that can't be used is left out; none at all when the file is missing or damaged"""
    now = file_state(AUTH_LIST)
    if now is None or now != _AUTHLIST[0]:
        out = []
        try:
            with open(AUTH_LIST, encoding="utf-8") as f: listed = json.load(f)["authors"]
            for x in listed:
                try: a = Author(str(x["db"]), str(x["name"]), str(x["author"]), int(x["cw"]), int(x["ccw"]), int(x["cores"]), str(x["url"]), bool(x.get("untagged")), tuple(map(str, x.get("former", ()))), str(x.get("ini") or x["db"].split("/")[0].lower()))
                except (KeyError, TypeError, ValueError, AttributeError): continue
                if re.fullmatch(r"[\w./-]+", a.db) and re.fullmatch(r"https://[^\s\"']+", a.url) and re.fullmatch(r"[\w-]+", a.ini) and not any(a.db == b.db or a.ini == b.ini for b in out): out.append(a)
        except (OSError, ValueError, KeyError, TypeError): out = []
        _AUTHLIST[:] = now, out
    return _AUTHLIST[1]

def auth_text(a):
    return (f"; written by the MiSTer-TATE script (Extra core authors); Remove takes it out\n[{a.db}]\ndb_url = {a.url}\n"
            + ("filter = all\n" if a.untagged else ""))

def _dir(d):
    try: return sorted(os.listdir(d))
    except OSError: return []

def auth_file(a): return os.path.join(DL_DIR, AUTH_PRE + a.ini + ".ini")

def auth_unlisted():
    """our .ini files of authors that aren't in the list any more; none while there is no list"""
    known = {os.path.basename(auth_file(a)).lower() for a in authors()}
    return [os.path.join(DL_DIR, f) for f in _dir(DL_DIR) if f.lower().startswith(AUTH_PRE) and f.lower().endswith(".ini") and f.lower() not in known] if known else []

def dl_inis():
    """every .ini Downloader reads: downloader.ini, downloader_*.ini next to it, downloader/*.ini"""
    out = [os.path.join(ROOT, "downloader.ini")] if os.path.isfile(os.path.join(ROOT, "downloader.ini")) else []
    out += sorted(os.path.join(ROOT, f) for f in _dir(ROOT) if f.lower().startswith("downloader_") and f.lower().endswith(".ini"))
    out += sorted(os.path.join(DL_DIR, f) for f in _dir(DL_DIR) if f.lower().endswith(".ini") and not f.startswith("."))
    return [p for p in out if os.path.isfile(p)]

def authors_where():
    """{db_id: the downloader .ini (name) that sets the author up outside this script}, for those that are"""
    inis = [p for p in dl_inis() if not os.path.basename(p).lower().startswith(AUTH_PRE)]; now = [(p, file_state(p)) for p in [AUTH_LIST] + inis]
    if now != _AUTHORS[0]: _AUTHORS[:] = now, authors_in(inis)
    return dict(_AUTHORS[1])

_AUTHORS = [None, {}]       # the state of those files, and what was found in them: the setup asks on every page
def authors_in(inis):
    found = {}
    for p in inis:
        try: text = open(p, encoding="utf-8", errors="replace").read()
        except OSError: continue
        keys = {x.strip().lower() for x in re.findall(r"(?m)^\s*\[([^\]]+)\]", text)}
        keys |= {x.strip("\"' ").lower() for x in re.findall(r"(?mi)^\s*db_url\s*=\s*(\S+)", text)}
        for a in authors():
            if a.db not in found and keys & {a.db.lower(), a.url.lower(), *a.former}: found[a.db] = os.path.relpath(p, ROOT)
    return found

def authors_state():
    """{db_id: "ours" (our rt-tate_ file), "theirs" (set up in another downloader .ini, by db_id or db_url) or ""}"""
    w = authors_where()
    return {a.db: "theirs" if a.db in w else "ours" if os.path.isfile(auth_file(a)) else "" for a in authors()}

def authors_default():
    """the authors that are on by default and that no Install or Remove has settled yet; not those set up already"""
    done = settings().get("authors_offered", []); st = authors_state()
    return [k for k in AUTH_ON if k not in done and st.get(k) == ""]

def authors_apply(m, want):
    """our downloader .ini files for exactly these authors (those not set up elsewhere)"""
    st = authors_state(); want = set(want or ()); added, gone = [], []
    for a in authors():
        f = auth_file(a); mine = os.path.isfile(f)
        if a[0] in want and st[a[0]] == "":
            if not os.path.isdir(DL_DIR):
                m["dl_dir_made"] = True; record_first(m)
                os.makedirs(DL_DIR)
            put_atomic(f, auth_text(a))      # not write_text: that one records an MRA copy of a menu
            added.append(a[1])
        elif a[0] in want and st[a[0]] == "ours" and read_text(f) != auth_text(a): put_atomic(f, auth_text(a))     # written by an older script
        elif mine and (a[0] not in want or st[a[0]] == "theirs"):      # set up elsewhere since: no second copy
            auth_drop(a, st[a[0]] != "theirs")
            gone.append(a[1])
    for f in auth_unlisted(): os.remove(f); gone.append(os.path.basename(f)[len(AUTH_PRE):-4])      # an author that is gone: update_all would report an error
    if gone: say(f"downloader: removed {len(gone)} core author .ini ({', '.join(gone)})")
    if added: say(f"downloader: added {len(added)} core author .ini ({', '.join(added)}); run update_all, then Install again for their games")
    dl_dir_drop(m)

DL_ZIP = os.path.join(ROOT, "Scripts", ".config", "downloader", "downloader_latest.zip")
CORES_ASIDE = os.path.join(HERE, ".cores_aside")     # core files moved out of Downloader's reach while it takes a database out
def shared_cores():
    """the core files that a game with known faults uses and another vertical game on the card too"""
    listed = {g["mra"].rsplit("/", 1)[-1].lower() for g in games() if g.get("issues") == "list"}; theirs, others = set(), set()
    for rel, x in vertical_now(full=True).items():
        if len(x) > 4 and x[4]: (theirs if rel.rsplit("/", 1)[-1].lower() in listed else others).add(x[4].lower())
    return [f for f in _dir(os.path.join(ARC, "cores")) if f.lower().endswith(".rbf") and any(have_core(r, [f.lower()]) for r in theirs & others)]

def cores_back():
    """the cores set aside return to _Arcade/cores (also after a power cut: at the next start or Install)"""
    for f in _dir(CORES_ASIDE):
        p = os.path.join(ARC, "cores", f)
        if os.path.lexists(p): os.remove(os.path.join(CORES_ASIDE, f))
        else: os.rename(os.path.join(CORES_ASIDE, f), p)
    if os.path.isdir(CORES_ASIDE): os.rmdir(CORES_ASIDE)

def db_uninstall(db):
    """Downloader takes out what this database put on the card, offline. A file that two databases have belongs to the one it handled
    last, and goes with it: the cores other games need are set aside meanwhile. What Downloader said goes to update.log.
    False: this card's Downloader can't (an older one would start an update instead: not asked), or it failed"""
    import subprocess, zipfile
    try:
        with zipfile.ZipFile(DL_ZIP) as z:
            if "downloader/uninstall_service.py" not in z.namelist(): return False
        cores_back(); keep = shared_cores()
        try:
            if keep: os.makedirs(CORES_ASIDE)
            for f in keep: os.rename(os.path.join(ARC, "cores", f), os.path.join(CORES_ASIDE, f))
            p = subprocess.run([sys.executable, DL_ZIP, "--uninstall", db], cwd=ROOT, env=dict(os.environ, DOWNLOADER_INI_PATH=os.path.join(ROOT, "downloader.ini")),
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
        finally: cores_back()
        ulog(f"Downloader --uninstall {db}: result {p.returncode}, cores kept: {', '.join(keep) or 'none'}",
             *("  " + l for l in p.stdout.decode("utf-8", "replace").splitlines()[-60:] if l.strip()))
        return p.returncode == 0
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as e:
        ulog(f"Downloader --uninstall {db} failed: {e}")
        return False

def auth_drop(a, files=True):
    """one of our .ini files goes; with it the games with known faults that it brought (files False: another .ini has them now)"""
    if a[0] == ISSUES and files: say(f"{a[1]}: " + ("its games are off this MiSTer" if db_uninstall(a[0]) else "its files stay on this MiSTer, its games are in no list"))
    if os.path.isfile(auth_file(a)): os.remove(auth_file(a))

def dl_dir_drop(m):
    if m.get("dl_dir_made") and os.path.isdir(DL_DIR) and not _dir(DL_DIR):
        os.rmdir(DL_DIR)
        m.pop("dl_dir_made")

def authors_remove(m):
    n = 0; st = authors_state()
    for a in authors():
        if os.path.isfile(auth_file(a)):
            auth_drop(a, st[a.db] != "theirs")
            n += 1
    for f in auth_unlisted(): os.remove(f); n += 1
    had = os.path.isdir(DL_DIR); dl_dir_drop(m)
    s = settings(); s["authors"] = []; s["authors_offered"] = list(AUTH_ON); save_settings(s)      # taken out by hand: not selected again
    if n: say(f"downloader: removed {n} rt-tate_*.ini" + (" and the folder Install made" if had and not os.path.isdir(DL_DIR) else ""))

def uninstall(parts):
    """the Remove window: any of arcade, menus, authors, script (--delete-cfg: the changed settings and saves go with the menus)"""
    if "script" in parts: parts = set(parts) | {"menus", "authors"}      # no script left to remove them later
    if "menus" in parts: parts = set(parts) - {"arcade"}                 # goes with the menus: its list is theirs
    m = load_manifest()
    if "arcade" in parts and m.get("listed"): parts = (set(parts) | {"menus"}) - {"arcade"}      # its list is all there is
    if "menus" in parts: moved_menus(m)
    items = [(f"rm:{menu}", "Removing " + (m.get("dirs", {}).get(menu) or DIRS[menu]) if installed(m, menu) else f"Removing kept {menu.upper()} settings")
             for menu in DIRS if "menus" in parts and (installed(m, menu) or DEL_CFG and menu in m["cfgs"].values())]
    if "arcade" in parts: items.append(("arcade", "Removing TATE Arcade"))
    if "authors" in parts and any(v == "ours" for v in authors_state().values()): items.append(("auth", "Removing core authors"))
    if "script" in parts: items.append(("script", "Removing the script"))
    PROG.plan(items)
    if "menus" in parts: revert(); m = load_manifest()
    if "arcade" in parts:
        PROG.item("arcade"); arcade_remove(m); save_manifest(m)
        s = settings()
        if s["ticks"]: s["ticks"]["arcade"] = False; save_settings(s)
    if "authors" in parts: PROG.item("auth"); authors_remove(m); save_manifest(m)
    if "script" in parts:
        PROG.item("script")
        scripts = os.path.dirname(HERE)
        if os.path.basename(HERE) != "vertical_menus" or not os.path.isfile(os.path.join(HERE, "vm.py")): raise SystemExit("Not removing " + HERE)
        if os.path.isdir(NVBK) and _dir(NVBK):        # save backups outlive the script
            keep = NVBK_KEPT
            os.makedirs(keep, exist_ok=True)
            for f in _dir(NVBK):
                if f == "order.txt" and os.path.exists(os.path.join(keep, f)):      # a second Remove everything: one order list
                    with open(os.path.join(keep, f), "a") as o: o.write(open(os.path.join(NVBK, f)).read())
                else: shutil.move(os.path.join(NVBK, f), os.path.join(keep, f))
            say(f"Save backups kept in {os.path.relpath(keep, ROOT)}")
        for f in ("rt-tate-setup.sh", "mister-tate.sh", "vertical_menus.sh"):
            if os.path.isfile(os.path.join(scripts, f)): os.remove(os.path.join(scripts, f))
        end = time.monotonic() + 10       # the menu's background checks can still write in it: once it is gone they can't make it again (put_made)
        while os.path.isdir(HERE) and time.monotonic() < end: shutil.rmtree(HERE, ignore_errors=True)
        say("Scripts: removed rt-tate-setup.sh and Scripts/vertical_menus")

def remove(menu):
    m = load_manifest(); moved_menus(m); remove_menu(m, menu); button_maps(m, onemap_on())
    if m.get("sam", {}).get("menu") == menu: sam_off(m)
    if m.get("arcade", {}).get("menu") == menu: arcade_off(m)
    save_manifest(m)

# ---------------------------------------------------------------- Consistent controls: the saved button maps of single games
# MiSTer keeps the button map of a controller in config/inputs/input_<controller>_v4.map (older ones: _v3, or in config itself), and
# one made while a game runs in <setname>_input_<controller>_v4.map, which then counts instead for that game. With the tick, the ones
# of the games in the menus are moved into a folder that MiSTer doesn't look in, so these games go by the controller's own map. They
# are only moved, never opened. The folder is beside them, so they outlive the script, and it is the record of what is set aside.
# Maps with extra functions (advanced_input, _jk) stay.
INPUTS = os.path.join(CFG, "inputs")
ASIDE = os.path.join(INPUTS, "rt-tate_set_aside")
GAME_MAP = re.compile(r"(?P<set>.+?)(?<!_advanced)_input_(?P<pad>.+)_v\d+\.map$", re.I)
def map_files():
    """[(the map's place now, its own place, setname, controller)] of the single-game maps, first those set aside"""
    out = []
    for d, home in ((ASIDE, INPUTS), (os.path.join(ASIDE, "config"), CFG), (INPUTS, INPUTS), (CFG, CFG)):
        try: names = sorted(os.listdir(d))
        except OSError: continue
        for f in names:
            x = GAME_MAP.match(f)
            if x: out.append((os.path.join(d, f), os.path.join(home, f), x["set"].lower(), x["pad"].lower()))
    return out

def map_names(own=None):
    """the games of the menus that have a map of their own, by name. own: map_files() so far"""
    sets = {x for v in record("mapsets").values() for x in v}; titles = {}
    for g in games():
        for s in {g["setname"].lower(), *(gen_setname(g, x).lower() for x in DIRS)}: titles.setdefault(s, g["name"])
    return sorted({titles[s] for now, home, s, _ in (map_files() if own is None else own) if s in titles and (now != home or not sets or s in sets)}, key=str.lower)

def button_maps(m, on):
    """on: the maps of the menus' games are set aside; all others that were come back. A map made since at the same place is the newer
    one and counts; the older goes to "older" and is never deleted"""
    want = {x for v in m.get("mapsets", {}).values() for x in v} if on else set(); own = map_files(); back = []; aside = []
    def move(src, dst):
        if os.path.lexists(dst):
            old = os.path.join(ASIDE, "older"); os.makedirs(old, exist_ok=True); n = 1
            while os.path.lexists(os.path.join(old, f"{n}_{os.path.basename(dst)}")): n += 1
            os.rename(src if src.startswith(ASIDE + os.sep) else dst, os.path.join(old, f"{n}_{os.path.basename(dst)}"))
            if not os.path.lexists(src): return False
        os.makedirs(os.path.dirname(dst), exist_ok=True); os.rename(src, dst); return True
    mains = {x["pad"].lower() for d in (INPUTS, CFG) if os.path.isdir(d) for x in (re.match(r"input_(?P<pad>.+)_v\d+\.map$", f, re.I) for f in os.listdir(d)) if x}
    left = 0
    for now, home, s, pad in own:
        if now != home and s not in want:
            if move(now, home): back.append((now, home, s, pad))
        elif now == home and s in want:
            if pad not in mains: left += 1; continue          # no map of the controller to go by: its buttons would do nothing
            if move(now, os.path.join(ASIDE, *(["config"] if os.path.dirname(home) == CFG else []), os.path.basename(home))): aside.append((now, home, s, pad))
    for d in (os.path.join(ASIDE, "config"), ASIDE):
        try: os.rmdir(d)
        except OSError: pass        # not there, or still holds some
    for what, x in (("set aside", aside), ("put back", back)):
        if x: say(f"button maps {what}: {len(x)}"); ulog(f"button maps {what}: {len(x)}", *[f"  {os.path.basename(h)}" for _, h, _, _ in x])
    if left: say(f"button maps left: {left} (their controller has no main map)")

# ---------------------------------------------------------------- Super Attract Mode: its systems and its arcade game list
# SAM (samd from 2026-12-11) plays only the games in SAM_Gamelists/arcade_gamelist_custom.txt when it has a line; a line with "/"
# is that exact path (links are followed). Install writes the Rotate menu's main list there; a list the user had is kept aside
# (.vm-backup). That list limits only SAM's arcade system, so Install also sets corelist (the systems SAM plays, in
# Scripts/MiSTer_SAM.ini) to arcade alone. The user's corelist is kept in the record and in the list's second line. Both come
# back when the tick, the menu or the script goes; nothing else in MiSTer_SAM.ini is touched.
SAM_DIR = os.path.join(ROOT, "Scripts", ".MiSTer_SAM")
SAM_LIST = os.path.join(SAM_DIR, "SAM_Gamelists", "arcade_gamelist_custom.txt")
SAM_BAK = SAM_LIST + ".vm-backup"
SAM_INI = os.path.join(ROOT, "Scripts", "MiSTer_SAM.ini")
SAM_INI0 = os.path.join(SAM_DIR, "MiSTer_SAM.default.ini")        # SAM makes its ini from this at its first start
SAM_SYS = re.compile(rb'^([ \t]*corelist=)("[^"\r\n]*"|[^\s#]*)', re.M)
SAM_WAS = "# corelist before: "
SAM_HEAD = "# written by vertical_menus Install (Super Attract Mode tick); an earlier list is kept as " + os.path.basename(SAM_BAK)

def sam_ver():
    """"new" (samd reads a game list), "old" or "none" (not installed)"""
    try:
        with open(os.path.join(SAM_DIR, "samd"), "rb") as f: return "new" if b"_gamelist_custom.txt" in f.read() else "old"
    except FileNotFoundError: return "none"
    except OSError: return "old"

def main_list(m, menu):
    """full paths of a menu's main list: the games at its top level and in _Alternatives (not Other, Organized, New or hidden)"""
    return sorted(p for p, v in list(m["links"].items()) + list(m["files"].items())
                  if v == menu and not re.search(r"[\/](_\d+ (By |Other )|" + re.escape(ALT_STORE) + "|" + re.escape(NEW_DIR) + ")", p))

def sam_menu(m, t, rot=None):
    """the menu SAM plays: the one Rotate names when it is installed, else the only installed menu (None: none, or two
    and Rotate on Normal)"""
    rot = rot or settings().get("menu_rot", "cw")
    if rot in DIRS and t.get(rot) and installed(m, rot): return rot
    have = [x for x in DIRS if t.get(x) and installed(m, x)]
    return have[0] if len(have) == 1 else None

def sam_systems(new=None):
    """the systems SAM plays, as its ini names them ("arcade,nes"; None: no ini). With new: set them, and nothing else in the ini"""
    data = None
    for p in (SAM_INI, SAM_INI0):
        try: raw = open(p, "rb").read()
        except OSError: continue
        if data is None: data = raw
        hit = SAM_SYS.findall(raw)
        if hit: break
    else: return None
    if new is None: return hit[-1][1].decode("utf-8", "replace").strip('"')
    line = b'"' + new.encode("utf-8") + b'"'
    if SAM_SYS.search(data): data = SAM_SYS.sub(lambda h: h.group(1) + line, data)
    else: data = data + (b"" if data.endswith(b"\n") or not data else b"\n") + b"corelist=" + line + b"\n"
    put_atomic(SAM_INI, data)
    ulog(f"MiSTer SAM: corelist set to {new}")

def sam_list_was():
    """(True when SAM's arcade list is ours, the user's corelist its second line keeps or None)"""
    try:
        with open(SAM_LIST, encoding="utf-8", errors="replace") as f: a, b = f.readline(), f.readline()
    except OSError: return False, None
    return a.startswith(SAM_HEAD.split(" (")[0]), b[len(SAM_WAS):].strip() if b.startswith(SAM_WAS) else None

def sam_reload():
    """a running SAM goes on with the new settings (one that isn't running reads them when it starts)"""
    if not os.path.exists("/tmp/.SAM_tmp/samd.sock"): return
    import subprocess
    try: subprocess.run([os.path.join(SAM_DIR, "samd"), "reload"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError): pass

def sam_apply(m, t):
    rot = sam_menu(m, t)
    if not (sam_on(t) and rot and sam_ver() == "new"):
        if sam_on(t) and sam_ver() == "new": say("MiSTer SAM: no game list set (both folders installed and Screen on Normal: set Screen to CW or CCW)")
        return sam_off(m)
    had = m.get("sam") or {}; systems = sam_systems()
    was = had.get("corelist") if systems in (None, "arcade") else systems
    paths = main_list(m, rot); text = LF.join([SAM_HEAD] + ([SAM_WAS + was] if was else []) + paths) + LF
    try: cur = open(SAM_LIST, encoding="utf-8", errors="replace").read()
    except OSError: cur = None
    if cur == text and systems in (None, "arcade"): return
    made = not os.path.isdir(os.path.dirname(SAM_LIST)); os.makedirs(os.path.dirname(SAM_LIST), exist_ok=True)
    m["sam"] = {"menu": rot, "made_dir": made or bool(had.get("made_dir")), "corelist": was}; record_first(m)
    if cur is not None and not sam_list_was()[0]:      # the user's own list: kept aside, never written over
        if os.path.exists(SAM_BAK):     # a list kept from before: it stays too, under its date (the newer one comes back at the end)
            old = SAM_BAK + "-" + time.strftime("%Y%m%d-%H%M%S", time.localtime(os.path.getmtime(SAM_BAK)))
            os.replace(SAM_BAK, old); ulog(f"MiSTer SAM: an earlier kept list moved to {old}")
        os.replace(SAM_LIST, SAM_BAK)
    put_atomic(SAM_LIST, text)
    ulog(f"MiSTer SAM: game list written, {len(paths)} {rot.upper()} games: {SAM_LIST}")
    if systems not in (None, "arcade"): sam_systems("arcade")
    sam_reload()
    say(f"MiSTer SAM: list set to {len(paths)} {rot.upper()} games ({os.path.relpath(SAM_LIST, ROOT)})")
    say("MiSTer SAM: plays only these games, no consoles or computers" if systems is not None else
        "MiSTer SAM: MiSTer_SAM.ini not found, so SAM may play other systems too: start SAM once, then press Install again")

def sam_off(m):
    """our SAM list goes; the user's own one comes back, and so do the systems SAM played (unless they were changed since)"""
    if not m.get("sam"): return
    ours, was = sam_list_was(); was = m["sam"].get("corelist") or was
    if was and sam_systems() == "arcade":
        sam_systems(was); say("MiSTer SAM: plays the systems it played before")
    if ours:
        try: os.remove(SAM_LIST)
        except OSError: pass
    if os.path.exists(SAM_BAK) and not os.path.exists(SAM_LIST): os.replace(SAM_BAK, SAM_LIST)
    if m["sam"].get("made_dir"):
        try: os.rmdir(os.path.dirname(SAM_LIST))
        except OSError: pass
    ulog("MiSTer SAM: TATE game list removed" + ("; the earlier list is back" if os.path.exists(SAM_LIST) else ""))
    m.pop("sam"); sam_reload()
    say("MiSTer SAM: " + ("the earlier list is back" if os.path.exists(SAM_BAK) or os.path.exists(SAM_LIST) else "TATE game list removed (there was no earlier list)"))
    import glob
    for p in sorted(glob.glob(glob.escape(SAM_BAK) + "-*")):       # older kept lists (two Installs with different lists): left as they are
        say(f"MiSTer SAM: an older list is still kept as SAM_Gamelists/{os.path.basename(p)}")

# ---------------------------------------------------------------- TATE Arcade (arcade.py: its lines; tate_arcade/: the front end itself)
# A front end that starts at power-on in place of MiSTer's menu and lists the games of the menu the Screen line names. Its
# program is a release part of its own, downloaded at Install; the preview pictures come after it, in the background
# (tate_arcade/fetch_pictures.py: from public collections, never from a release). MiSTer.ini gets its lines through
# ini_update and the record keeps the rest, so Remove and a cut-off Install are handled as for everything else here.
def arcade_on(t=None):
    """"TATE Arcade" (off unless ticked: a first Install ticks it)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("arcade", False))

def arcade_only(t=None):
    """the mode "TATE Arcade only": its list in place of a menu folder. Two ticks make the three modes: arcade and arcade_only,
    arcade alone (the list and the folders), neither (the folders)"""
    t = settings()["ticks"] if t is None else t
    return arcade_on(t) and bool(t.get("arcade_only", False))

def ticked_menus(t):
    """the menus these ticks make. "TATE Arcade only" makes one, for the way the screen is turned"""
    menus = [x for x in DIRS if t.get(x)]; rot = settings().get("menu_rot", "cw")
    return [rot if rot in menus else menus[0]] if menus and arcade_only(t) else menus

def arcade_pics_on(t=None):
    t = settings()["ticks"] if t is None else t
    return bool(t.get("arcade_pics", True))

def arcade_pick(key, t=None):
    """the layout ("arcade_layout"), theme ("arcade_look") or stick repeat ("arcade_repeat") of its list"""
    t = settings()["ticks"] if t is None else t; names = list(arcade.PICKS[key])
    return t[key] if t.get(key) in names else names[0]

def arcade_setup():
    """MiSTer.ini's settings as the menu core ends up with them, TATE Arcade's own lines left out"""
    return ini_values(ini_read(), "mister", "menu") if os.path.exists(INI) else None

def arcade_hdmi_ini(kept=False):
    """MiSTer.ini is set up for an HDMI screen: it sends all outputs a mode that no CRT of 15 or 31 kHz shows, and nothing in it is
    there for a CRT. kept: so it was picked before, and a mode for the HDMI output alone is enough"""
    v = arcade_setup() or {}
    if ini_int(v.get("direct_video")) == 1: return False
    mode = v.get("video_mode")
    return bool(ini_int(v.get("vga_scaler")) or kept and mode) and not is15(mode) and not is31(mode) and not crt_named(v)

def crt_named(v):
    """these settings have one that is only there for a CRT"""
    return any(ini_int(v.get(x)) for x in ("forced_scandoubler", "vga_sog", "ypbpr", "menu_pal")) or v.get("vga_mode", "rgb").lower() not in ("", "rgb") or ini_int(v.get("fb_terminal")) == 2

def arcade_auto(t=None, m=None):
    """MiSTer.ini doesn't say which screen is used, and nobody picked one: without vga_scaler a CRT gets the core's own picture and an
    HDMI screen the scaler's. The list for a CRT shows on both, one for HDMI not on the CRT. MiSTer_kiosk tells whether an HDMI
    screen answers, and then the games stay unrotated there: a CRT never gets what the scaler turns. When it was on for a CRT before
    there was this choice, or for HDMI, only a pick of Auto by hand counts: the tick is None then"""
    t = settings()["ticks"] if t is None else t; v = arcade_setup(); was = record("arcade") if m is None else m.get("arcade") or {}
    return v is not None and t.get("arcade_hdmi") is None and ("arcade_hdmi" in t or was.get("auto", not was.get("on"))) and not (arcade_direct() or ini_int(v.get("vga_scaler")) or crt_named(v) or arcade_hdmi(t, m))

def arcade_direct():
    """MiSTer's menu goes out with direct_video=1"""
    return direct_video("mister", "menu") == 1

def arcade_direct_auto():
    """direct_video=2: MiSTer turns it on or off by the HDMI device it finds, each time it loads a core"""
    return direct_video("mister", "menu") > 1

def arcade_on_hdmi(m):
    """TATE Arcade is on and its lines are those for an HDMI screen"""
    return bool(m.get("arcade", {}).get("on") and m["arcade"].get("hdmi"))

def arcade_hdmi(t=None, m=None):
    """"Screen type": an HDMI screen turned on its side, or a CRT. As picked by hand; else as MiSTer.ini says, but one that is on for a CRT stays so,
    and Scaler games mean a CRT: for an HDMI screen their sections have no 15 kHz mode"""
    t = settings()["ticks"] if t is None else t
    if arcade_direct(): return False        # drawn as on a CRT: the picture has the same size
    if "arcade_hdmi" in t: return bool(t["arcade_hdmi"])
    a = record("arcade") if m is None else m.get("arcade") or {}
    return bool(a.get("hdmi")) and arcade_hdmi_ini(True) if a.get("on") else arcade_hdmi_ini() and not t.get("scaler")

def arcade_picture(v, hdmi=False):
    """(which picture of arcade.MENU_LINES the menu has with these settings, "") or ("", why TATE Arcade can't use it)"""
    direct = ini_int(v.get("direct_video"))
    if direct == 1: return "direct", ""
    if hdmi: return "hdmi", ""
    if not ini_int(v.get("vga_scaler")): return "core", ""
    if is15(v.get("video_mode")):       # its line forced_scandoubler=0 would leave the list at 15 kHz and the games at 31 when MiSTer picks direct video
        return ("", "Not with forced_scandoubler=1") if direct > 1 and ini_int(v.get("forced_scandoubler")) else ("15", "")
    modes = [v.get("video_mode")] + [v[x] for x in MODES_50_60 if v.get(x) and ini_int(v.get("vsync_adjust"))]
    return ("31", "") if all(map(is31, modes)) else ("", "Not 15 or 31 kHz")

def arcade_cant(hdmi=None):
    """why TATE Arcade can't show its picture on this MiSTer, in a few words ("": it can)"""
    v = arcade_setup()
    if v is None: return "No MiSTer.ini found"
    if arcade.old_menu_core(): return "Run update_all first"
    return arcade_picture(v, arcade_hdmi() if hdmi is None else hdmi)[1]

def arcade_new(hdmi=None):
    """TATE Arcade can run on this screen but few have used it there"""
    v = arcade_setup() or {}
    if ini_int(v.get("direct_video")) or (arcade_hdmi() if hdmi is None else hdmi): return True
    return arcade_picture(v)[0] == "31" or bool(ini_int(v.get("forced_scandoubler")))

def arcade_attract(key, t=None):
    """a setting of its attract mode (arcade.ATTRACT)"""
    t = settings()["ticks"] if t is None else t; default, values = arcade.ATTRACT[key]
    return t[key] if t.get(key) in values else default

def arcade_hold(t=None):
    """holding Start in its list opens MiSTer's menu"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("arcade_hold", False))

def arcade_start(t=None):
    """"Start at power-on": off, MiSTer starts as its own and the list is opened from Scripts"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("arcade_start", True))

def arcade_volume(t=None):
    """"Even game volume": games started from its list are near one loudness (on unless unticked)"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("arcade_volume", True))

def volume_table():
    """(set name, core) -> 6 dB steps, of the measured games"""
    out = {}
    try: f = open(VOLUMES, encoding="utf-8", newline="")
    except OSError: return out
    with f:
        for r in csv.DictReader(f):
            try: n = int(r["step"])
            except (KeyError, TypeError, ValueError): continue
            if -6 <= n <= 2 and r.get("setname") and r.get("core"): out[r["setname"].lower(), r["core"].lower()] = n
    return out

def arcade_coin(t=None):
    """Start puts a coin in first, in the games it starts"""
    t = settings()["ticks"] if t is None else t
    return bool(t.get("arcade_coin", False))

def arcade_menu(m, t):
    """the menu it lists: the one Screen names when it is installed, else the CW one, else the CCW one (None: neither)"""
    if _list[0]: return _list[0]["menu"]
    have = [x for x in DIRS if t.get(x) and installed(m, x)]; rot = settings().get("menu_rot", "cw")
    return rot if rot in have else have[0] if have else None

def arcade_newer(up):
    """a newer program than the one here is out"""
    part = (up or {}).get("arcade"); return bool(part) and vkey(part["version"]) > vkey(versions().get("arcade"))

def download_error(e):
    """the download tool's own words, for last_install.txt: the message on the screen says it plainly"""
    say(f"Download: {str(e)[:120] or type(e).__name__}")

FULL = "The storage is full."
def what_next(why, else_):
    """what a message about a failed download says to do"""
    return "Free some space, then Install again." if why == FULL or f"Errno {errno.ENOSPC}" in str(why) else else_

def arcade_part(up, only=False):
    """download the program when it isn't here, a newer one is out or it can't do what this mode needs. Returns "" or what went wrong;
    what is here stays in use"""
    part = (up or {}).get("arcade")
    if arcade.here() and not arcade_newer(up) and (arcade.lists() or not only) and not os.path.exists(arcade.STOPPED) and versions().get("arcade_main") in (None, arcade.main_sum()): return ""
    tmp = os.path.join(HERE, ".arcade.zip")
    if not part: return "The MiSTer may be offline." if up is None else "It isn't published yet."
    try:
        PROG.step("Downloading TATE Arcade"); download(part, tmp, "Downloading TATE Arcade", inside=True); cancellable(False)
        _MARKER.clear(); unpack(tmp, only=lambda f: f.startswith("vertical_menus/tate_arcade/"), marker=arcade.SWAP)
        os.chmod(arcade.MAIN, 0o755)
        if not arcade.whole(): raise ValueError("a file is missing")
        for p in arcade.programs():       # on the storage before the record and MiSTer.ini name them: MiSTer can't start from a damaged program
            with open(p, "rb") as o: os.fsync(o.fileno())
        os.remove(arcade.SWAP)
    except Cancelled: raise
    except (Exception, SystemExit) as e: download_error(e); return FULL if f"Errno {errno.ENOSPC}" in str(e) else "The download failed."
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    v = versions(); v["arcade"] = part["version"]; v["arcade_main"] = arcade.main_sum(); save_versions(v); ulog(f"TATE Arcade {part['version']} downloaded")
    return ""

def arcade_undo():
    """run at power-on (start.sh) when a newer TATE Arcade was only partly put in its place: the one from before is put back"""
    try:
        with open(arcade.SWAP) as f: was = json.load(f)
        put_back(was["backup"], was["added"]); os.chmod(arcade.MAIN, 0o755)
    except (OSError, ValueError, KeyError, TypeError): return
    if arcade.whole(): os.remove(arcade.SWAP); ulog("TATE Arcade: an update was cut off, the version from before is back")

def arcade_get(t):
    """what TATE Arcade needs, before Install changes anything. A failed download stops Install only when there would be no menu without it"""
    if not arcade_on(t) or arcade_cant(arcade_hdmi(t)) or not (t.get("cw") or t.get("ccw")): return
    PROG.item("arcadeget"); PROG.step("Checking TATE Arcade")
    try: up = latest(timeout=8, connect=5)
    except Exception: up = None
    why = arcade_part(up, arcade_only(t))
    if arcade_only(t) and not (arcade.here() and arcade.lists()):
        raise SystemExit(f"TATE Arcade could not be downloaded. {why or 'The version here is too old for this mode.'} Nothing was changed. "
                         + what_next(why, "Check the network, then Install again, or pick another Mode."))
    if why: say(f"WARNING: TATE Arcade could not be downloaded. {why}" + ("" if arcade.here() else " It stays off. " + what_next(why, "Try Install again")))

def arcade_listed(m, t, menu):
    """the record of the list TATE Arcade shows, None when it shows the menu folder"""
    return m.get("listed", {}).get(menu) if arcade_only(t) or not folder_there(m, menu) else None

def read_dict(p):
    """a .json file's dict, {} when it is missing or damaged"""
    try:
        with open(p, encoding="utf-8") as f: d = json.load(f)
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}

PICTURES = os.path.join(HERE, "pictures.json")      # comes with the game data: {"own": address, "pictures": {title: name}}
def arcade_pictures():
    """({title: the name of its picture}, the address of this project's own collection). TATE Arcade brings the names in libretro's
    collections (tate_arcade/pictures.json); the game data can add, change or take away any of them. Its names that start with
    "tate/" are in the own collection, which has to be an https address: without one they don't count"""
    names = read_dict(os.path.join(arcade.DIR, "pictures.json")); data = read_dict(PICTURES); own = data.get("own"); more = data.get("pictures")
    if not isinstance(own, str) or not re.fullmatch(r"https://[\w.-]+/(?:[\w.~%-]+/)*", own, re.A): own = ""
    if isinstance(more, dict): names.update((k, v) for k, v in more.items() if v is None or isinstance(v, str) and (own or not v.startswith("tate/")))
    return names, own

def arcade_details(m, t, menu):
    """(folder, {title: [year, maker, players, type, picture]}, games in the main list, {path in the folder: 6 dB steps}), the titles as the list shows them.
    types.json, which comes with the program, has the types that games.csv's category doesn't give. Only a listed game gets a
    picture: none for hidden adult games. null: the MiSTer takes one itself when the game is played (camera.py). "": it can't, the
    core's picture in memory isn't what it shows"""
    types = read_dict(os.path.join(arcade.DIR, "types.json")); pics = arcade_pictures()[0] if arcade_pics_on(t) else {}
    top = os.path.join(ROOT, m.get("dirs", {}).get(menu) or dir_name(menu)); out = {}; n = 0
    table = volume_table() if arcade_volume(t) else {}; vols = {}
    by = {name(g["mra"]).lower(): g for name in (os.path.basename, str) for g in games()}; listed = arcade_listed(m, t, menu)
    for p in sorted(listed or main_list(m, menu), key=lambda p: os.path.dirname(p) == top):      # the main list last: its game counts when an alternate has the same title
        if not p.lower().endswith(".mra"): continue
        main = os.path.dirname(p) == top; n += main
        src = listed[p][0] if listed else m["src"][p][0] if p in m["src"] else _LINKTO.get(p) or p; g = by.get(src.lower()) or by.get(os.path.basename(src).lower())
        if not g: continue
        step = table.get((g["setname"].lower(), g["core"].lower()))
        if step and (main or t.get("arcade_all")): vols[os.path.relpath(p, top).replace(os.sep, "/")] = step
        name = os.path.splitext(os.path.basename(p))[0]; title = re.sub(r"\s*\[[^\]]*\]", "", name).strip() or name; c = g["category"].lower()
        kind = types.get(title) or ("shoot" if re.search(r"shoo|shmup|run (and|&) gun", c) else "puzzle" if "puzzle" in c else "act")
        out[title] = [g["year"], g["manufacturer"].split("|")[0].strip(), (re.match(r"\d+", g["players"]) or [""])[0], kind,
                      pics.get(title, "" if "atomiswave" in g["rbf"].lower() else None) if main or t.get("arcade_all") else None]
    return top, out, n, vols

def put_changed(p, text):
    """write a file only when its content changes"""
    new = text.encode("utf-8")
    try: same = open(p, "rb").read() == new
    except OSError: same = False
    if not same: put_atomic(p, new)

def arcade_new_pictures(m, t):
    """new names in pictures.json, and nothing else new: the list gets them as Install would give them, and the pictures come in the
    background. Returns how many of its games got another picture"""
    menu = (m.get("arcade") or {}).get("menu")
    if not (m.get("arcade") or {}).get("on") or not menu or not arcade_pics_on(t): return 0
    p = os.path.join(arcade.DIR, "games.json"); ini = os.path.join(arcade.DIR, "menu.ini"); games_now = read_dict(p); det = arcade_details(m, t, menu)[1]; own = arcade_pictures()[1]
    new = [(d, det[title][4]) for title, d in games_now.items() if title in det and d[4] != det[title][4]]
    for d, name in new: d[4] = name
    with open(ini, encoding="utf-8") as f: text = re.sub(r"^tate_pictures = .*\n", "", f.read(), flags=re.M)
    arcade.pictures_stop()
    put_changed(ini, re.sub(r"^pictures = .*\n", lambda x: x[0] + (f"tate_pictures = {own}\n" if own else ""), text, flags=re.M))
    put_changed(p, json.dumps(games_now, ensure_ascii=False)); arcade.pictures_start()
    return sum(bool(name) for _, name in new)

def startup_read(): return open(STARTUP, "rb").read().decode("latin-1") if os.path.exists(STARTUP) else None

def arcade_apply(m, t):
    """TATE Arcade as ticked: True when it is on. The startup file comes first: with only its line in place MiSTer still starts as before"""
    menu = arcade_menu(m, t); hdmi = arcade_hdmi(t, m); why = arcade_cant(hdmi)
    if hdmi and not why and arcade.here() and not arcade.for_hdmi(): why = "HDMI needs a newer version of it, so Install has to be online"
    if not why and arcade_direct_auto() and arcade.here() and not arcade.follows_direct(): why = "direct_video=2 needs a newer version of it, so Install has to be online"
    if not arcade_on(t) or why or not menu or not arcade.here():
        if arcade_on(t) and why: say(f"WARNING: TATE Arcade can't show its picture on this MiSTer, so it is off: {why}")
        return arcade_off(m)
    if _list[0]: list_write(m)
    top, det, n, vols = arcade_details(m, t, menu); shows = arcade.LIST if arcade_listed(m, t, menu) else top; picks = {k: arcade_pick(k, t) for k in arcade.PICKS}
    if not n:
        say("WARNING: TATE Arcade has no game to list, so it is off. Add ROMs, then Install again."); return arcade_off(m)
    if not arcade.themed():       # an older program, kept because the newest couldn't be downloaded
        first = {k: arcade_pick(k, {}) for k in picks if k != "arcade_repeat"}
        if any(picks[k] != first[k] for k in first): say("WARNING: The picked layout and theme wait for the new TATE Arcade: Install again later")
        picks.update(first)
    if picks["arcade_repeat"] != arcade_pick("arcade_repeat", {}) and not arcade.repeats(): say("WARNING: Stick repeat waits for the new TATE Arcade: Install again later")
    yes = lambda b: "yes" if b else "no"; attract = ""; own = arcade_pictures()[1] if arcade_pics_on(t) else ""
    if arcade_attract("arcade_attract", t):
        if arcade.attracts(): attract = "".join(f"{k[7:]} = {yes(v) if isinstance(v, bool) else v}\n" for k in arcade.ATTRACT for v in [arcade_attract(k, t)])
        else: say("WARNING: Attract mode waits for the new TATE Arcade: Install again later")
    start = arcade_start(t); hold = arcade_hold(t) or not start       # opened from Scripts it always gives the way back to it
    if hold and not arcade.holds(): say("WARNING: Hold Start for MiSTer waits for the new TATE Arcade: Install again later")
    for p in (arcade.STOPPED, arcade.MAIN + ".bad"):
        if os.path.exists(p): os.remove(p)
    coin = arcade_coin(t)
    if coin and not arcade.coins(): say("WARNING: Start adds a coin waits for the new TATE Arcade: Install again later")
    coins = " ".join(f"{s}{x}:{COINS.get(s, 1)}" + (f":{STARTS[s]}" if s in STARTS else "") for s in sorted({*COINS, *STARTS}) for x in ("", "_vcw", "_vccw"))       # its copies have set names of their own
    arcade.pictures_stop(); was = m.get("arcade") or {}; auto = arcade_auto(t, m)
    put_changed(os.path.join(arcade.DIR, "games.json"), json.dumps(det, ensure_ascii=False))
    arcade_volumes(vols)
    put_changed(os.path.join(arcade.DIR, "menu.ini"), f"[menu]\ngames = {shows}\nrotate = {menu}\nlayout = {picks['arcade_layout']}\nlook = {picks['arcade_look']}\nrepeat = {picks['arcade_repeat']}\n"
                f"alternates = {yes(t.get('arcade_all'))}\npictures = {yes(arcade_pics_on(t))}\n" + (f"tate_pictures = {own}\n" if own else "") + ("screen = hdmi\n" if hdmi else "hdmi_too = yes\n" if auto else "") + ("direct_video_auto = yes\n" if arcade_direct_auto() else "") + ("hold_menu = yes\n" if hold else "") + (f"start_coin = yes\ncoins = {coins}\n" if coin else "") + attract)
    arcade.first_page()
    old = startup_read(); new = arcade.startup_with(arcade.NEW_STARTUP if old is None else old)
    m["arcade"] = {"on": True, "start": start, "menu": menu, "hdmi": hdmi, "auto": auto or was.get("auto", not was.get("on")), "made_startup": was.get("made_startup", old is None),
                   "made_dir": was.get("made_dir", not os.path.isdir(os.path.dirname(STARTUP)))}
    if start and new != old:
        record_first(m); os.makedirs(os.path.dirname(STARTUP), exist_ok=True); put_atomic(STARTUP, new.encode("latin-1")); os.chmod(STARTUP, 0o755)
    if not start and arcade.running() or not arcade.listing(): open(arcade.UNLOCK, "w").close()       # the list starts at power-on only. A game goes over to its main program before that: MiSTer's menu has to open until then
    ini_update(m)
    if not start: startup_clear(m["arcade"])      # after MiSTer.ini: its main program never starts without the list
    if start and os.path.exists(arcade.OPEN_INI): os.remove(arcade.OPEN_INI)
    if arcade_opener(): say("Scripts: TATE_Arcade opens it")
    if not was.get("on") or was.get("start", True) != start: ulog("TATE Arcade on: " + ("MiSTer.ini and linux/user-startup.sh have its lines" if start else "opened from Scripts only"))
    if arcade_pics_on(t): arcade.pictures_start()
    say(f"TATE Arcade: on, {n} {menu.upper()} games" + ("" if start else ", not at power-on"))
    return True

def arcade_opener():
    """its entry in the Scripts menu. True when it is there; a file of the user's with that name stays"""
    if arcade.opener_ok(): return True
    if os.path.exists(arcade.OPENER) and not arcade.opener_ours():
        say(f"WARNING: Scripts/{os.path.basename(arcade.OPENER)} is not this script's file, so TATE Arcade has no entry in Scripts. Rename that file, then Install again"); return False
    put_atomic(arcade.OPENER, arcade.opener_text()); os.chmod(arcade.OPENER, 0o755); return True

def startup_clear(was):
    """user-startup.sh without TATE Arcade's lines, SAM's start line back. True when something changed. was: the record"""
    old = startup_read(); new = None if old is None else arcade.startup_without(old)
    if new == old: return False
    if new == arcade.NEW_STARTUP and was.get("made_startup"):
        os.remove(STARTUP)
        if was.get("made_dir") and not os.listdir(os.path.dirname(STARTUP)): os.rmdir(os.path.dirname(STARTUP))
    else: put_atomic(STARTUP, new.encode("latin-1")); os.chmod(STARTUP, 0o755)
    return True

def arcade_volumes(vols):
    """the steps its list hands to MiSTer_kiosk when it starts a game: one file for all games, none when there is nothing to change"""
    p = os.path.join(arcade.DIR, "volumes.json")
    if vols: put_changed(p, json.dumps(vols, ensure_ascii=False))
    elif os.path.exists(p): os.remove(p)

def arcade_follow(old, new):
    """the menu folder has a new name: TATE Arcade's list starts from that one, also when Install stops before it writes the settings"""
    p = os.path.join(arcade.DIR, "menu.ini")
    try: text = open(p, encoding="utf-8").read()
    except OSError: return
    if f"\ngames = {old}\n" in text: put_atomic(p, text.replace(f"\ngames = {old}\n", f"\ngames = {new}\n").encode("utf-8"))

def arcade_off(m):
    """MiSTer.ini and user-startup.sh without TATE Arcade's lines, SAM's start line back. MiSTer.ini first, for the same reason. While
    its program runs, MiSTer's menu opens in place of the list"""
    was = m.get("arcade") or {}; arcade.pictures_stop(); arcade_volumes({})
    if was: m["arcade"] = dict(was, on=False)
    if was or os.path.exists(INI) and arcade.ini_has(ini_read()): ini_update(m)
    cleared = startup_clear(was)
    for p in [arcade.OPEN_INI] + [arcade.OPENER] * arcade.opener_ours():
        if os.path.exists(p): os.remove(p)
    m.pop("arcade", None)
    if arcade.running(): open(arcade.UNLOCK, "w").close()
    if was or cleared: ulog("TATE Arcade off: its lines are out of MiSTer.ini and linux/user-startup.sh"); say("TATE Arcade: off")

def arcade_remove(m):
    """off, and its program and pictures deleted"""
    import glob
    arcade_off(m); arcade.close_wait(); shutil.rmtree(arcade.DIR, ignore_errors=True)
    for p in glob.glob(glob.escape(os.path.join(HERE, ".arcade")) + "*"):       # an unfinished download
        try: os.remove(p)
        except OSError: pass
    v = versions()
    v.pop("arcade_main", None)
    if v.pop("arcade", None): save_versions(v)

def arcade_gone(m):
    """its lines aren't as Install wrote them any more (a reset MiSTer.ini or startup file, SAM's start line written again)"""
    if not m.get("arcade", {}).get("on"): return False
    text = startup_read() or ""
    if not m["arcade"].get("start", True): return not os.path.exists(arcade.OPEN_INI) or not arcade.opener_ours()
    return not arcade.startup_ok(text) or not os.path.exists(INI) or arcade.ini_without(ini_read()) == ini_read()

def arcade_switch(on):
    """the command line's "arcade on|off": the tick and the lines at once, for a MiSTer with no keyboard"""
    s = settings(); m = load_manifest(); t = dict(s["ticks"], arcade=on)
    if on:
        why = arcade_cant(arcade_hdmi(t, m)) or ("" if arcade_menu(m, t) else "No TATE menu is installed: run rt-tate-setup.sh and press Install")
        if why: raise SystemExit(f"TATE Arcade can't be turned on: {why}. Nothing was changed.")
        arcade_get(t)
        if not arcade.here(): raise SystemExit(1)
    if on or s["ticks"]: s["ticks"]["arcade"] = on; save_settings(s)      # no ticks: never installed, and it stays a first Install
    shows = arcade_apply(m, t); save_manifest(m); run = arcade.running()
    if shows and not arcade_start(t): say("Open it from MiSTer's menu: Scripts, " + os.path.splitext(os.path.basename(arcade.OPENER))[0]); return
    if shows:
        again = run == "yes" and arcade.listing()       # else MiSTer's menu stays open until the restart
        if again and os.path.exists(arcade.UNLOCK): os.remove(arcade.UNLOCK)
        say("It opens after a restart: reboot" if not again else "It is open again." if arcade.up_to_date() else "It is open again. The changed settings count after the next game or a restart."); return
    if on and not run: raise SystemExit(1)      # it stays off, for the reason given above
    say("MiSTer's menu is back." + (" Restart to finish: reboot" if run else ""))
    if m.get("listed"): say("It has no TATE folder. To add one, run rt-tate-setup.sh, pick another Mode and press Install.")
    if on: raise SystemExit(1)

# ---------------------------------------------------------------- apply / check / refresh
def installed(m, menu):
    """as a folder, or as TATE Arcade's list"""
    return folder_there(m, menu) or bool(m.get("listed", {}).get(menu))

def folder_there(m, menu):
    return any(v == menu for v in list(m["links"].values()) + list(m["files"].values()))

# ---------------------------------------------------------------- another TATE tool (mister-tate-tools)
# It flips the ORIGINAL games: config/dips/<launched MRA name>.dip and OSD bits in the games' .CFG files, backed up to
# config/tate-flip-backups/<time>.tgz. Our flipped copies have their own MRA names and _vcw/_vccw setnames, so they never share
# those files; our as-is entries (links to the original MRA) and DIP copies that keep the setname do. Read only: never changed.
OTHER_SCRIPTS = ("tate_flip_cw.sh", "tate_flip_ccw.sh", "tate_flip_restore.sh")
OTHER_BACKUPS = os.path.join(CFG, "tate-flip-backups")
OTHER_DIRS = ("_TATE CW", "_TATE CCW")
OTHER_WARN = "Another TATE tool (mister-tate-tools) flips the original games: some TATE games can show upside down. Run its restore script."
OTHER_LIST = os.path.join(HERE, "other_tool_games.txt")

def other_tool(t=None):
    """None, or what was found and which of our games share a .dip/.CFG file with it"""
    found = [os.path.join("Scripts", f) for f in OTHER_SCRIPTS if os.path.exists(os.path.join(ROOT, "Scripts", f))]
    if os.path.isdir(OTHER_BACKUPS): found.append(os.path.relpath(OTHER_BACKUPS, ROOT))
    rot = os.path.join(ARC, "_Organized", "_4 Video & Inputs", "_2 Rotation")
    found += [os.path.relpath(os.path.join(rot, d), ROOT) for d in OTHER_DIRS if os.path.isdir(os.path.join(rot, d))]
    if not found: return None
    touched = set()                     # the files it changed: the members of its backups
    try:
        import tarfile
        for f in sorted(os.listdir(OTHER_BACKUPS)) if os.path.isdir(OTHER_BACKUPS) else []:
            if not f.endswith((".tgz", ".tar.gz")): continue
            with tarfile.open(os.path.join(OTHER_BACKUPS, f)) as tf:
                for n in tf.getnames():
                    n = n.lstrip("./")
                    if n.startswith("media/fat/"): n = n[len("media/fat/"):]
                    touched.add(n.lower())
    except Exception: pass
    t = settings()["ticks"] if t is None else t
    mod, sc = modsel(t), scaler_on(t)
    risk = {}
    for menu in DIRS:
        if not t.get(menu): continue
        for g in rows(mod, mras=mras_on(t)):
            g = menu_row(g, menu); fix = place(g, menu, sc)
            if fix not in ("link", "dip") or g["mra"].startswith("@own/"): continue
            if fix == "link" and start_save(g, menu): continue   # own setname
            if fix == "dip" and g["osd_bits"]: continue          # own setname
            sn = g["setname"] or g["core"]; files = sorted({os.path.join("config", os.path.basename(f)) for f in [sn + ".CFG"] + cfg_files(sn)})   # also <setname>_v<N>.CFG
            if fix == "link": files.append(os.path.join("config", "dips", os.path.basename(g["mra"])[:-4] + ".dip"))
            for f in files:
                hit = f.replace(os.sep, "/").lower() in touched if touched else os.path.exists(os.path.join(ROOT, f))
                if hit: risk.setdefault(f"{os.path.basename(g['mra'])[:-4]} ({menu.upper()})", set()).add(f.replace(os.sep, "/"))
    return {"found": found, "games": sorted(risk), "files": sorted({f for v in risk.values() for f in v}), "exact": bool(touched)}

def other_list(o):
    """the names of its games in other_tool_games.txt. True once written"""
    try: put(OTHER_LIST, LF.join(["mister-tate-tools found: " + ", ".join(o["found"])] + o["games"]) + LF); return True
    except OSError: return False

def other_tool_report(t=None):
    """the warning lines for Install (and the list file + update.log)"""
    o = other_tool(t)
    if not o:
        if os.path.exists(OTHER_LIST): os.remove(OTHER_LIST)
        return
    n = len(o["games"])
    say("WARNING: " + OTHER_WARN)
    say(f"  {n} TATE games share {'its changed' if o['exact'] else 'possibly its'} settings files"
        + (f" (list: Scripts/vertical_menus/{os.path.basename(OTHER_LIST)})" if n else "") + ". Its files are not changed.")
    other_list(o)
    ulog(f"another TATE tool found ({', '.join(o['found'])}): {n} TATE menu games share its settings files",
         *[f"  shares settings with it: {g}" for g in o["games"]])

def core_clashes(t=None):
    """RT- cores in _Arcade/cores that aren't ours and clash with one the menus use, as (file, our file, loads): loads = the MiSTer picks
    it instead of ours (same name, later date), else its name only starts the same (a test copy; the MiSTer tells them apart)"""
    if not modcores_on(t): return []
    want = {g["modcore"] for g in games() if g.get("modcore")}; names = {f.lower().split("_")[0]: f for f in want}
    ours = {f.lower() for f in want} | {os.path.basename(p).lower() for p in load_manifest()["rbfs"]}; out = []
    for f in core_files(ours) or []:
        if not f.startswith(("rt-", "arcade-rt-")): continue
        hit = [n for n in names if have_core(n, [f])]
        if hit:
            if f > names[hit[0]].lower(): out.append((f, names[hit[0]], True))
            continue
        near = [n for n in names if f.startswith(n)]
        if near: out.append((f, names[max(near, key=len)], False))
    return sorted(out)

def core_clash_report(t=None):
    """warning lines for Install; nothing is deleted or renamed"""
    for f, our, loads in core_clashes(t):
        s = f"_Arcade/cores/{f}: " + (f"the MiSTer will load it instead of {our}. Remove or rename it to use {our}" if loads
                                      else f"its name starts like {our} (a test copy?). The TATE menus don't use it; nothing to do unless you want it gone")
        say(("WARNING: " if loads else "Note: ") + s)
        ulog(s)

def update_jobs():
    """run by Install: what update_all changed since the last Install; learns new games and official-core changes
    before the menus are rebuilt"""
    m = load_manifest(); relearn()
    if not (installed(m, "cw") or installed(m, "ccw")) or load_seen() is None or not learned_ok(): first_learn()
    if not (installed(m, "cw") or installed(m, "ccw")): return
    try: c = check(links=False)
    except TimeoutError:
        say(f"Update jobs: the check took over {SCAN_LIMIT} s, skipped"); ulog(f"update check gave up after {SCAN_LIMIT} s"); return
    if not c["todo"]: say("Update jobs: nothing changed by update_all"); return
    why = []
    if c["clean"]: why.append(f"{c['broken']} dead links, {c['changed']} changed MRAs, {c['added']} games back, {c['nocore']} cores gone")
    if c["new"]: why.append(f"{len(c['new'])} new vertical MRAs")
    if c["retire"]: why.append("official core flip support changed")
    if c["restore"]: why.append(f"{c['restore']} of the script's ini/settings/save files missing")
    say("Update jobs: " + "; ".join(why)); ulog("update_all changed things: " + "; ".join(why))
    for r in learn(c["new"]):
        ulog(f"new game {r['mra']}: " + (f"cw {r['cw']}, fix {r['fix']} ({r['cw_source']})" if r["cw"] != "unknown" else "not tested yet (Other folder)"))
    ia = m.get("ini_added") or ["", ""]
    if c["restore"] and ia[0] and os.path.exists(INI) and ia[0] not in ini_read(): ulog("the script's MiSTer.ini scaler block was changed or removed: putting it back")

def listed_there():
    """({(set name, core)} of the listed games whose MRA is on this MiSTer, {file names} of the originals the script replaces with its own version)"""
    have = set(); own = set()
    for g in games()[:_games_base[0]]:
        if g["mra"].startswith("@own/"): own.add(os.path.basename(g["mra"]).lower())
        elif g["setname"] and src_path(g["mra"]): have |= game_keys(g)
    return have, own

def known_copies():
    """a test for vertical MRAs: True for a second copy of a game of the list that is on this MiSTer (same set name and
    core), and for an original the script replaces with its own version; those aren't new games"""
    have, own = listed_there()
    def copy_of_known(rel):
        if os.path.basename(rel).lower() in own: return True
        p = src_path(rel)
        try: text = read_text(p) if p else ""
        except OSError: return False
        return ((mra_tag(text, "setname") or "").lower(), (mra_tag(text, "rbf") or "").lower()) in have
    return copy_of_known

def first_learn():
    """the first Install (also after Remove, or with seen.json or learned.csv lost): the MRAs already in the watched folders
    that games.csv doesn't know are learned now, as update_all's new games are later (otherwise only a game data
    release brought them back)"""
    try: every = vertical_now(time.monotonic() + SCAN_LIMIT, every=True, full=True)
    except TimeoutError: ulog(f"first look for unknown vertical games gave up after {SCAN_LIMIT} s"); return
    for r in learn(new_in(every)):
        ulog(f"vertical game not in the game list {r['mra']}: " + (f"cw {r['cw']}, fix {r['fix']} ({r['cw_source']})" if r["cw"] != "unknown" else "not tested yet (Other folder)"))
    if not learned_ok(): write_learned([])      # nothing learned: an empty one, so a lost one shows
    save_seen(every)

def made_newer(m):
    """what is installed was made with a newer script or newer game data than this one: says which. None when it wasn't"""
    if not any(installed(m, x) for x in DIRS): return None
    have = versions(); made = m.get("made_by") or {}
    return next((f"{what} {made[k]} made this install, and this is the older {have[k]}" for k, what in (("script", "Script"), ("data", "Game data"))
                 if have[k] and vkey(made.get(k)) > vkey(have[k])), None)

def install_checks(t):
    """before Install changes anything: the things it can't work without, each with what to do"""
    if games_damaged():
        raise SystemExit("The game list (Scripts/vertical_menus/games.csv) is missing or damaged. Nothing was changed. "
                         "Use Check for updates to download it again.")
    if (t.get("cw") or t.get("ccw")) and not os.path.isdir(os.path.join(ARC, "cores")):
        raise SystemExit("No cores found in _Arcade/cores. Nothing was changed. Run update_all first, then Install.")
    newer = made_newer(load_manifest())
    if newer: raise SystemExit(f"{newer}. Nothing was changed. Use Check for updates, then Install again.")
    for d in (HERE, ROOT):
        p = os.path.join(d, ".vm-write-test")
        try: put(p, b"x"); os.remove(p)
        except OSError as e:
            raise SystemExit(f"The MiSTer's storage can't be written ({e.strerror or e}). Nothing was changed.")

SAVES_USED = set()      # the .CFG and .nvm files this Install's entries use

def install_jobs(t, m, need, only, authors):
    """the Install screen's checklist: a job for each part that is selected, and one ("rm:") for each that isn't but has something to
    take out. m: the manifest from before; authors: the ones to add, None when nothing changes"""
    menus = [x for x in DIRS if t.get(x)]; name = lambda x: m.get("dirs", {}).get(x) or DIRS[x]
    ours = bool(m["rbfs"] or any(m["modused"].values())); arc = arcade_on(t) and bool(menus) and not arcade_cant(arcade_hdmi(t))
    items = [("cores", "Downloading cores")] * bool(need) + [("arcadeget", "TATE Arcade's files")] * arc
    if more_on(t): items.append(("more", "More vertical games"))
    elif m.get("more") and not more_wanted(t): items.append(("rm:more", "Removing extra games"))
    elif {g["mra"] for g in more_wanted(t)} - more_here(): items.append(("more", "Games"))
    if m["hidden"] or os.path.isdir(HID): items.append(("other", "Restoring hidden games"))
    for x in DIRS:
        if x not in menus:
            if installed(m, x) and not only: items.append((f"rm:{x}", "Removing " + name(x)))
            continue
        items += [(f"arcade:{x}", "Building games list") if only else (f"build:{x}", "Building " + dir_name(x)), (f"cfg:{x}", "Per-game settings")]
        if not modcores_on(t): items += [(f"rm:cores:{x}", "Removing modified cores")] * ours
        elif not only: items.append((f"cores:{x}", "Modified cores"))
        if scaler_on(t): items.append((f"ini:{x}", "MiSTer.ini settings"))
        elif m["ini"].get(x): items.append((f"rm:ini:{x}", "Removing .ini settings"))
        if only: continue
        if org_groups(): items.append((f"org:{x}", "Organized folders"))
        elif any(mm == x and in_organized(p) for k in ("links", "files") for p, mm in m[k].items()): items.append((f"rm:org:{x}", "Removing organized folders"))
        if PROG.clean.get(x): items.append((f"clean:{x}", "Cleaning up"))
    if onemap_on(t) and menus: items.append(("maps", "Consistent controls"))
    elif any(now != home for now, home, _, _ in map_files()): items.append(("maps", "Restoring button maps"))
    if t.get("sam"): items.append(("sam", "SAM game list"))
    elif m.get("sam"): items.append(("rm:sam", "Removing games from SAM"))
    if arc: items.append(("arcade", "TATE Arcade"))
    elif m.get("arcade"): items.append(("rm:arcade", "Turning off TATE Arcade"))
    if only:
        items += [(f"rm:{x}", "Removing " + name(x)) for x in DIRS if x != only and installed(m, x)]
        if folder_there(m, only): items.append((f"clean:{only}", "Removing " + name(only)))
    if authors is not None: items.append(("auth", "Core authors") if authors else ("rm:auth", "Removing core authors"))
    return items + [("seen", "Finishing up")]

def in_organized(p): return f"/{ORG_DIR}/" in p.replace(os.sep, "/")

def apply(jobs=True):
    """make everything match settings.json "ticks": cw, ccw, scaler, update jobs (organize and names are their own keys)"""
    look_anew(); KNOWN.load()
    try: apply_ticks(jobs)
    finally: look_anew(False)

def apply_ticks(jobs):
    t = settings()["ticks"]; _list[0] = None; only = None; SCREEN[0] = arcade_hdmi(t)
    if arcade_only(t) and (t.get("cw") or t.get("ccw")):      # one list, for the way the screen is turned
        only, = ticked_menus(t)
        t = dict(t, sam=False, **{x: x == only for x in DIRS}); why = arcade_cant(arcade_hdmi(t))
        if why: raise SystemExit(f"TATE Arcade can't show its picture on this MiSTer: {why}. Nothing was changed. Pick another Mode{' or Screen type' * (not arcade_cant(not arcade_hdmi(t)))}.")
    install_checks(t); cancellable(True); data_first(t)
    if LOCKED[0]:
        cores_back()
        for p in stale_tmps():
            try: os.remove(p)
            except OSError: pass
    other_tool_report(t); core_clash_report(t)
    ng = len(org_groups()); per = 0
    for menu in DIRS:
        if t.get(menu):
            per = len(list(rows(modsel(t), mras=mras_on(t)))); PROG.GAME = round(PROG.FULL - (PROG.FULL - PROG.KNOWN) * KNOWN.share(per)); PROG.est[menu] = per * (PROG.GAME + ng * (menu != only)); PROG.add(PROG.est[menu])
    need = cores_needed(t); m0 = load_manifest()
    for menu in DIRS:
        if t.get(menu):     # the old entries: kept, replaced or cleaned up, one unit each
            r = sum(1 for k in ("links", "files", "corelinks") for mm in m0.get(k, {}).values() if mm == menu); PROG.clean[menu] = r; PROG.add(r)
        elif installed(m0, menu): PROG.add(sum(1 for k in ("links", "files") for mm in m0.get(k, {}).values() if mm == menu))     # Remove <menu>
    PROG.lead = PROG.tail = max(20, per * PROG.FULL * 3 // 20); PROG.add(PROG.lead + PROG.tail)      # each takes as long as 15 % of one menu's games when none is remembered
    auth_want = settings().get("authors"); auth_now = sorted(k for k, v in authors_state().items() if v == "ours")
    auth = auth_want is not None and (bool(auth_unlisted()) or sorted(a for a in auth_want if authors_state().get(a, "theirs") != "theirs") != auth_now)
    PROG.plan(install_jobs(t, m0, need, only, set(auth_want or ()) - set(auth_now) if auth else None))
    PROG.item("cores"); PROG.step("Checking cores")
    get_cores(need)      # before anything changes: a failed download leaves the card as it was
    if need: look_anew()
    PROG.stage("lead", .25); arcade_get(t); PROG.stage("lead", .4)
    cancellable(False)
    if not modcores_on(t): drop_core_parts()
    if more_wanted(t) or m0.get("more"): PROG.item("more"); m = load_manifest(); more_sync(m, t); save_manifest(m); look_anew()
    moved_menus(load_manifest())
    if jobs: update_jobs()
    m = load_manifest()
    if not (t.get("cw") or t.get("ccw")) and t.get("hide"): t = dict(t, hide=False)   # never hide everything
    PROG.item("other"); PROG.step("Checking the other _Arcade games")
    moved, renewed, back = apply_hidden(m, bool(t.get("hide")))
    save_manifest(m)
    if moved or renewed or back: look_anew()
    if t.get("hide") and moved: say(f"_Arcade: hid {moved} other games/folders")
    elif back: say(f"_Arcade: showed {back} hidden games/folders again")
    PROG.stage("lead", .3)
    if t.get("scaler") and not scaler_on(t): say(f"{scaler_cant()}: the Scaler games stay in Other (they need MiSTer's scaler)")
    for menu in DIRS:
        if t.get(menu): install(menu, scaler=scaler_on(t), mod=modsel(t), roms=romcheck_on(t),
                                gfix=gamefixes_on(t), adult=adult_on(t), mras=mras_on(t), no50=no50_on(t), noalt=noalt_on(t) and (ng > 0 or menu == only), newdir=newdir_on(t), coinstart=coinstart_on(t), listed=menu == only, show_alts=bool(t.get("arcade_all")))      # folders without the organized ones: alternates stay in _Alternatives
        elif installed(m, menu) and not only: m = load_manifest(); remove_menu(m, menu, planned=True); save_manifest(m)
    if only and not _list[0]["record"]: raise SystemExit("TATE Arcade has no game to list. Nothing was changed. Add ROMs, then Install again, or pick another Mode.")
    PROG.stage("tail", .3); PROG.item("sam", "arcade", "auth", "seen"); PROG.step("Writing the SAM game list" if t.get("sam") else "Finishing")
    m = load_manifest(); sam_apply(m, t)
    PROG.item("arcade")
    on = arcade_apply(m, t)
    if only and on:         # it starts from the list now: what it doesn't need any more goes last
        save_manifest(m); used = _list[0]["used"]
        for menu in DIRS:
            if menu != only and installed(m, menu): remove_menu(m, menu, planned=True)
        folder_drop(m, only); m["modused"][only] = used; m["listed"] = {only: _list[0]["record"]}; m["later"] = _list[0]["later"]
    elif not only and (m.get("listed") or os.path.exists(arcade.LIST)): list_drop(m)
    _list[0] = None
    for menu in [x for x in DIRS if t.get(x) and x != only]:       # each menu has its cores link (one menu's folder name given to the other
        d = os.path.join(ROOT, m.get("dirs", {}).get(menu) or dir_name(menu)); cl = os.path.join(d, "cores")     # and back: the other's
        if os.path.isdir(d) and not os.path.lexists(cl):                                                         # old link was cleaned up)
            os.symlink(os.path.relpath(os.path.join(ARC, "cores"), d), cl); m.setdefault("corelinks", {})[cl] = menu
        elif os.path.islink(cl) and m.get("corelinks", {}).get(cl) not in (None, menu): m["corelinks"][cl] = menu
    for p in [p for p, mm in m["cfgs"].items() if t.get(mm) and p not in SAVES_USED and not os.path.lexists(p)]:
        del m["cfgs"][p]; m.get("cfgdata", {}).pop(p, None); m["nvdata"].pop(p, None)     # gone, and no entry uses it now: not "missing"
    PROG.stage("tail", .3); PROG.item("maps"); button_maps(m, onemap_on(t))
    PROG.item("auth")
    if "authors" in settings(): authors_apply(m, settings()["authors"])      # Extra core authors (the menu's selection)
    note_switches(m, switches(m)[0])
    m["installed_at"] = time.strftime("%Y-%m-%d %H:%M"); m["menus_rev"] = MENUS_REV
    m["made_by"] = {k: v for k, v in versions().items() if k in ("script", "data")}
    save_manifest(m)
    save_mra_cache(); KNOWN.save(put_atomic)
    PROG.stage("tail", .5); PROG.item("seen"); PROG.step("Finishing up")
    try: save_seen(vertical_now(time.monotonic() + SCAN_LIMIT, every=True, full=True))
    except TimeoutError: pass
    PROG.stage("tail", .7); m = load_manifest(); r = boot_hook(m); save_manifest(m)     # no boot check any more: an older install's line goes
    PROG.done = PROG.total; PROG.step("Done")
    say(PROG.report("Install"))
    if r: say("linux/user-startup.sh: the script's old boot-check line taken out")

def check(links=True):
    """games update_all changed since the last apply (all zero = nothing to do). links=False (Install: it makes every link again)
    skips looking for dead links, a stat of each of thousands of links on the card"""
    m = load_manifest(); t = settings()["ticks"]; names = set(); out = {}
    broken = [p for p, mm in m["links"].items() if not os.path.exists(p) and not re.search(r"[\/]_\d+ By ", p)] if links else []
    out["broken"] = len(broken); names.update(os.path.basename(p) for p in broken)
    changed = 0
    lists = [x for v in m.get("listed", {}).values() for x in v.values()]
    gone = [rel for rel, *st in lists if not st and not rel.startswith("@own/") and not src_path(rel)]; out["broken"] += len(gone); names.update(gone)
    for rel, size, mt in list(m["src"].values()) + [x for x in lists if len(x) == 3]:
        p = src_path(rel)
        if not p and rel.startswith("@own/"): continue      # a game fix's own build (Music Ball): made again at each Install, nothing to compare
        if not p or mra_stamp(p) != [size, mt]: changed += 1; names.add(rel)
    out["changed"] = changed
    added = [r for menu in m["missing"] for r in m["missing"][menu] if src_path(r)]
    have = core_files()         # a core came for a game in Other, or one the menus use is gone
    came = {x for v in m["nocore"].values() for x, r in v if have is not None and have_core(r, have)}
    gone = {r for v in m["corewant"].values() for r in v if not have_core(r, have)}
    added = sorted(set(added) | came); out["nocore"] = len(gone); names.update(f"core {r}" for r in gone)
    out["added"] = len(added); names.update(added)
    if t.get("hide") and m["hidden"]:
        back = sorted(arcade_units()); out["unhidden"] = len(back); names.update(back)
    else: out["unhidden"] = 0
    out["games"] = len(names)
    deadline = time.monotonic() + SCAN_LIMIT
    # new vertical MRAs in the folders we watch (only counted once a first apply has recorded what was there)
    out["new"] = []
    if load_seen() is not None:
        out["new"] = new_in(vertical_now(deadline, every=True, full=not links))
    # official cores that now flip a game we run on a modified core
    now, was = switches(m)
    out["retire"] = len(now ^ was); out["to_official"] = len(now - was); out["retired_now"] = sorted(now)
    # our MiSTer.ini block or our CFG / save files gone (update_all or a reset)
    out["restore"] = 0
    ia = m.get("ini_added") or ["", ""]
    if ia[0] and os.path.exists(INI) and ia[0] not in ini_read(): out["restore"] += 1
    out["restore"] += sum(1 for p in m["cfgs"] if not os.path.exists(p)); out["arcade"] = int(arcade_gone(m)); out["restore"] += out["arcade"]
    out["clean"] = out["games"]
    out["todo"] = out["clean"] + len(out["new"]) + out["retire"] + out["restore"]
    return out

def refresh(if_changed):
    """after update_all (boot hook): nothing at all when nothing changed; else learn new games and apply again"""
    t0 = time.monotonic()
    try: c = check()
    except TimeoutError:
        ulog(f"update check gave up after {SCAN_LIMIT} s, nothing changed"); say("update check took too long, nothing changed"); return
    if if_changed and not c["todo"]: return
    why = []
    if c["clean"]: why.append(f"{c['broken']} dead links, {c['changed']} changed MRAs, {c['added']} games back, {c['nocore']} cores gone, {c['unhidden']} unhidden")
    if c["new"]: why.append(f"{len(c['new'])} new vertical MRAs")
    if c["retire"]: why.append("official core flip support changed")
    if c["restore"]: why.append(f"{c['restore']} of the script's ini/settings/save files missing")
    ulog("update_all changed things: " + "; ".join(why or ["apply requested"]))
    for r in learn(c["new"]):
        ulog(f"new game {r['mra']}: " + (f"cw {r['cw']}, fix {r['fix']} ({r['cw_source']})" if r["cw"] != "unknown" else "not tested yet (Other folder)"))
    m = load_manifest()
    ia = m.get("ini_added") or ["", ""]
    if c["restore"] and ia[0] and os.path.exists(INI) and ia[0] not in ini_read(): ulog("the script's MiSTer.ini scaler block was changed or removed: putting it back")
    note_switches(m, set(c["retired_now"]))
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): apply(jobs=False)
    lines = buf.getvalue().strip()
    ulog(*[("  " + l.strip()) for l in lines.splitlines()], f"done in {time.monotonic() - t0:.0f} s")
    put(LAST, time.strftime("%Y-%m-%d %H:%M") + " refreshed after update_all" + LF + lines + LF)
    say(lines)

def status():
    m = load_manifest(); g = games()
    for menu in DIRS:
        links = sum(1 for v in m["links"].values() if v == menu); files = sum(1 for v in m["files"].values() if v == menu)
        if m.get("listed", {}).get(menu): say(f"{menu.upper()}: {listed_shown(m, menu)} games in TATE Arcade's list, no menu folder"); continue
        say(f"{m.get('dirs', {}).get(menu) or DIRS[menu]}: " + (f"installed, {links} links + {files} flipped copies" if links + files else "not installed"))
        if m["ini"].get(menu): say(f"  + {len(m['ini'][menu])} MiSTer.ini scaler sections")
    if m["rbfs"]: say(f"_Arcade/cores: {len(m['rbfs'])} modified cores added by this script")
    ex = sorted(os.path.basename(p) for p in m["rbfs"] if os.path.basename(p).split("_")[0] in extra_cores())
    if ex: say("  additional functionality over the original hardware (adds a flip the board never had): " + ", ".join(ex))
    if more_on(): say("More vertical games: {} of {}".format(*more_count()))
    if m["hidden"]: say(f"_Arcade: {len(m['hidden'])} files/folders hidden")
    if m.get("arcade", {}).get("on"): say(f"TATE Arcade: on, opens at power-on, for {'direct video' if arcade_direct() else 'an HDMI screen' if arcade_on_hdmi(m) else 'a CRT'}{', or direct video as MiSTer picks' if arcade_direct_auto() else ''}")
    if m.get("arcade", {}).get("on") and arcade.newer_mister(): say("  MiSTer {} is installed, TATE Arcade runs its own {}".format(*arcade.newer_mister()))
    tested = sum(1 for x in g if x["cw_source"] == "tested")
    say(f"data: {len(g)} vertical MRAs, {tested} photo-tested, {sum(1 for x in g if x['cw'] == 'unknown')} unknown")

def listed_shown(m, menu):
    """how many games TATE Arcade's list shows: the alternates count only when Games to show has them"""
    t = settings().get("ticks") or {}; alts = t.get("arcade_all") and not noalt_on(t)
    return sum(alts or f"{os.sep}_Alternatives{os.sep}" not in p for p in m.get("listed", {}).get(menu, ()))

def state(changes=True):
    """what is installed now, for the menu's status block and checkboxes. changes=False: without what update_all changed
    (check(): seconds on a big card; the menu asks for it apart, after it is on screen)"""
    m = load_manifest(); g = games(); out = {"menus": {}}
    sub = re.compile(r"[\/](_\d+ (By |Other )|" + re.escape(ALT_STORE) + "|" + re.escape(NEW_DIR) + ")")
    for menu in DIRS:
        # games in the menu's main list (not the organized folders or the Other folder)
        n = sum(1 for p, v in list(m["links"].items()) + list(m["files"].items()) if v == menu and not sub.search(p))
        oth = other_dir(os.path.join(ROOT, m.get("dirs", {}).get(menu) or dir_name(menu))) + os.sep        # the Other folder's games (Show status)
        o = sum(1 for p, v in list(m["links"].items()) + list(m["files"].items()) if v == menu and p.startswith(oth) and p.endswith(".mra"))
        out["menus"][menu] = {"installed": installed(m, menu), "games": n or listed_shown(m, menu), "scaler": len(m["ini"].get(menu, [])), "other": o}
    out["organize"] = bool(settings().get("organize")); out["modcores"] = modcores_on(); out["romcheck"] = romcheck_on(); out["noadult"] = adult_on(); out["fbflips"] = fbflips_on()
    out["more"] = len(m.get("more", {}))
    out["modcores_added"] = len(m["rbfs"]) or sum(map(len, m["modused"].values())); out["arcade_only"] = bool(m.get("listed"))
    out["gamefixes_used"] = sum(1 for v in m.get("gamefixes", {}).values() if v in ("needed", "unknown"))     # games on a fixed file now
    out["gamefixes"] = gamefixes_on(); out["mras"] = mras_on()
    out["no50"] = no50_on(); out["noalt"] = noalt_on(); out["newdir"] = newdir_on(); out["coinstart"] = coinstart_on(); out["onemap"] = onemap_on(); out["sam"] = sam_on() and bool(m.get("sam")); out["sam_menu"] = (m.get("sam") or {}).get("menu")
    out["arcade"] = bool(m.get("arcade", {}).get("on")); out["arcade_menu"] = m.get("arcade", {}).get("menu"); out["arcade_hdmi"] = arcade_on_hdmi(m)
    out["arcade_stopped"] = out["arcade"] and os.path.exists(arcade.STOPPED)
    out["installed_at"] = m.get("installed_at", "")
    made = (m.get("made_by") or {}).get("data"); out["old_data"] = any(x["installed"] for x in out["menus"].values()) and bool(made) and made != versions().get("data")      # Install hasn't used this game data yet
    out["old_menus"] = any(x["installed"] for x in out["menus"].values()) and m.get("menus_rev") != MENUS_REV      # written by another version of the script, whose entries differ
    out["hidden"] = len(m["hidden"]); out["boot"] = "boot" in m
    o = other_tool()
    out["other_tool"] = None if not o else {"found": o["found"], "games": o["games"], "exact": o["exact"]}
    out["names"] = {k: (m.get("dirs", {}).get(k) or DIRS[k]) if installed(m, k) else dir_name(k) for k in DIRS}
    out["first_run"] = not settings().get("ticks") and not any(out["menus"][k]["installed"] for k in DIRS)
    if out["first_run"]: out["noadult"] = out["romcheck"] = True      # a first Install hides adult games and games without ROMs; an install keeps what it has
    out["changes"] = (check() if changes else {"games": 0, "later": True}) if (out["menus"]["cw"]["installed"] or out["menus"]["ccw"]["installed"]) else {"games": 0}
    try: out["last_refresh"] = open(LAST).readline().strip()
    except Exception: out["last_refresh"] = ""
    out["data"] = {"vertical": len(g), "tested": sum(1 for x in g if x["cw_source"] == "tested"),
                   "unknown": sum(1 for x in g if x["cw"] == "unknown")}
    return out

# ---------------------------------------------------------------- versions and updates
# Three parts, each with its own version: the script (semver), the game data (date.N: games.csv, our MRAs, flip saves,
# DIP files) and the modified cores pack (date.N). updates.json on the repo's main branch lists the latest of each
# (version, url, size, sha256; the data names the script version it needs). The card keeps what it has in
# vertical_menus/versions.json. The script and data update at start (Auto-update at start) or with Check for updates;
# the cores pack only at Install, when a ticked menu needs a core that isn't here.
REPO = "rtype-cpu/MiSTer-TATE"
UPDATES = os.environ.get("VM_UPDATES_URL") or f"https://raw.githubusercontent.com/{REPO}/main/updates.json"   # env: test server
VERSIONS = os.path.join(HERE, "versions.json")
KEEP = {"settings.json", "manifest.json", "update.log", "learned.csv", "learned-data.txt", "seen.json", "romcheck_cache.json", "mra_cache.json", "mra_known.json", "counts.json", "last_refresh.txt",
        "versions.json", "other_tool_games.txt", "sam_dates.json", "restart_log.txt"}
LAUNCHER, OLD_LAUNCHERS = "rt-tate-setup.sh", ("vertical_menus.sh", "mister-tate.sh")     # the Scripts-menu file and its earlier names
UPDATED = os.path.join(HERE, ".updated")     # set after a script update until the new menu has started (rollback marker)
CACERT = "/etc/ssl/certs/cacert.pem"

def versions():
    try: v = json.load(open(VERSIONS))
    except Exception:
        try: o = json.load(open(os.path.join(HERE, "version.json")))     # 1.0 test builds
        except Exception: o = {}
        v = {"script": o.get("script", "0"), "data": "", "cores": ""}
    for k in ("script", "data", "cores"): v.setdefault(k, "")
    return v

def save_versions(v):
    put_atomic(VERSIONS, json.dumps(v))

def vkey(v): return [int(x) if x.isdigit() else 0 for x in re.split(r"[.-]", str(v or "0"))]

def fetch(url, dst=None, timeout=30, connect=10, resume=False):
    """bytes of url (or written to dst), with curl where the system has it (what update_all uses on the MiSTer), else with
    urllib. timeout None: no limit on the whole time, only on a stall (under 1 KB/s for STALL seconds), for big downloads on
    slow lines; resume: dst goes on from what an earlier try left (an HTTP range). FileNotFoundError: the server has no
    such file (not published yet)"""
    if shutil.which("curl"): return fetch_curl(url, dst, timeout, connect, resume)
    return fetch_urllib(url, dst, timeout, resume)

def fetch_curl(url, dst, timeout, connect, resume):
    import subprocess
    ca = ["--cacert", CACERT] if os.path.isfile(CACERT) else []      # the MiSTer's CA bundle, as update_all uses
    lim = ["--max-time", str(timeout)] if timeout else ["--speed-limit", "1024", "--speed-time", str(STALL)]
    go_on = ["-C", "-"] if resume and dst and os.path.isfile(dst) and os.path.getsize(dst) else []
    r = subprocess.run(["curl", "-fsSL", "--connect-timeout", str(connect)] + lim + go_on + ca
                       + (["-o", dst] if dst else []) + [url], capture_output=True)
    if r.returncode == 0: return True if dst else r.stdout
    if r.returncode in (22, 33) and go_on:      # the server can't go on from a range (416: the part was complete): from the start
        os.remove(dst); return fetch_curl(url, dst, timeout, connect, False)
    if r.returncode == 22: raise FileNotFoundError(url)
    if r.returncode == 23 and dst and shutil.disk_usage(os.path.dirname(dst)).free < 1 << 20: raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
    raise OSError(r.stderr.decode(errors="replace").strip() or "curl failed")

def fetch_urllib(url, dst, timeout, resume):
    import urllib.request, urllib.error
    if dst and not timeout:         # a big file: in pieces, on from an earlier try (the timeout is per read: a stall)
        have = os.path.getsize(dst) if resume and os.path.isfile(dst) else 0
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
        try: rs = urllib.request.urlopen(req, timeout=STALL)
        except urllib.error.HTTPError as e:
            if e.code == 416 and have: return True      # all of it is there already (the sha256 check tells)
            raise FileNotFoundError(url) from e
        with rs, open(dst, "ab" if have and rs.status == 206 else "wb") as out: shutil.copyfileobj(rs, out, 1 << 16)
        return True
    try: data = urllib.request.urlopen(url, timeout=timeout or STALL).read()
    except urllib.error.HTTPError as e: raise FileNotFoundError(url) from e
    if dst: put(dst, data); return True
    return data
STALL = 60      # seconds under 1 KB/s that end a download with no time limit

def latest(timeout=20, connect=10):
    test = os.path.join(HERE, "updates_test.json")      # testing only: a stand-in for the published updates.json (never shipped)
    if os.path.exists(test): return json.load(open(test))
    return json.loads(fetch(UPDATES, timeout=timeout, connect=connect))

def game_counts(part):
    """how many games a published part adds, changes and removes; those of More vertical games ("more") are in it while that is on"""
    more = part.get("more") if more_on() else None
    return {k: (part.get(k) or 0) + n for k, n in zip(("new_games", "changed_games", "removed_games"), more or (0, 0, 0))}

def check_update(timeout=20, connect=10):
    """what's newer on GitHub: {"ok", "why", "have", "latest", "script", "data", "data_blocked", "cores", "arcade"}: arcade only while it is on"""
    have = versions()
    try: up = latest(timeout, connect)
    except FileNotFoundError: return {"ok": False, "why": "norelease", "have": have}
    except Exception as e: return {"ok": False, "why": "offline", "error": str(e)[:200], "have": have}
    if not (isinstance(up, dict) and isinstance(up.get("script"), dict) and isinstance(up.get("data"), dict)):
        return {"ok": False, "why": "offline", "error": "updates.json is incomplete", "have": have}
    if not isinstance(up.get("cores"), dict): up["cores"] = {"version": ""}       # no cores pack published (yet)
    sc = vkey(up["script"]["version"]) > vkey(have["script"]) and up["script"]["version"] != have.get("skip_script")   # failed here
    da = vkey(up["data"]["version"]) > vkey(have["data"]) or games_damaged()      # damaged games.csv: the same version again
    # game data that needs a newer script waits for that script (it comes first, then the data)
    blocked = da and vkey(up["data"].get("min_script")) > vkey(up["script"]["version"] if sc else have["script"])
    return {"ok": True, "have": have, "latest": {k: {**{x: up[k].get(x) for x in ("version", "size", "min_script", "notes")}, **game_counts(up[k])}
                                                 for k in ("script", "data", "cores")},
            "script": sc, "data": da and not blocked, "data_blocked": blocked,
            "cores": vkey(up["cores"]["version"]) > vkey(have["cores"]),
            "arcade": arcade_newer(up) and bool(record("arcade").get("on"))}

def download(part, dst, what=None, inside=False):
    """one part's zip into dst, checked against its sha256 (ValueError: damaged). The bar follows the file's size as it
    grows (the part's size is in updates.json); inside (an Install, whose bar counts games): only the MB after the step's
    text. No limit on the whole time, only on a stall (at start: 3 minutes at most, never minutes before the menu). An
    unfinished download stays as dst.<sha>.part and the next try goes on from it"""
    import glob, threading
    size = int(part.get("size") or 0); stop = threading.Event(); sha = part["sha256"].lower()
    tmp = f"{dst}.{sha[:12]}.part"
    for old in glob.glob(glob.escape(dst) + ".*.part"):     # a part of another release: no use
        if old != tmp:
            try: os.remove(old)
            except OSError: pass
    dp = 1 if size > 10 << 20 else 2; mb = lambda got: f"{got / 1048576:.{dp}f} of {size / 1048576:.{dp}f} MB"
    bar = PROG.on and size and what and not inside      # only on its own (Check for updates); inside Install the bar counts games
    def watch():
        while not stop.wait(0.25):
            try: got = os.path.getsize(tmp)
            except OSError: got = 0
            if bar: PROG.done = min(got, size); PROG.text = mb(got)
            else: PROG.extra = "  " + mb(min(got, size))
            PROG.emit()
    if bar:
        PROG.item("dl"); PROG.log("add", f"{os.path.basename(part['url'])} ({size / 1048576:.1f} MB)")
        PROG.rest = size // 4; PROG.add(size + PROG.rest); PROG.step(mb(0))      # a quarter kept for unpacking
    if PROG.on and size and (bar or inside): threading.Thread(target=watch, daemon=True).start()
    try:
        if not (size and os.path.isfile(tmp) and os.path.getsize(tmp) >= size):      # all there from an earlier try: the check tells
            fetch(part["url"], dst=tmp, timeout=180 if "--start" in sys.argv else None, resume=True)
    finally:
        stop.set(); PROG.extra = ""
        if bar: PROG.done = max(PROG.done, size); PROG.text = mb(size); PROG.emit(True)
        elif inside: PROG.emit(True)
    if bar: PROG.item("sha"); PROG.step("Checking the download")
    if sha256_file(tmp) != sha:
        os.remove(tmp); raise ValueError("the download is damaged (checksum differs); nothing was changed")
    os.replace(tmp, dst)
    if bar: PROG.log("ok", "sha256 OK")

def is_script_file(f):
    """a file of the script part (zip name): the launcher, README.txt and any vertical_menus/*.py, also one a later
    release adds (an update installs every file of the script zip, so a new module is never dropped)"""
    return f in (LAUNCHER,) + OLD_LAUNCHERS or (f.startswith("vertical_menus/") and f.count("/") == 1
                                                 and (f.endswith(".py") or f == "vertical_menus/README.txt"))

def write_now(p, data):
    """write a file in full (flushed to the card) before anything relies on it"""
    with open(p, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())

def put_back(bk, new_files):
    """undo an unpack: the backed-up files back in place, files it added (no earlier copy) deleted, with what Python compiled from them"""
    scripts = os.path.dirname(HERE)
    for root, _, files in os.walk(bk):
        for f in files:
            s = os.path.join(root, f); d = os.path.join(scripts, os.path.relpath(s, bk))
            shutil.copy2(s, d + ".tmp"); arcade.put_file(d + ".tmp", d)
    for n in new_files:
        for x in (n, n + "c") if n.endswith(".py") else (n,):
            try: os.remove(os.path.join(scripts, *x.split("/")))
            except OSError: pass

def unpack(zp, only=None, marker=None):
    """unpack a part over Scripts/ in three steps, so a power cut or a full card never leaves a mix that can't be undone:
    every file is unpacked aside (.stage) and every file it replaces is copied to backup/<time>/ first; then the marker
    (the script's .updated) is written; only then are the files moved into place. An error while moving puts the backup
    back. User files (KEEP) are never touched. Returns (files, backup folder)"""
    import zipfile
    scripts = os.path.dirname(HERE); stage = os.path.join(HERE, ".stage"); shutil.rmtree(stage, ignore_errors=True)
    bk = os.path.join(HERE, "backup", time.strftime("%Y%m%d-%H%M%S")); moved = []
    try:
        with zipfile.ZipFile(zp) as z:
            names = [i for i in z.infolist() if not i.is_dir()]
            for i in names:
                if i.filename.startswith("/") or ".." in i.filename.split("/") or not (
                        i.filename in (LAUNCHER,) + OLD_LAUNCHERS or i.filename.startswith("vertical_menus/")):
                    raise ValueError("bad path in the download: " + i.filename)
            names = [i for i in names if os.path.basename(i.filename) not in KEEP and (only is None or only(i.filename))]
            per = getattr(PROG, "rest", 0) / (3 * max(1, len(names))); PROG.rest = 0; acc = [0.0]     # the bar's unpacking quarter: 3 steps per file
            def tick(k=1):
                acc[0] += per * k; n = int(acc[0])
                if n: acc[0] -= n; PROG.tick(n)
            new = []
            for i in names:
                if same_file(os.path.join(scripts, *i.filename.split("/")), i): tick(3); continue     # as it is here: not written again, its date stays
                tick(); new.append(i.filename)
                p = os.path.join(stage, *i.filename.split("/")); os.makedirs(os.path.dirname(p), exist_ok=True)
                with z.open(i) as src, open(p, "wb") as out: shutil.copyfileobj(src, out)
            names = new
        added = []
        for n in names:                     # 1. backups of everything that will be replaced
            dst = os.path.join(scripts, *n.split("/"))
            if os.path.exists(dst):
                b = os.path.join(bk, *n.split("/")); os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(dst, b)
            else: added.append(n)
            tick()
        if hasattr(os, "sync"): os.sync()      # the new files and the backups are on the storage
        if marker:                          # 2. the rollback marker, before the first file changes
            write_now(marker + ".tmp", json.dumps(dict(marker_data(), backup=bk, added=added, state="swapping")).encode())
            os.replace(marker + ".tmp", marker)
        try:                                # 3. the swap
            for n in names:
                dst = os.path.join(scripts, *n.split("/")); os.makedirs(os.path.dirname(dst), exist_ok=True)
                arcade.put_file(os.path.join(stage, *n.split("/")), dst); moved.append(n); PROG.log("add", n); tick()
                if dst.endswith(".sh"): os.chmod(dst, 0o755)
        except BaseException:
            try:
                put_back(bk, [n for n in added if n in moved])
                if marker and os.path.exists(marker): os.remove(marker)
            except Exception: pass          # the marker stays: the launcher puts the backup back at the next start
            raise
        if marker:
            write_now(marker + ".tmp", json.dumps(dict(marker_data(), backup=bk, added=added, state="done")).encode())
            os.replace(marker + ".tmp", marker)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    prune_backups(keep=bk)
    return moved, bk

def same_file(p, info):
    """the file at p is what the zip entry holds (size, then CRC-32)"""
    import zlib
    try:
        if os.path.islink(p) or not os.path.isfile(p) or os.path.getsize(p) != info.file_size: return False
        crc = 0
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""): crc = zlib.crc32(b, crc)
        return crc == info.CRC
    except OSError: return False

_MARKER = {}
def marker_data(): return dict(_MARKER)

DATA_LIST = os.path.join(HERE, "data_files.txt")      # every file of the installed game data release (zip names); comes with the data
def data_list():
    """the files the installed game data release shipped, or None (a release before the list)"""
    try: return {l.strip() for l in open(DATA_LIST, encoding="utf-8") if l.strip()}
    except OSError: return None

def withdraw(had, now, bk):
    """after a game data update: delete the files the earlier release shipped and this one no longer has (a withdrawn
    start-up save, per-core save, switch block, MRA or fix: they would still be used just because they exist). Only files
    on the earlier release's list, never a file this script didn't ship; each is copied to the update's backup first.
    Returns the names deleted"""
    if not had or not now: return []
    scripts = os.path.dirname(HERE); out = []
    for n in sorted(had - now):
        if not n.startswith("vertical_menus/") or ".." in n.split("/") or is_script_file(n) or os.path.basename(n) in KEEP: continue
        p = os.path.join(scripts, *n.split("/"))
        if not os.path.isfile(p): continue
        try:
            b = os.path.join(bk, *n.split("/")); os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(p, b)
            os.remove(p); out.append(n); PROG.log("del", n)
        except OSError as e: ulog(f"game data update: {n} could not be deleted ({e})")
    if out: ulog(f"game data update: {len(out)} files the new release no longer has deleted (copies in {bk}): {', '.join(out[:20])}")
    return out

def prune_backups(keep=None, n=2):
    """backup/ keeps the newest n update backups (one is ~7 MB) and never one a rollback marker names"""
    d = os.path.join(HERE, "backup")
    try: olds = sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)))
    except OSError: return
    hold = {os.path.basename(keep or "")}
    try: hold.add(os.path.basename(json.load(open(UPDATED)).get("backup", "")))
    except Exception: pass
    for x in olds[:-n] if len(olds) > n else ():
        if x not in hold: shutil.rmtree(os.path.join(d, x), ignore_errors=True)

def update_part(name, up=None):
    """download and install the script or the game data; returns what the menu shows"""
    up = up or latest(); part = up[name]; tmp = os.path.join(HERE, f".{name}.zip"); v = versions()
    PROG.plan([("dl", "Download"), ("sha", "Check sha256"), ("unpack", "Unpack")])      # the Updating screen's steps
    try:
        download(part, tmp, "Downloading the " + ("script" if name == "script" else "game data"))
        PROG.item("unpack"); PROG.step("Unpacking")
        if name == "script":
            _MARKER.clear(); _MARKER.update({"from": v["script"], "to": part["version"]})
            files, bk = unpack(tmp, only=is_script_file, marker=UPDATED)
        else:
            had = data_list(); before = switches({})[0]
            files, bk = unpack(tmp, only=lambda f: not is_script_file(f))
            files += withdraw(had, data_list(), bk); pictures = set(files) <= {"vertical_menus/pictures.json"}
            cl = os.path.join(MODC, "cores.txt"); os.makedirs(MODC, exist_ok=True)     # the cores this data can use
            rel = os.path.relpath(cl, os.path.dirname(HERE)).replace(os.sep, "/")       # in the backup too, so a rollback puts it back
            if os.path.isfile(cl):
                os.makedirs(os.path.dirname(os.path.join(bk, rel)), exist_ok=True); shutil.copy2(cl, os.path.join(bk, rel))
            files.append(rel); cores = LF.join(up["cores"].get("files", [])) + LF
            try:
                with open(cl, encoding="utf-8", newline="") as f: pictures = pictures and f.read() == cores
            except OSError: pictures = False
            put_atomic(cl, cores)      # whole or not at all: a full card keeps the old list
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    PROG.done = max(PROG.done, PROG.total); PROG.emit(True)      # unpacked: the bar's end
    if name == "data" and os.path.exists(UPDATED):     # a script update that hasn't started yet: if it fails to start, its
        try:                                           # rollback takes this game data back too (it may need the newer script)
            u = json.load(open(UPDATED))
            u["data"] = {"backup": bk, "from": v.get("data", ""), "rows": v.get("data_rows", 0),
                         "added": [n for n in files if not os.path.exists(os.path.join(bk, *n.split("/")))]}
            write_now(UPDATED + ".tmp", json.dumps(u).encode()); os.replace(UPDATED + ".tmp", UPDATED)
        except (OSError, ValueError): pass
    was, v[name] = v[name], part["version"]
    if name == "data": v["data_rows"] = part.get("rows") or 0
    save_versions(v)
    ulog(f"{'script' if name == 'script' else 'game data'} updated to {part['version']}: {len(files)} files changed, old ones in {bk}")
    out = {"part": name, "version": part["version"], "files": len(files), "backup": bk,
           **game_counts(part)}
    m = load_manifest()
    if name == "data" and (installed(m, "cw") or installed(m, "ccw")):
        global _games; _games = None
        out["to_official"] = moved_titles(switches(m)[0] - before)      # what these rules move, with the cores that are here
    if name == "data" and pictures:
        try: out["pictures"] = new_pictures(m, v["data"], was)
        except (OSError, ValueError, LookupError, TypeError) as e: ulog(f"the new pictures wait for Install ({e!r})")
    return out

def new_pictures(m, version, was):
    """a game data update that brought pictures only needs no Install: the list gets them now. What is installed then counts as made
    with this game data, when it was made with the one before"""
    n = arcade_new_pictures(m, settings()["ticks"]) if any(installed(m, x) for x in DIRS) else 0
    if (m.get("made_by") or {}).get("data") == was: m["made_by"]["data"] = version; save_manifest(m)
    return n

def autoupdate(only_check=False, timeout=5, connect=3):
    """at start: a short check; the script first (the menu restarts), else compatible game data. Offline: nothing"""
    r = check_update(timeout, connect)
    if not r.get("ok"): return {"ok": False, "why": r.get("why")}
    if only_check: return r
    try:
        up = latest(timeout, connect)
        if r["script"]: return dict(update_part("script", up), ok=True, restart=True)
        if r["data"]: return dict(update_part("data", up), ok=True)
    except Exception as e: return {"ok": False, "why": "failed", "error": str(e)[:300]}
    return {"ok": True, "part": None, "data_blocked": r["data_blocked"]}

def started():
    """the menu came up: after a script update the rollback marker goes; the launcher's old name goes once the new one is there"""
    if os.path.exists(UPDATED): os.remove(UPDATED)
    if os.path.isdir(CORES_ASIDE):
        try:
            import fcntl
            with open(os.path.join(HERE, ".lock"), "w") as f: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); cores_back()      # not while an Install works with them
        except (ImportError, OSError): pass
    scripts = os.path.dirname(HERE)
    for old in OLD_LAUNCHERS if os.path.isfile(os.path.join(scripts, LAUNCHER)) else ():
        if os.path.isfile(os.path.join(scripts, old)):
            try: os.remove(os.path.join(scripts, old)); ulog(f"Scripts/{old} removed: the script is Scripts/{LAUNCHER} now")
            except OSError: pass

def cores_needed(t):
    """our modified cores the ticked menus use that aren't in vertical_menus/cores yet (downloaded at Install)"""
    return once(("cores", json.dumps(t, sort_keys=True), id(games())), lambda: cores_missing(t)) if modcores_on(t) else set()

def cores_missing(t):
    need = set()
    for menu in DIRS:
        if not t.get(menu): continue
        for g in rows(modsel(t)):
            if not g.get("modcore"): continue
            fix = place(g, menu, scaler_on(t))
            if fix not in ("nofix", "scaler-off", "untested", "hangs", "broken", "not15", "parked", "horizontal", "one-way") and (g["mra"].startswith("@own/") or fix != "link" or loadfix(g)):
                need.add(g["modcore"])
            elif fix == "link" and gamefixes_on(t) and game_fixes().get(g["mra"]) and menu in (game_fixes()[g["mra"]].get("menus") or [menu]) \
                    and gfix_core(game_fixes()[g["mra"]], g) and gfix_check(game_fixes()[g["mra"]], g["modcore"])[0] in ("NEEDED", "CHANGED"):
                need.add(g["modcore"])      # an as-is entry whose game fix loads our core
    return {f for f in need if not core_ok(os.path.join(MODC, f))}

def data_first(t):
    """the cores pack lacks cores this game data names, and newer game data is out (made for the newer pack): download that
    game data first (as Check for updates does: sha256 checked, old files backed up, put back on an error), then start
    Install again in a fresh process, so every list comes from the new data. Not possible: get_cores says what to do"""
    if os.environ.get("VM_DATA_FIRST"): return          # this is that fresh process: once only
    need = cores_needed(t)
    if not need: return
    try: up = latest()
    except Exception: return                            # offline: get_cores says so
    files = (up.get("cores") or {}).get("files") or []; d = up.get("data") or {}; v = versions()
    if not files or not set(need) - set(files) or vkey(d.get("version")) <= vkey(v.get("data")): return
    if vkey(d.get("min_script")) > vkey(v.get("script")): return     # needs a newer script first: Check for updates
    cancellable(False)
    say(f"Game data {d['version']} is needed for the newer modified cores: downloading it first...")
    try: u = update_part("data", up)
    except Exception as e:
        download_error(e); raise SystemExit("Downloading the newer game data failed. Nothing was changed. " + what_next(e, "Try Install again."))
    n = [f"{u[k]} {w}" for k, w in (("new_games", "new"), ("changed_games", "changed"), ("removed_games", "removed")) if u.get(k)]
    say(f"Game data updated to {u['version']}" + (": " + ", ".join(n) + " games" if n else ""))
    say(NEWDATA + str(u["version"]))
    PROG.log("ok", f"Game data {u['version']} installed")
    sys.stdout.flush(); sys.stderr.flush()
    os.environ["VM_DATA_FIRST"] = "1"
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])

def get_cores(need):
    """download the cores pack, check its sha256, unpack only the .rbf files into vertical_menus/cores"""
    import zipfile
    if not need: return
    try: up = latest()
    except Exception as e:
        download_error(e); raise SystemExit(f"Could not download {len(need)} modified cores. The MiSTer may be offline. Nothing was changed. "
                         "Check the network, or turn off Modified core files (Options, Cores and fixes).")
    part = up["cores"]; mb = f" ({part['size'] / 1048576:.0f} MB)" if part.get("size") else ""
    older = vkey(up["data"]["version"]) > vkey(versions()["data"])
    def lacking(left):      # the pack doesn't have them: game data older than the cores pack (it names cores of an older pack)
        if older: return (f"The game data is older than the modified cores ({', '.join(sorted(left)[:3])} not in the pack). Nothing was "
                          "changed. Use Check for updates, then Install again.")
        return (f"The cores pack has no {', '.join(sorted(left))}. Nothing was changed. "
                "Turn off Modified core files (Options, Cores and fixes).")
    if part.get("files") and set(need) - set(part["files"]): raise SystemExit(lacking(set(need) - set(part["files"])))     # updates.json lists the pack: no download for nothing
    say(f"Modified cores: downloading {len(need)}{mb}...")
    tmp = os.path.join(HERE, ".cores.zip")
    try:
        download(part, tmp, "Downloading modified cores", inside=True)
        os.makedirs(MODC, exist_ok=True); n = 0
        with zipfile.ZipFile(tmp) as z:
            for i in z.infolist():
                f = os.path.basename(i.filename)
                if i.is_dir() or not f.endswith(".rbf") or core_ok(os.path.join(MODC, f)): continue
                with z.open(i) as src, open(os.path.join(MODC, f + ".tmp"), "wb") as out: shutil.copyfileobj(src, out); out.flush(); os.fsync(out.fileno())
                os.replace(os.path.join(MODC, f + ".tmp"), os.path.join(MODC, f)); n += 1
    except ValueError: raise SystemExit("The cores download is damaged (checksum differs). Nothing was changed. Try Install again.")
    except Exception as e: download_error(e); raise SystemExit("Downloading the modified cores failed. Nothing was changed. "
                                            + what_next(e, "Try Install again: it goes on from where this download stopped."))
    finally:
        for p in [tmp] + [os.path.join(MODC, f + ".tmp") for f in need]:
            if os.path.exists(p): os.remove(p)
    left = {f for f in need if not core_ok(os.path.join(MODC, f))}
    drop_old_cores(part.get("files") or [])
    v = versions(); v["cores"] = part["version"]; save_versions(v)
    if left: raise SystemExit(lacking(left))
    ulog(f"downloaded {n} modified cores (pack {part['version']})"); say(f"  {n} cores in Scripts/vertical_menus/cores")

def core_family(f):
    """RT-Argus_20261213b.rbf -> rt-argus (the core, without its date)"""
    return re.sub(r"_\d{8}[a-z]?\.rbf$", "", f, flags=re.I).lower()

def drop_old_cores(pack):
    """after a cores download: our cores in vertical_menus/cores that a newer one in the pack replaced (same core, other
    date) are deleted; any other file stays. _Arcade/cores keeps its own copies"""
    if not pack: return
    fams = {core_family(f) for f in pack}; n = 0
    named = {x.lower() for g in games() for x in (g.get("modcore") or "", g.get("rbf") or "") if x}     # still named by the game data
    for f in os.listdir(MODC) if os.path.isdir(MODC) else []:
        if f.lower().endswith(".rbf") and f not in pack and core_family(f) in fams and re.search(r"_\d{8}[a-z]?\.rbf$", f, re.I) \
                and f.lower() not in named and f[:-4].lower() not in named:
            try: os.remove(os.path.join(MODC, f)); n += 1
            except OSError: pass
    if n: ulog(f"vertical_menus/cores: {n} older modified cores deleted (the new pack has newer ones)")

def drop_core_parts():
    """Modified core files off: an unfinished cores download (up to ~230 MB) is no use any more"""
    import glob
    for p in glob.glob(glob.escape(os.path.join(HERE, ".cores.zip")) + ".*.part"):
        try: os.remove(p)
        except OSError: pass

LOCKED = [False]        # this process holds the lock (Install, Remove...): only then does it clean up after a cut-off Install

def lock():
    try:
        import fcntl
        f = open(os.path.join(HERE, ".lock"), "w"); fcntl.flock(f, fcntl.LOCK_EX); LOCKED[0] = True; return f
    except ImportError: LOCKED[0] = True; return None

def run_install():
    apply(); say(RESULT + json.dumps({"ok": True}))
    if not os.environ.get("VM_PROGRESS"): arcade.list_renew()      # the setup screen has it done when it closes

def folder_command(menu, scaler=False):
    if load_manifest().get("listed"):
        raise SystemExit("TATE Arcade only is installed: its games are in no folder. Nothing was changed.\n"
                         "For a folder, run rt-tate-setup.sh, pick another Mode and press Install.")
    install(menu, scaler=scaler)

def run_update(part):
    try: r = dict(update_part(part), ok=True)
    except Exception as e: r = {"ok": False, "error": str(e)[:300]}
    say(RESULT + json.dumps(r))

def show(value): say(json.dumps(value))

MENUS = tuple(DIRS); PARTS = ("script", "data")
# command: (its arguments, the first argument's allowed values, takes the lock, what runs, one line of help)
COMMANDS = {
    "apply":       ("[--delete-cfg] [--cfg-back]", None, True, lambda a: run_install(),
                    "Install: make everything match the saved ticks (settings.json)"),
    "refresh":     ("[--if-changed]", None, True, lambda a: refresh("--if-changed" in sys.argv),
                    "apply again (with --if-changed: only after update_all changed games)"),
    "install":     ("cw|ccw", MENUS, True, lambda a: folder_command(a[0]), "build (or rebuild) that menu"),
    "scaler":      ("cw|ccw", MENUS, True, lambda a: folder_command(a[0], scaler=True),
                    "the same, with per-game MiSTer.ini scaler entries"),
    "remove":      ("cw|ccw", MENUS, True, lambda a: remove(a[0]), "remove one menu (and its ini lines)"),
    "revert":      ("", None, True, lambda a: revert(), "remove everything this script made, show hidden games again"),
    "uninstall":   ("[arcade] [menus] [authors] [script] [--delete-cfg]", None, True, lambda a: uninstall(a),
                    "the Remove window: TATE Arcade, the menus, the core author .inis, the script itself"),
    "arcadeundo":  ("", None, True, lambda a: arcade_undo(), "TATE Arcade: put the version before a cut-off update back (run at power-on)"),
    "arcade":      ("on|off", ("on", "off"), True, lambda a: arcade_switch(a[0] == "on"), "TATE Arcade at power-on, or MiSTer's menu"),
    "status":      ("", None, False, lambda a: status(), "what is installed (the default)"),
    "state":       ("[--quick]", None, False, lambda a: show(state("--quick" not in sys.argv)), "JSON: what is installed (for the menu)"),
    "check":       ("", None, False, lambda a: show(check()), "JSON: what update_all changed since the last Install"),
    "cfgcheck":    ("", None, False, lambda a: show(cfg_check()), "JSON: per-game settings changed since Install"),
    "gamefixes":   ("", None, False, lambda a: show(gfix_report()), "JSON: the game fixes and their state"),
    "versions":    ("", None, False, lambda a: show(versions()), "JSON: the installed script, game data and cores versions"),
    "checkupdate": ("", None, False, lambda a: show(check_update()), "JSON: what a newer release offers"),
    "update":      ("script|data [--start]", PARTS, True, lambda a: run_update(a[0]), "download and install that part of the newest release"),
    "autoupdate":  ("[--check]", None, True, lambda a: show(autoupdate(only_check="--check" in sys.argv)),
                    "the check at start (with --check: look only)"),
    "started":     ("", None, False, lambda a: started(), "the menu started: an updated script is kept"),
    "nvbackups":   ("", None, False, lambda a: say("\n".join(nv_backups())), "the save backups, newest first"),
    "nvrestore":   ("[BACKUP]", None, False, lambda a: nv_restore(a[0] if a else None), "put save files back from a backup (the newest unless named)"),
    "help":        ("", None, False, lambda a: say(usage()), "this list"),
}

def usage():
    w = max(len(f"{c} {v[0]}") for c, v in COMMANDS.items())
    return "\n".join(["usage: python3 vm.py COMMAND", ""] + [f"  {(c + ' ' + v[0]).ljust(w)}  {v[4]}" for c, v in COMMANDS.items()])

def main():
    cmd, rest = (args[0], args[1:]) if args else ("status", [])
    if "--help" in sys.argv or "-h" in sys.argv: cmd = "help"
    unknown = [a for a in sys.argv[1:] if a.startswith("--") and a not in OPTIONS]
    if cmd != "help" and unknown: sys.exit(f"{unknown[0]}: no such option. Nothing was changed.\n\n{usage()}")
    if cmd not in COMMANDS: sys.exit(f"Unknown command: {cmd}\n\n{usage()}")
    _, first, locks, run, _ = COMMANDS[cmd]
    if first and (not rest or rest[0] not in first): sys.exit(f"{cmd} needs one of: {', '.join(first)}\n\n{usage()}")
    if os.path.exists(ASYNC): card_left_async()
    if not locks: return run(rest)
    held = lock()      # kept until the command ends: closing the file lets the lock go
    import signal
    for sg in ("SIGTERM", "SIGHUP"):      # a stopped job ends through the finally below: journal written, card back to sync
        if hasattr(signal, sg): signal.signal(getattr(signal, sg), _stopped)
    try:
        with fast_card(): run(rest)
    finally: journal_sync()

if __name__ == "__main__":
    main()
