#!/usr/bin/env python3
"""Menu for vertical_menus.sh: a list of tick boxes in sections, what the highlighted line does under it,
Install / Remove / Exit buttons and a line of key hints (the "Night" style of script/prototype).
Drawn on the framebuffer, rotated as chosen with "Rotate this menu" (kept in settings.json);
falls back to plain console text without a framebuffer (or with VM_PLAIN=1).
Layout and wording were tried out first in script/prototype (ui_changes.csv, wording_changes.csv)."""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vm as V

def vm(*a, ticks=None):
    env = dict(os.environ)
    if ticks is not None: env["VM_TICKS"] = json.dumps(ticks)
    r = subprocess.run([sys.executable, os.path.join(HERE, "vm.py"), *a], capture_output=True, text=True, env=env)
    return (r.stdout + r.stderr).strip()

# Rotate this menu: CW -> CCW -> normal -> CW (CW and CCW are 180 apart, so a flipped screen is one press away)
ROT_NEXT = {"cw": "ccw", "ccw": "0", "0": "cw"}
ROT_NAME = {"cw": "CW", "ccw": "CCW", "0": "Normal"}
ROT_LONG = {"cw": "CW (Clockwise)", "ccw": "CCW (Counter-clockwise)", "0": "Normal (not rotated)"}

OK = ("link", "dip", "osd", "nvram", "scaler")
COUNTED = ("modcores", "fbflips", "mras", "gamefixes", "scaler", "noadult", "romcheck")      # the ticks the game counts depend on
_fixes = None
def fix_entries():
    """game_fixes.json by menu entry: (the shipped ones, the ones still waiting for a CRT check)"""
    global _fixes
    if _fixes is None:
        al = [(V.gfix_entry(f), f) for f in V.game_fixes(True)]
        ship = lambda f: bool(f.get("crt_verified")) or f["type"] in V.GFIX_DROP
        _fixes = {e: f for e, f in al if e and ship(f)}, {e: f for e, f in al if e and not ship(f)}
    return _fixes

def stock_dead(f, g, p):
    """the official file doesn't work without this fix (as vm.gfix_dead / gfix_waiting, going by the catalogue)"""
    return f.get("without") == "broken" or bool(f.get("without") and not (g.get("modcore") and p in ("osd", "dip", "nvram")))

def tally_key(checks):
    return (modsel(checks), bool(checks["mras"]), bool(checks["gamefixes"]), bool(checks["scaler"]), bool(checks["noadult"]), bool(checks.get("romcheck")))

def tally(checks):
    """what Install would give with these ticks on a card with every official file, per menu: games in the main list (the scaler's are in
    it when ticked), games the scaler is for, adult games in the list, Other folder. Counts as vm.install does, without looking at the card"""
    mod, mras, gfix = modsel(checks), bool(checks["mras"]), bool(checks["gamefixes"]); sc, noadult = bool(checks["scaler"]), bool(checks["noadult"])
    roms = bool(checks.get("romcheck")); key = ("tally", mod, mras, gfix, sc, noadult, roms)
    if key in _cache: return _cache[key]
    ship, waiting = fix_entries(); out = {}; rs = _cache.get(("rows", mod, mras)); miss = {"cw": [], "ccw": []}
    if rs is None: rs = _cache[("rows", mod, mras)] = V.rows(mod, mras=mras, pack=True)
    for menu in ("cw", "ccw"):
        c = {"main": 0, "scaler": 0, "adult": 0, "other": 0, "modcores": 0, "fbflips": 0, "mras": 0, "gamefixes": 0, "rt": 0, "gfile": 0}
        for g in rs:
            g = V.menu_row(g, menu); p = V.place(g, menu, sc); f = ship.get(g["mra"])
            here = f and menu in (f.get("menus") or [menu])
            w = (None if here else f) if f else waiting.get(g["mra"])
            if w and p in OK and stock_dead(w, g, p): p = "broken"
            if not here or f.get("to_rbf") in V.LOADFIX: f = None
            if f and f["type"] in V.GFIX_DROP:
                if gfix: continue
                if stock_dead(f, g, p): p = "broken"
                f = None
            if noadult and g.get("adult"): continue
            if f and not gfix and (f["type"] == "derive_patch" or f["type"] == "replace_file" and g["mra"].startswith("@own/")): continue     # the fix is the only file
            if f and f["type"] == "derive_patch" and not derive_zip(f): continue     # made from the user's own ROM: not without it, as Install
            if f and f["type"] != "nvram" and not (gfix and (mod or not (f.get("to_rbf") or "").startswith("RT-"))) and stock_dead(f, g, p): p = "broken"
            if p in ("parked", "horizontal", "one-way"): continue
            rbf = g.get("rbf") or g["core"]
            if p in OK and (g.get("need_zip") or (not g.get("modcore") and (rbf.startswith("RT-") or rbf == "jtslap"))): p = "other"    # no such official core
            if p in OK and roms and rom_missing(g, ship.get(g["mra"]) if here and gfix else None):      # Only games with ROMs: Other / Missing ROMs, as Install
                p = "other"; miss[menu].append(os.path.basename(g["mra"])[:-4])
            if p in OK:
                c["main"] += 1; c["scaler"] += p == "scaler"; c["adult"] += bool(g.get("adult"))
                own = g["mra"].startswith("@own/")      # what brought it (the Install modified cores help): as modcore_table, fb_table, mra_help
                mc = on_modcore(g, p)
                fx = bool(f and gfix and (mod or not (f.get("to_rbf") or "").startswith("RT-")))     # a fix on our core needs it
                c["modcores"] += mc; c["fbflips"] += mc and V.is_fb(g); c["mras"] += own and not g.get("modcore"); c["gamefixes"] += fx
                c["rt"] += mc or (fx and (f.get("to_rbf") or "").startswith("RT-"))     # on one of our cores (the tests count these)
                c["gfile"] += fx and f["type"] != "nvram"       # a fixed MRA (not a start-up save)
            else:
                c["other"] += 1; c["scaler"] += p == "scaler-off"
        out[menu] = c
    _cache[key] = out
    if roms: _cache[("missing",) + key[1:-1]] = miss; V.save_romcache()
    return out

def scanned(checks):
    """Only games with ROMs: the games with missing ROMs that the ticks would put in the menus ({menu: [names]}), or None before a scan"""
    k = tally_key(checks)
    return _cache.get(("missing",) + k[:-1]) if ("tally",) + k[:-1] + (True,) in _cache else None

def scan_roms(scr, checks, fresh=False):
    """check every game's ROM zips now (read-only: the MRAs and the zips they name); fresh = Scan now: look again"""
    if fresh:
        for k in [k for k in _cache if k[0] == "tally" and k[-1]]: del _cache[k]
    if scanned(checks) is None: busy(scr, "Scanning ROMs...")
    tally(dict(checks, romcheck=True)); _cache["scan_at"] = time.strftime("%H:%M")
    return scanned(checks)

def scan_line(checks):
    m = scanned(checks)
    if m is None: return "Not scanned yet"
    return f"Missing ROMs: CW {len(m['cw'])} / CCW {len(m['ccw'])}"      # fits the 29-character line of the turned screen

def derive_zip(f):
    """a derive_patch fix's ROM zip is on this MiSTer (vm.derive_patch makes the game from it)"""
    z = (f.get("derive") or {}).get("zip") or ""
    return bool(z) and any(os.path.isfile(os.path.join(V.ROOT, r, z)) for r in V.GFIX_ROMDIRS)

def rom_missing(g, fix=None):
    """Only games with ROMs: the game's MRA (a corrected copy's, for a replace_file game fix) loads something that isn't on this
    MiSTer (vm.rom_problem, as Install checks it)"""
    src = V.gfix_state(fix, True, V.gfix_core(fix, g))[2] if fix and fix["type"] == "replace_file" else None
    src = src or V.src_path(g["mra"])
    return bool(src and os.path.isfile(src) and V.rom_problem(src))

ITEMS = ["rotate", "cw", "ccw", "organize", "mods", "roms", "scaler", "updates", "more", "checkupd"]
ROMS = ["romcheck", "romscan", "romlist"]      # the Only games with ROMs screen
MODS = ["modcores", "fbflips", "mras", "gamefixes"]          # the Install modified cores screen
UITEMS = ["u_new", "u_clean", "u_retire", "u_restore"]       # the Update handling screen (no boot check: they run at Install)
UKEYS = tuple(UITEMS)
MITEMS = ["name_cw", "name_ccw", "names_reset", "noadult", "autoupd", "apply"]     # the More settings screen
BUTTONS = ["Install", "Remove", "Exit"]
UBUTTONS = ["Back", "Log"]
NAMES = {"cw": "Vertical CW menu", "ccw": "Vertical CCW menu", "scaler": "Scaler ini (optional)", "mods": "Install modified cores",
         "modcores": "Modified core files", "fbflips": "Frame-buffer flip cores", "mras": "Modified MRAs", "gamefixes": "Game fixes",
         "romcheck": "Only games with ROMs", "roms": "Only games with ROMs", "romscan": "Scan now", "romlist": "Show missing games", "organize": "Organized folders", "updates": "Update handling",
         "more": "More settings", "checkupd": "Check for updates",
         "u_new": "Add new vertical games", "u_clean": "Clean up changes", "u_retire": "Use official cores", "u_restore": "Restore flip settings"}
ACTIONS = ("rotate", "updates", "more", "checkupd", "romscan", "romlist")
OPENS = ("mods", "roms", "updates", "more", "name_cw", "name_ccw", "custom")       # lines that open a screen: a ">" at the right
HEADS = {"cw": "MENUS", "mods": "GAMES", "updates": "SETTINGS", "name_cw": "FOLDER NAMES", "noadult": "OPTIONS", "apply": "APPLY"}     # a section starts at this line
SHORT = {"rotate": "Turn this menu's picture", "cw": "Add a CW monitor folder", "ccw": "Add a CCW monitor folder", "organize": "Sort games into folders",
         "mods": "Add cores, MRAs, game fixes", "romcheck": "Send missing ROMs to Other", "roms": "Send missing ROMs to Other", "romscan": "Check every game's ROMs",
         "romlist": "List the games found", "scaler": "Scale games that can't flip", "updates": "Pick jobs after update_all",
         "more": "Set names, adult, updates", "checkupd": "Get a newer script or data", "modcores": "Use cores changed to flip", "fbflips": "Flip in a frame buffer",
         "mras": "Turn games with MRA copies", "gamefixes": "Fix games that run wrong", "u_new": "Put new games in the menus", "u_clean": "Rebuild removed/renamed games",
         "u_retire": "Switch to official cores", "u_restore": "Put back flips, MiSTer.ini", "name_cw": "Rename this menu's folder", "name_ccw": "Rename this menu's folder",
         "names_reset": "Go back to the default names", "noadult": "Leave adult-only games out", "autoupd": "Ask GitHub at each start", "apply": "Install with these settings",
         "Install": "Build the menus", "Remove": "Undo it all", "Exit": "Go back to the MiSTer menu", "Back": "Go back, keep these ticks", "Log": "See what the update jobs did"}
HIDE_WARN = ""      # "Hide other games" is gone (older installs: Install shows the hidden games again)

PRESETS = {"cw": ["_[ TATE CW ]", "_TATE CW", "_Vertical CW", "_Arcade TATE CW"],
           "ccw": ["_[ TATE CCW ]", "_TATE CCW", "_Vertical CCW", "_Arcade TATE CCW"]}
NAME_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-[]().,"
NAME_RULES = f'Starts with _ like every main menu folder (added for you), up to {V.NAME_MAX} characters, none of / \\ : * ? " < > |.'

# ---------------------------------------------------------------- help texts
_cache = {}
def on_modcore(g, p):
    """the menu entry starts one of our modified cores (as vm.install): a flipped copy names it; a plain link keeps the MRA's own
    <rbf> (our own MRA can name our core: as-is in one menu, flipped in the other), except a core that fixes the game itself"""
    if not g.get("modcore") or p not in ("link", "dip", "osd", "nvram"): return False
    if p != "link" or V.loadfix(g): return True
    if not g["mra"].startswith("@own/"): return False
    k = ("ownrbf", g["mra"])
    if k not in _cache:
        src = V.src_path(g["mra"])
        _cache[k] = V.mra_tag(open(src, encoding="utf-8", errors="replace").read(), "rbf") if src else ""
    return _cache[k].startswith("RT-")

def modcore_table():
    """games in each menu's main list that run on one of our modified cores, per core (rbf name before the date)"""
    if "mc" in _cache: return _cache["mc"]
    ex = V.extra_cores(); per = {}
    for menu in ("cw", "ccw"):
        for g in V.rows(True, pack=True):
            p = V.place(g, menu, False)        # an as-is official MRA keeps its stock core (as vm.install)
            if on_modcore(g, p):
                k = g["modcore"].split("_")[0]; per.setdefault(k, {"cw": 0, "ccw": 0})[menu] += 1
    short = lambda k: (k[3:] if k.startswith("RT-") else k).replace("-AddFlip", "").replace("DataEast", "")[:18]   # RT-<core>: all ours; * = added flip
    lines = [f"{'Core (RT-)':<19}{'CW':>3}{'CCW':>5}"]
    for k, v in sorted(per.items(), key=lambda kv: (-kv[1]["cw"], -kv[1]["ccw"], kv[0].lower())):
        lines.append(f"{short(k) + ('*' if k in ex else ''):<19}{v['cw']:>3}{v['ccw']:>5}")
    lines.append("* adds a flip the board never had")
    tot = {m: sum(v[m] for v in per.values()) for m in ("cw", "ccw")}
    _cache["mc"] = (tot, "\n".join(lines)); return _cache["mc"]

def fb_table():
    """games in each menu's main list whose flip stores the picture in a frame buffer: totals, cores, pages of games"""
    if "fb" in _cache: return _cache["fb"]
    per, games = {}, {}
    for menu in ("cw", "ccw"):
        for g in V.rows(True, pack=True):
            p = V.place(g, menu, False)        # an as-is official MRA keeps its stock core (as vm.install)
            if V.is_fb(g) and on_modcore(g, p):
                k = g["modcore"].split("_")[0]; per.setdefault(k, {"cw": 0, "ccw": 0})[menu] += 1
                n = re.sub(r"\s*\[[^]]*\]", "", g.get("name") or os.path.basename(g["mra"])[:-4])
                games.setdefault((n, menu.upper()), 0); games[(n, menu.upper())] += 1
    short = lambda k: (k[3:] if k.startswith("RT-") else k).replace("-AddFlip", "")[:18]
    lines = [f"{'Core (RT-)':<19}{'CW':>3}{'CCW':>5}"]
    for k, v in sorted(per.items(), key=lambda kv: kv[0].lower()):
        lines.append(f"{short(k):<19}{v['cw']:>3}{v['ccw']:>5}")
    gl = [f"{n[:33]}{f' x{c}' if c > 1 else ''} {m}" for (n, m), c in sorted(games.items(), key=lambda kv: kv[0][0].lower())]
    pages = "".join("\fGames" + (" (cont.)" if i else "") + ":\n" + "\n".join(gl[i:i + 9]) for i in range(0, len(gl), 9))
    tot = {m: sum(v[m] for v in per.values()) for m in ("cw", "ccw")}
    _cache["fb"] = (tot, len(per), "\n".join(lines) + pages); return _cache["fb"]

def scaler_list(checks):
    """games the scaler ini option moves into each menu's main list, one short name a line"""
    mod, mras = modsel(checks), bool(checks["mras"])
    if ("sc", mod, mras) in _cache: return _cache[("sc", mod, mras)]
    def short(g):
        n = g.get("name") or os.path.basename(g["mra"])
        return n[:-4] if n.endswith(".mra") else n
    per = {m: [short(g) for g in V.rows(mod, mras=mras, pack=True) if V.place(g, m, False) == "scaler-off"] for m in ("cw", "ccw")}
    names = {}
    for m in ("cw", "ccw"):
        for n in per[m]: names.setdefault(n, {"cw": 0, "ccw": 0})[m] += 1
    lines = [f"Games using the scaler: CW {len(per['cw'])} / CCW {len(per['ccw'])}"]
    if not names: lines.append("none")
    for n, c in sorted(names.items(), key=lambda kv: kv[0].lower()):
        k = max(c["cw"], c["ccw"])
        mark = "" if c["cw"] == c["ccw"] or not (per["cw"] and per["ccw"]) else (" (CW)" if not c["ccw"] else " (CCW)" if not c["cw"] else "")
        lines.append(n + (f" x{k}" if k > 1 else "") + mark)
    _cache[("sc", mod, mras)] = "\n".join(lines); return _cache[("sc", mod, mras)]

def mra_help():
    """Modified MRAs: our MRAs on official cores and which games use one"""
    if "mra" in _cache: return _cache["mra"]
    games = {}; tot = {"cw": 0, "ccw": 0}
    for menu in ("cw", "ccw"):
        for g in V.rows(True, pack=True):
            if not g["mra"].startswith("@own/") or g.get("modcore") or V.place(g, menu, False) not in OK: continue
            n = re.sub(r"\s*\[[^]]*\]", "", g.get("name") or os.path.basename(g["mra"])[:-4])
            n = re.sub(r"\s*\((?!Program|Twin|Less|Explicit)[^)]*\)", "", n)        # short: the sets of one game on one line
            e = games.setdefault(n, [set(), False]); tot[menu] += 1; e[0].add(menu.upper())
            e[1] |= (g.get("flip_impl") or "").startswith("rom-patch")
    lines = [f"{n[:28]}{'*' if v[1] else ''} {'/'.join(sorted(v[0], reverse=True))}" for n, v in sorted(games.items(), key=lambda kv: kv[0].lower())]
    pages = "".join("\fGames" + (" (cont.)" if i else "") + ":\n" + "\n".join(lines[i:i + 9]) for i in range(0, len(lines), 9))
    _cache["mra"] = (f"- the official cores run them\n- CW {tot['cw']} / CCW {tot['ccw']} games\n"
        "- * patches the program as it loads\n- no ROM data included" + pages)
    return _cache["mra"]

def modsel(checks):
    """rows() mode from the ticks: False, True or "nofb" (see vm.modsel)"""
    return False if not checks["modcores"] else (True if checks.get("fbflips", True) else "nofb")

def mods_state(checks):
    """the Install modified cores line: "X" all of its ticks are on, "-" some, " " none (the frame-buffer tick alone does nothing)"""
    return "X" if all(checks[k] for k in MODS) else "-" if checks["modcores"] or checks["mras"] or checks["gamefixes"] else " "

def label(item, checks, st):
    if item == "rotate": return f"Rotate this menu ({ROT_NAME[st['rot']]})"
    if item == "mods": return f"[{mods_state(checks)}] {NAMES[item]}"
    if item == "roms": return ("[X] " if checks["romcheck"] else "[ ] ") + NAMES[item]
    if item in ACTIONS: return NAMES[item]
    return ("[X] " if checks[item] else "[ ] ") + NAMES[item]

def gamefix_help(on):
    """Game fixes: what each shipped fix does, then this MiSTer's state of every game"""
    rep = V.gfix_report(on); ship = [r for r in rep if r["state"] != "not shipped"]
    groups = []
    for r in ship:
        if r.get("group", r["id"]) not in groups: groups.append(r.get("group", r["id"]))
    game = lambda r: r["games"].split(" [")[0]
    def what(r):
        if r["type"] in V.GFIX_DROP: return "left out of the TATE menus while the file is on this MiSTer"
        if r["type"] == "derive_patch": return "boots: decrypts the program ROM from your own file (made at Install; no ROM data ships with this script)"
        if r["type"] == "nvram": return "a ready-made save (English, factory settings), put in only when the game has no save yet; your own saves are never changed"
        if r["type"] == "rbf_swap": return f"a copy of the MRA that loads the {r['to_rbf']} core instead of {r['from_rbf']}"
        src = r.get("source", ""); return "a corrected MRA: " + (src.split("Fix: ", 1)[1] if "Fix: " in src else src)
    out = (f"- {len(groups)} fixes, {len(ship)} games, checked on a CRT\n"
           "- the official MRA stays as it is")
    for gname in groups:
        rs = [r for r in ship if r.get("group", r["id"]) == gname]
        title = game(rs[0]) if len(rs) == 1 else f"{game(rs[0]).split(' (')[0].split(' -')[0]} ({len(rs)} MRAs)"
        out += f"\f{title}\nProblem: {rs[0]['problem']}\nFix: {what(rs[0])}" + (f"\nChecked on a CRT: {rs[0]['crt_verified']}" if rs[0].get("crt_verified") else "")
        if rs[0].get("menus"): out += "\nOnly in the " + " and ".join(x.upper() for x in rs[0]["menus"]) + " menu until the other one is checked"
    word = {"needed": "fix used", "upstream": "fixed upstream: official file", "unknown": "official changed: copy kept",
            "blocked": "can't apply", "off": "off", "dropped": "left out of the menus", "retired": "file gone, rule retired"}
    lines = [f"{game(r)[:38]}: {word.get(r['state'], r['state'])}" for r in ship]
    for k in range(0, len(lines), 9):
        out += "\fStatus on this MiSTer" + (" (cont.)" if k else "") + ":\n" + "\n".join(lines[k:k + 9])
    return out

def describe(key, st, checks, cnt):
    """the help text of an item or button: what it does, then a fact or two ("- "); "\\f" starts a new page"""
    ch = st["state"].get("changes", {}).get("todo", 0)
    name = lambda m: checks["names"][m][1:]
    def games(m):          # what Install would give with the ticks as they are now (the main line's number)
        g = give(st, checks).get(m) if "menus" in st["state"] else None
        return g[0] if g else cnt[m]["main"]
    if key == "mods":
        ms = [m for m in ("cw", "ccw") if checks[m]] or ["cw", "ccw"]     # the menus that are ticked (both when neither is)
        on = [k for k in MODS if checks[k] and (k != "fbflips" or checks["modcores"])]
        if not on: return "Installed: none"
        short = {"fbflips": "Frame-buffer flips"}      # one line each: a help line on the turned screen is 29 characters
        return (f"Installed ({'/'.join(m.upper() for m in ms)} games):\n"
                + "\n".join(f"- {short.get(k, NAMES[k])} " + "/".join(str(cnt[m][k]) for m in ms) for k in on))
    if key == "mras": return mra_help()
    if key == "gamefixes": return gamefix_help(bool(checks["gamefixes"]))
    if key == "fbflips":
        tot, ncores, table = fb_table()
        return ("Add a flip with a frame buffer, for boards that never had one\n- 1 frame (1/60 s) behind the game\n"
                f"- CW {tot['cw']} / CCW {tot['ccw']} games, {ncores} cores"
                + ("" if checks["modcores"] else "\n- needs Modified core files") + "\f" + table)
    if key == "modcores":
        tot, table = modcore_table()
        return ("Install cores modified to allow screen rotation where they previously did not support it\n"
                f"- CW {tot['cw']} / CCW {tot['ccw']} games\n- off: the official core, or Other"
                "\fMethods used, in order:\n"
                "1. Implement or fix the original DIP settings.\n"
                "2. Connect the board's own flip circuit (used for cocktail mode) to a core setting.\n"
                "3. Use the game's own test-menu flip, but the core is modified so the setting is saved.\n"
                "4. Fix core bugs that stopped a game running on a CRT.\n"
                "5. Last resort: add a flip the board never had (marked * below)."
                "\fModified cores are added under their own names next to the official ones. No official core or MRA is replaced.\n"
                "Each change is sent to the core's developer and may or may not be accepted. When an official core supports the flip, "
                "the script switches back to it and removes the modified one.\f" + table)
    return {
        "rotate": f"Current TATE mode: {ROT_LONG[st['rot']]}",
        "cw": f"Add a {name('cw')} folder to the menu\n- {games('cw')} games",
        "ccw": f"Add a {name('ccw')} folder to the menu\n- {games('ccw')} games",
        "scaler": (f"- {cnt['cw']['scaler']} CW / {cnt['ccw']['scaler']} CCW more games\n"
                   "- 15 kHz video_mode added if needed\f" + scaler_list(checks)),
        "romcheck": "- about 20 s to check the first time",
        "roms": (scan_games(checks) if scanned(checks) is not None else "- open to scan now"),
        "romscan": "- reads only, changes nothing\n- about 20 s the first time"
                   + (f"\n- last scan {_cache['scan_at']}" if _cache.get("scan_at") and scanned(checks) is not None else ""),
        "romlist": missing_list(checks),
        "organize": "- by A-Z, year, decade, maker\n- genre, core, players, fix",
        "updates": "- run by Install\n- nothing runs at boot",
        "more": "- folder names\n- adult games\n- auto-update",
        "checkupd": "- from GitHub\n- asks before downloading\fInstalled:\n" + vline().replace(" / ", "\n"),
        "u_new": "- untested ones go to Other",
        "u_clean": "- after update_all\n- also replaced ones",
        "u_retire": "- once they gain the flip\n- the modified one is removed",
        "u_restore": "Put back deleted flip settings, saves and MiSTer.ini lines\n- never ones you changed",
        "Back": "- Install there saves these ticks",
        "Log": "- at the last Install",
        # the buttons' help: one page (Left/Right picks a button there), the details are in the window that opens
        "Install": (f"Refresh the menus: update_all changed {ch} games" if ch else "Build the ticked menus, remove unticked ones")
                   + "\n- lists every change and asks first",
        "Remove": "Take out both menus and everything Install added\n- your own files stay\n- asks first",
        "Exit": "- asks first if ticks or names changed",
    }[key]

def scan_games(checks):
    m = scanned(checks)
    return f"- missing ROMs:\n  CW {len(m['cw'])} / CCW {len(m['ccw'])} games"

def missing_list(checks):
    m = scanned(checks)
    if m is None: return "- press Scan now first"
    out = f"- CW {len(m['cw'])} / CCW {len(m['ccw'])} games"
    for menu in ("cw", "ccw"):
        for k in range(0, len(m[menu]), 9):
            out += f"\f{menu.upper()}" + (" (cont.)" if k else "") + ":\n" + "\n".join(n[:28] for n in m[menu][k:k + 9])
    return out

# ---------------------------------------------------------------- ticks
def ticks_of(checks):
    t = {k: bool(checks[k]) for k in ("cw", "ccw", "scaler", "modcores", "fbflips", "mras", "gamefixes", "romcheck", "noadult") + UKEYS}
    t.update(hide=False, boot=False)          # both gone from the menu: Install shows hidden games again, takes an old boot line out
    return {"ticks": t, "organize": list(V.ORDER) if checks["organize"] else [], "names": dict(checks["names"])}

def init_checks(st):
    """the ticks as installed (and that as the baseline Exit compares with); a first run gets the defaults"""
    s = st["state"]; sm = s["menus"]
    checks = {"cw": sm["cw"]["installed"], "ccw": sm["ccw"]["installed"],
              "scaler": sm["cw"]["scaler"] + sm["ccw"]["scaler"] > 0, "organize": s["organize"],
              "modcores": s.get("modcores", True), "fbflips": s.get("fbflips", True), "mras": s.get("mras", s.get("modcores", True)), "gamefixes": s.get("gamefixes", True), "romcheck": s.get("romcheck", False),
              "noadult": s.get("noadult", False), "names": dict(s.get("names") or V.DIRS),
              **{k: bool(s.get("update", {}).get(k)) for k in UKEYS}}
    st["saved"] = json.dumps(ticks_of(checks), sort_keys=True); st["base"] = {k: checks[k] for k in COUNTED}
    if s.get("first_run"):     # never installed: Vertical CW menu and every update job ticked, CCW not
        checks.update(cw=True, ccw=False, **{k: True for k in UKEYS})
    return checks

def pending(st, checks): return json.dumps(ticks_of(checks), sort_keys=True) != st["saved"]

def rename_pending(st, checks):
    return any(st["state"]["menus"][m]["installed"] and checks["names"][m] != st["state"]["names"][m] for m in ("cw", "ccw"))

def give(st, checks):
    """{menu: (games, scaler games) or None (off)} that Install would give with the current ticks: the installed numbers, changed by what
    the touched ticks add or take away; a menu that isn't installed: the numbers for a card with every official file"""
    sm = st["state"]["menus"]; now = tally(checks); was = tally(dict(checks, **st["base"])); out = {}
    for m in ("cw", "ccw"):
        sc = now[m]["scaler"] if checks["scaler"] else 0
        if not checks[m]: out[m] = None
        elif not sm[m]["installed"]: out[m] = (now[m]["main"], sc)
        else: out[m] = (max(0, sm[m]["games"] + now[m]["main"] - was[m]["main"]),
                        max(0, sm[m]["scaler"] + sc - (was[m]["scaler"] if st["base"]["scaler"] else 0)))
    return out

def status_line(st, checks):
    """what the ticks give, on one line (the screens other than the main one)"""
    g = give(st, checks); sc = sum(v[1] for v in g.values() if v)
    return f"CW {g['cw'][0] if g['cw'] else 'off'}  CCW {g['ccw'][0] if g['ccw'] else 'off'}  Scaler {sc or 'off'}"

def line_value(it, st, checks, g):
    """the number (or word) at the right end of a main menu line"""
    if it == "rotate": return ROT_NAME[st["rot"]]
    if it in ("cw", "ccw"): return str(g[it][0]) if g[it] else ""
    if it == "scaler" and checks["scaler"]: return str(sum(v[1] for v in g.values() if v) or "")
    return ""

# ---------------------------------------------------------------- drawing
DESC = {"key": None, "pg": 0, "n": 1}       # the help box: which text, which page, how many pages

def draw_main(scr, st, checks, focus, btn, cnt, items=ITEMS, buttons=BUTTONS, title="Vertical Menu Setup", xl=None, xd=None, warn=None):
    import fbmenu as F
    xl, xd = xl or {}, xd or {}
    W, R = scr.cols, scr.rows; tall = R > 20             # turned screen: section titles; normal (horizontal) screen: fewer rows, a thin line instead
    g = give(st, checks); main = items is ITEMS
    ch = st["state"].get("changes", {}).get("todo", 0)
    # above the buttons: a screen's own notice, else a reminder to press Install (normal screen: in the title bar)
    note = warn() if callable(warn) else warn or ""; wait = short_ = ""
    if ch and any(checks[k] for k in UKEYS): wait, short_ = f"update_all changed {ch} games", "UPDATE_ALL RAN"
    elif pending(st, checks): wait, short_ = "Changes not installed yet", "NOT INSTALLED YET"
    F.panel(scr, title, "" if tall else short_)
    y = 1.5 if tall else 1.25
    if not main: scr.text(1, y, status_line(st, checks), F.DIM); y += 1.5 if tall else 1.25
    def text_of(it): return xl[it]() if callable(xl.get(it)) else xl.get(it) or label(it, checks, st)
    for i, it in enumerate(items):
        if it in HEADS:
            if tall: scr.text(1, y, HEADS[it], F.HEAD); F.rule(scr, y + 0.5, len(HEADS[it]) + 2); y += 1
            elif i: F.rule(scr, y)
        on = focus == i; full = text_of(it); box = re.match(r"([\[(])(.)[\])] (.*)$", full)
        fg = F.SELFG if on else F.GREYED if it == "fbflips" and not checks["modcores"] else F.FG       # greyed: only counts with Modified core files
        if on: scr.box(0, y, W, y + 1, F.SEL)
        if box: F.tick_box(scr, 1, y, "*" if box.group(1) == "(" and box.group(2) == "*" else box.group(2), on)
        name = "Rotate this menu" if it == "rotate" else box.group(3) if box else full
        val = line_value(it, st, checks, g) if main else ""; end = ">" if it in OPENS else val
        scr.text(4, y, name[:W - 5 - (len(end) + 1 if end else 0)], fg)
        if end:
            if val and not on:
                for c in range(5 + len(name), W - 2 - len(end)): scr.text(c, y, ".", F.DOTS)
            scr.text(W - 1 - len(end), y, end, F.SELFG if on else F.HEAD if val else F.DIM)
        y += 1
    # what the line does: one short line, then the help text; longer than its room: pages (Left/Right on an item line, PgUp/PgDn anywhere),
    # "\f" starts a new page
    on_item = focus < len(items); key = items[focus] if on_item else buttons[btn]
    by = R - 2.25 if tall else R - 2; banner = note or (wait if tall else "")
    gap = 0.25 if tall else 0.1; bot = by - (1 if banner else 0) - (0.25 if tall else 0)
    y += gap; F.rule(scr, y); y += gap
    line = "Needs Modified core files" if key == "fbflips" and not checks["modcores"] else SHORT.get(key)
    if line: scr.text(1, y, line, F.HEAD); y += 1
    room = max(1, int(bot - y + 0.01)); lines = []
    parts = (xd[key]() if callable(xd.get(key)) else xd.get(key) or describe(key, st, checks, cnt)).split("\f")
    for i, part in enumerate(parts):
        w = F.wrap(part, W - 2)
        if i < len(parts) - 1:
            while len(w) % room: w.append("")
        lines += w
    n = max(1, -(-len(lines) // room))
    if DESC["key"] != key: DESC.update(key=key, pg=0)
    DESC["n"] = n; DESC["pg"] = min(DESC["pg"], n - 1)
    for i, l in enumerate(lines[DESC["pg"] * room:DESC["pg"] * room + room]): scr.text(1, y + i, l, F.HELP)
    if banner: scr.text(1, by - 1 - (0.1 if tall else 0), banner[:W - 2], F.YEL)
    F.draw_buttons(scr, by, buttons, btn, active=not on_item)
    t = text_of(key) if on_item else ""
    verb = ("press" if not on_item else "open" if key in OPENS else "tick" if t.startswith("[") else "pick" if t.startswith("(")
            else "turn" if key == "rotate" else "run")
    F.hint_bar(scr, [("A", verb), ("B", "exit" if main else "back")]
               + ([("<>", "choose")] if not on_item and len(buttons) > 1 else [("<>", f"help {DESC['pg'] + 1}/{n}")] if on_item and n > 1 else []))
    scr.flush()

def page_key(raw, on_item):
    """Right/Left on an item line and PgDn/PgUp anywhere page the help text, wrapping round"""
    import fbmenu as F
    if raw in F.KEY_PGDN or (on_item and raw in F.KEY_RIGHT): DESC["pg"] = (DESC["pg"] + 1) % DESC["n"]; return True
    if raw in F.KEY_PGUP or (on_item and raw in F.KEY_LEFT): DESC["pg"] = (DESC["pg"] - 1) % DESC["n"]; return True
    return False

def busy(scr, text):
    import fbmenu as F
    if isinstance(scr, Plain): print(text, flush=True); return
    W, R = scr.cols, scr.rows; r0 = R // 2 - 2
    scr.clear(F.BG); scr.box(0, r0, W, r0 + 4, F.BAR)
    scr.text(2, r0 + 1.5, text[:W - 4], F.WHITE); scr.flush()

class Plain:   # no framebuffer (or VM_PLAIN=1): the same choices as numbered text
    cols, rows = 60, 24
    def close(self, goodbye=None): pass

BYE = "Back to the Scripts menu..."      # left on the screen at Exit, while back_to_menu() presses the key the MiSTer waits for

def launcher():
    """the pid of the MiSTer's script wrapper (/tmp/script, run by agetty on tty2), when the Scripts menu started us, else None"""
    try:
        sh = int(open(f"/proc/{os.getppid()}/stat").read().rsplit(")", 1)[1].split()[1])      # vertical_menus.sh's parent
        return sh if b"/tmp/script" in open(f"/proc/{sh}/cmdline", "rb").read() else None
    except (OSError, ValueError, IndexError):
        return None

def back_to_menu(wrapper):
    """After a script ends, the MiSTer's wrapper prints "Press any key to continue" on the Linux console, which can't turn,
    and the main program waits for a key before it shows the Scripts menu again (Main_MiSTer menu.cpp, MENU_SCRIPTS_FB2).
    A detached helper presses that key: it makes a uinput keyboard (the main program opens new input devices by itself),
    waits for the wrapper to end and for the main program to see that, then sends F13 down/up (an upstroke of any key
    ends the wait; F13 means nothing in the menus) and removes the keyboard."""
    try:
        if os.fork(): return        # the menu goes on to exit at once
    except OSError:
        return
    try:
        os.setsid(); import signal; signal.signal(signal.SIGHUP, signal.SIG_IGN)
        if os.fork(): os._exit(0)
        import fcntl, struct
        fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(fd, 0x40045564, 1)                       # UI_SET_EVBIT EV_KEY
        for k in range(1, 256): fcntl.ioctl(fd, 0x40045565, k)     # UI_SET_KEYBIT: a full keyboard, so it is taken as one
        os.write(fd, struct.pack("80s4HI256i", b"vertical_menus exit", 3, 0x1d6b, 0x0104, 1, 0, *([0] * 256)))
        fcntl.ioctl(fd, 0x5501)                              # UI_DEV_CREATE
        for _ in range(300):                                 # the wrapper ends right after us (30 s at most)
            if not os.path.exists(f"/proc/{wrapper}"): break
            time.sleep(0.1)
        time.sleep(1.5)                                      # the main program picks up the keyboard and sees the wrapper gone
        def ev(t, c, v):
            n = time.time(); os.write(fd, struct.pack("llHHi", int(n), int(n % 1 * 1e6), t, c, v))
        for v in (1, 0): ev(1, 183, v); ev(0, 0, 0); time.sleep(0.1)        # KEY_F13
        time.sleep(0.5); fcntl.ioctl(fd, 0x5502); os.close(fd)               # UI_DEV_DESTROY
    finally:
        os._exit(0)

def ask(scr, title, body, buttons):
    if isinstance(scr, Plain):
        print(f"\n== {title} ==\n{body}")
        if len(buttons) == 1: input(f"[{buttons[0]}] "); return 0
        a = input(" / ".join(f"{i + 1}={b}" for i, b in enumerate(buttons)) + ": ").strip()
        return int(a) - 1 if a.isdigit() and 0 < int(a) <= len(buttons) else None
    import fbmenu as F; return F.dialog(scr, title, body, buttons)

def open_screen(rot):
    if os.environ.get("VM_PLAIN") or not os.path.exists("/dev/fb0"): return Plain()
    try:
        import fbmenu; return fbmenu.FBScreen(rot)
    except Exception: return Plain()

# ---------------------------------------------------------------- actions
def do_install(scr, checks, st):
    """True once installed (False: nothing to do, or cancelled)"""
    sm = st["state"]["menus"]
    if not (checks["cw"] or checks["ccw"] or sm["cw"]["installed"] or sm["ccw"]["installed"]):
        ask(scr, "Install", "Tick the Vertical CW or CCW menu first.", ["OK"]); return False
    t = ticks_of(checks)
    busy(scr, "Working out the changes...")
    preview = vm("apply", "--dry-run", ticks=t).replace("[dry run] ", "")
    if ask(scr, "Install", "This will:\n" + (preview or "change nothing") + INSTALL_TEXT + "\n\nGo ahead?", ["Install", "Cancel"]) != 0: return False
    gone = [m for m in ("cw", "ccw") if sm[m]["installed"] and not checks[m]]; new = [m for m in ("cw", "ccw") if checks[m]]
    opts = []
    for q, menus in ((ask_settings, gone), (ask_back, new)):
        o = q(scr, menus) if menus else []
        if o is None: return False
        opts += o
    s = V.settings(); s.update(t); V.save_settings(s)          # saved only once confirmed
    busy(scr, "Installing...")
    ask(scr, "Done", vm("apply", *opts) or "Nothing to change.", ["OK"])
    return True

def ask_settings(scr, menus):
    """our .CFG and .nvm files that changed since Install, when these menus go: [] = keep them, ["--delete-cfg"] = delete them too,
    None = back. The unchanged ones hold only our flip and go without a question"""
    c = json.loads(vm("cfgcheck")); n = sum(c[m]["changed"] for m in menus)
    if not n: return []
    r = ask(scr, "Your settings", (f"{n} settings and save files of the TATE games changed since Install" if n > 1 else "1 settings or save file of the TATE games changed since Install")
            + " (options you set, or saves from playing)."
            + "\n\nKeep: they stay on the card and are used again if you reinstall.\n\nDelete: they go too. A backup is kept, and the next Install "
              "can put them back.", ["Keep", "Delete"])
    return None if r is None else ["--delete-cfg"] if r == 1 else []

def ask_back(scr, menus):
    """changed settings deleted by an earlier Remove: ["--cfg-back"] = put them back, [] = start fresh, None = back"""
    c = json.loads(vm("cfgcheck")); n = sum(c[m]["back"] for m in menus)
    if not n: return []
    r = ask(scr, "Your settings", f"An earlier Remove deleted {n} settings file{'s' if n > 1 else ''} (.CFG) you had changed. The backup is still here."
            "\n\nFresh: start with the normal settings.\n\nPut back: use your changed settings again.", ["Fresh", "Put back"])
    return None if r is None else ["--cfg-back"] if r == 1 else []

INSTALL_TEXT = ("\n\nIt also writes flip settings (.CFG, some .nvm) for the TATE copies only. Games that can't turn go to Other, sorted by reason.\n\n"
                "Never changes:\n- official games and cores\n- ROMs and your saves\n- button maps\n- your MiSTer.ini lines\n\n"
                "Run it again after update_all to refresh the menus.")

REMOVE_TEXT = ("Deletes:\n- both menu folders\n- the TATE copies and RT- cores\n- .CFG and .nvm files Install made\n  (a backup is kept)\n- the script's MiSTer.ini lines\n"
               "Asks before deleting settings and saves that changed since.\n\n"
               "Stays:\n- official games and cores\n- ROMs and your own files\n- your MiSTer.ini lines\n- saved DIPs, button maps\n"
               "- this script, its cores, log and backups\n\nGames an older version hid show again.")

def show_log(scr):
    try: lines = open(V.ULOG, encoding="utf-8", errors="replace").read().splitlines()[-12:]
    except OSError: lines = []
    ask(scr, "update.log", LF_.join(l[5:] for l in lines) or "Nothing logged yet: the update jobs have not changed anything.", ["OK"])

def vline(v=None):
    v = v or V.versions()
    return f"Script {v.get('script') or '?'} / Games {v.get('data') or '?'} / Cores {v.get('cores') or 'none yet'}"

def data_note(u):
    n = [f"{u[k]} {w}" for k, w in (("new_games", "new"), ("changed_games", "changed"), ("removed_games", "removed")) if u.get(k)]
    return f"Game data updated to {u['version']}" + (": " + ", ".join(n) + " games" if n else "") + ". Press Install to apply."

def check_updates(scr):
    """Check for updates (also what Auto-update at start does, without asking). True = the script changed: restart"""
    busy(scr, "Checking GitHub...")
    try: r = json.loads(vm("checkupdate"))
    except ValueError: r = {"ok": False, "why": "offline"}
    if not r.get("ok"):
        msg = {"norelease": "Nothing is published on GitHub yet. Try again later."}.get(
            r.get("why"), "Could not reach GitHub. Check the MiSTer's network connection and try again.")
        ask(scr, "Check for updates", msg, ["OK"]); return False
    have, lt = r["have"], r["latest"]
    if not (r["script"] or r["data"]):
        msg = "Up to date.\n\n" + vline(have).replace(" / ", "\n")
        if r.get("data_blocked"): msg += f"\n\nGame data {lt['data']['version']} needs script {lt['data']['min_script']}."
        if r.get("cores"): msg += f"\n\nA newer cores pack ({lt['cores']['version']}) is downloaded at Install when a menu needs it."
        ask(scr, "Check for updates", msg, ["OK"]); return False
    body = []
    if r["script"]: body.append(f"Script: {have['script']} installed, {lt['script']['version']} available."
                                + (f" {lt['script']['notes']}" if lt["script"].get("notes") else ""))
    if r["data"]:
        d = lt["data"]; n = [f"{d[k]} {w}" for k, w in (("new_games", "new"), ("changed_games", "changed"), ("removed_games", "removed")) if d.get(k)]
        body.append(f"Game data: {have['data'] or 'none'} installed, {d['version']} available" + (": " + ", ".join(n) + " games." if n else "."))
    if ask(scr, "Check for updates", "\n".join(body) + "\n\nDownload now?", ["Yes", "No"]) != 0: return False
    done = []
    for part in ("script", "data") if r["script"] else ("data",):
        if part == "data" and not r["data"]: continue
        busy(scr, "Downloading the " + ("script..." if part == "script" else "game data..."))
        try: u = json.loads(vm("update", part))
        except ValueError as e: u = {"ok": False, "error": str(e)}
        if not u.get("ok"):
            ask(scr, "Check for updates", f"The {part} update failed; nothing was changed.\n" + str(u.get("error", "")), ["OK"]); break
        done.append(u)
    for u in done:
        if u["part"] == "data": ask(scr, "Check for updates", data_note(u), ["OK"])
    if any(u["part"] == "script" for u in done):
        ask(scr, "Check for updates", f"The script restarts now with {lt['script']['version']}.", ["OK"]); return True
    return False

def auto_update(scr):
    """at start, a few seconds at most: the script (restart) or the game data; offline or failed: start as before"""
    if not V.settings().get("auto_update", True): return None
    busy(scr, "Checking for updates...")
    try: u = json.loads(vm("autoupdate"))
    except ValueError: return None
    if u.get("restart"):
        busy(scr, f"Updated to {u['version']}. Restarting..."); return "restart"
    if u.get("ok") and u.get("part") == "data": return data_note(u)
    return None

LF_ = chr(10)

def load_state(st):
    st["state"] = json.loads(vm("state"))

def installed_now(st, checks):
    """after an Install: the ticks are what is installed"""
    load_state(st); st["saved"] = json.dumps(ticks_of(checks), sort_keys=True); st["base"] = {k: checks[k] for k in COUNTED}

# ---------------------------------------------------------------- list screens (framebuffer)
def list_screen(scr, st, checks, cnt, items, buttons, title, act, xl=None, xd=None, warn=None):
    """a list like the main menu; act(item, button) returns None to stay, anything else to leave with it"""
    import fbmenu as F
    focus, btn, n = 0, 0, len(items)
    while True:
        if not F.pending(): draw_main(scr, st, checks, focus, btn, cnt, items=items, buttons=buttons, title=title, xl=xl, xd=xd, warn=warn)
        raw = F.read_key()          # keys already waiting are handled first, the picture follows once none is (no lag behind the keys)
        if raw in F.KEY_UP: focus = (focus - 1) % (n + 1); DESC["pg"] = 0; continue
        if raw in F.KEY_DOWN + (b"\t",): focus = (focus + 1) % (n + 1); DESC["pg"] = 0; continue
        if raw in F.KEY_LEFT and focus == n: btn = (btn - 1) % len(buttons); continue
        if raw in F.KEY_RIGHT and focus == n: btn = (btn + 1) % len(buttons); continue
        if raw in F.KEY_BACK: return None
        if focus < n and raw in F.KEY_LEFT and DESC["pg"] == 0: return None      # Left goes back (on a later help page: the page before)
        if focus < n and raw in F.KEY_RIGHT and items[focus] in OPENS: raw = b"\r"  # Right opens, like A
        if page_key(raw, focus < n): continue
        if raw not in F.KEY_OK: continue
        r = act(items[focus] if focus < n else None, None if focus < n else buttons[btn])
        if r is not None: return r

def mods_screen(scr, st, checks, cnt):
    """the Install modified cores screen: what the script may change; Install on the main menu applies the ticks"""
    def act(it, b):
        if b: return True
        if it != "fbflips" or checks["modcores"]: checks[it] = not checks[it]      # greyed out while Modified core files is off
    list_screen(scr, st, checks, cnt, MODS, ["Back"], "Install modified cores", act, xd={"Back": "- Install there applies these ticks"})

def roms_screen(scr, st, checks, cnt):
    """the Only games with ROMs screen: the tick, Scan now (the count shows above the buttons), the list"""
    def act(it, b):
        if b: return True
        if it == "romcheck":
            checks[it] = not checks[it]
            if checks[it] and scanned(checks) is None: scan_roms(scr, checks)
        elif it == "romscan": scan_roms(scr, checks, fresh=True)
        elif it == "romlist":
            if scanned(checks) is None: scan_roms(scr, checks)
    list_screen(scr, st, checks, cnt, ROMS, ["Back"], "Only games with ROMs", act, warn=lambda: scan_line(checks),
                xd={"Back": "- Install there applies the tick"})

def update_screen(scr, st, checks, cnt):
    """the Update handling screen: its own ticks, Back returns (Install on the main menu saves them)"""
    def act(it, b):
        if it: checks[it] = not checks[it]; return None
        if b == "Back": return True
        show_log(scr)
    list_screen(scr, st, checks, cnt, UITEMS, UBUTTONS, "Update handling", act)

def name_help(st, menu):
    inst = st["state"]["menus"][menu]["installed"]
    return (f"- default {V.DIRS[menu]}"
            + (f"\n- Install renames {st['state']['names'][menu]}" if inst else ""))

def set_name(scr, checks, menu, raw):
    n = raw.strip().rstrip(". ")
    if not n.startswith("_"): n = "_" + n
    other = checks["names"]["ccw" if menu == "cw" else "cw"]
    bad = "Type a name first." if len(n) < 2 else V.name_problem(menu, n, other)
    if not bad and os.path.isdir(os.path.join(V.ROOT, n)) and n not in (V.DIRS[menu], checks["names"][menu]) \
            and n != V.load_manifest().get("dirs", {}).get(menu):
        bad = f"{n} is already a folder on this MiSTer. Pick another name."
    if bad: ask(scr, "Folder name", bad, ["OK"]); return False
    checks["names"][menu] = n; return True

def more_screen(scr, st, checks, cnt):
    adult = tally(dict(checks, noadult=False))
    xl = {"name_cw": lambda: f"CW: {checks['names']['cw']}", "name_ccw": lambda: f"CCW: {checks['names']['ccw']}",
          "names_reset": "Reset folder names", "apply": "Re-run Install now",
          "noadult": lambda: ("[X] " if checks["noadult"] else "[ ] ") + "Hide adult games",
          "autoupd": lambda: ("[X] " if V.settings().get("auto_update", True) else "[ ] ") + "Auto-update at start"}
    xd = {"name_cw": lambda: name_help(st, "cw"), "name_ccw": lambda: name_help(st, "ccw"),
          "autoupd": lambda: "- off: only Check for updates\n- saved at once\f" + vline().replace(" / ", "\n"),
          "noadult": lambda: (f"- {adult['cw']['adult']} CW / {adult['ccw']['adult']} CCW games\n"
                              "- from catver.ini, Arcade Organizer data and the MRAs"),
          "names_reset": f"- CW {V.DIRS['cw']}\n- CCW {V.DIRS['ccw']}",
          "apply": lambda: "- asks first" + ("\n- renames the installed folders" if rename_pending(st, checks) else ""),
          "Back": "- Install there saves these settings"}
    warn = lambda: ("Run Install to rename folders" if rename_pending(st, checks) else
                    "Run Install to apply Hide adult games" if checks["noadult"] != st["state"].get("noadult", False)
                    else "")
    def act(it, b):
        if b == "Back": return True
        if it == "apply":
            if do_install(scr, checks, st): installed_now(st, checks)
            return None
        if it == "names_reset": checks["names"] = dict(V.DIRS); return None
        if it == "noadult": checks["noadult"] = not checks["noadult"]; return None
        if it == "autoupd":
            s = V.settings(); s["auto_update"] = not s.get("auto_update", True); V.save_settings(s); return None
        name_screen(scr, st, checks, cnt, "cw" if it == "name_cw" else "ccw")
    list_screen(scr, st, checks, cnt, MITEMS, ["Back"], "More settings", act, xl, xd, warn)

def name_screen(scr, st, checks, cnt, menu):
    ps = PRESETS[menu]; items = [f"p{i}" for i in range(len(ps))] + ["custom"]
    xl = {"custom": lambda: "( ) Custom" if checks["names"][menu] in ps else f"(*) {checks['names'][menu]}"}
    xd = {"custom": f"Type your own name\n- arrows pick a letter, A adds it\n- starts with _, up to {V.NAME_MAX} characters",
          "Back": "- the name stays as it is"}
    for i, p in enumerate(ps):
        xl[f"p{i}"] = (lambda p=p: ("(*) " if checks["names"][menu] == p else "( ) ") + p)
        xd[f"p{i}"] = f"Name the {menu.upper()} folder {p}" + (" (default)" if not i else "")
    def act(it, b):
        if b == "Back": return True
        if it == "custom": return True if name_editor(scr, checks, menu) else None
        return True if set_name(scr, checks, menu, ps[int(it[1:])]) else None
    list_screen(scr, st, checks, cnt, items, ["Back"], f"{menu.upper()} folder name", act, xl, xd)

def name_editor(scr, checks, menu):
    """on-screen letters for a joystick (arrows move, A adds); a keyboard types straight in"""
    import fbmenu as F
    name = checks["names"][menu][1:]
    W, R = scr.cols, scr.rows; per = (W - 4) // 2; rows = []
    for i in range(0, len(NAME_CHARS), per):
        rows.append([{"ch": ch, "c": 3 + j * 2} for j, ch in enumerate(NAME_CHARS[i:i + per])])
    words = ["Space", "Del", "OK", "Cancel"]; total = sum(len(w) + 2 for w in words) + len(words) - 1
    c0 = max(2, (W - total) // 2); last = []
    for w in words: last.append({"word": w, "c": c0}); c0 += len(w) + 3
    rows.append(last); r = c = 0
    def add(ch):
        nonlocal name
        if len(name) + 1 < V.NAME_MAX and not V.NAME_BAD.search(ch): name += ch
    while True:
        F.panel(scr, f"{menu.upper()} folder name")
        shown = ("_" + name)[-(W - 6):]
        scr.text(2, 2, " " + shown, F.SELFG, F.FG); scr.text(3 + len(shown), 2, " ", F.FG, F.SEL)
        cn = f"{len(name) + 1}/{V.NAME_MAX}"; scr.text(W - 2 - len(cn), 3, cn, F.DIM)
        g0 = 4
        for ri, row in enumerate(rows):
            y = g0 + ri + (1 if ri == len(rows) - 1 else 0)
            for ci, e in enumerate(row):
                on = ri == r and ci == c
                if "ch" in e: scr.text(e["c"], y, e["ch"], F.SELFG if on else F.FG, F.SEL if on else None)
                else:
                    l = f"<{e['word']}>"; scr.text(e["c"], y, l, F.SELFG if on else F.FG, F.SEL if on else None)
        h0 = g0 + len(rows) + 2
        for i, l in enumerate(F.wrap("Arrows pick, A adds. A keyboard can type; Backspace deletes. " + NAME_RULES, W - 3)[:max(0, R - 1 - h0)]):
            scr.text(2, h0 + i, l, F.DIM)
        scr.flush()
        k = F.read_key()
        if k in (b"\x7f", b"\x08"): name = name[:-1]; continue
        if k == b"\x1b": return False
        if len(k) == 1 and 32 <= k[0] < 127 and k not in (b"\r", b"\n"):     # typed on a keyboard
            ch = k.decode()
            if ch in NAME_CHARS or ch == " ": add(ch)
            continue
        if k in (b"\x1b[A", b"\x1b[B"):
            x = rows[r][c]["c"]; r = (r + (-1 if k == b"\x1b[A" else 1)) % len(rows)
            c = min(range(len(rows[r])), key=lambda i: abs(rows[r][i]["c"] - x)); continue
        if k == b"\x1b[D": c = (c - 1) % len(rows[r]); continue
        if k in (b"\x1b[C", b"\t"): c = (c + 1) % len(rows[r]); continue
        if k not in (b"\r", b"\n"): continue
        e = rows[r][c]
        if "ch" in e: add(e["ch"]); continue
        if e["word"] == "Space": add(" ")
        elif e["word"] == "Del": name = name[:-1]
        elif e["word"] == "Cancel": return False
        elif set_name(scr, checks, menu, name): return True

def confirm_exit(scr, st, checks):
    """Exit with changes not installed: "Save changes?" Yes = Install, No = leave, Back = stay. True = leave"""
    if not pending(st, checks): return True
    r = ask(scr, "Exit", "Save changes?\n\nYes: install them (shows the changes and asks first).\nNo: leave without changing anything.", ["Yes", "No"])
    if r == 0: return do_install(scr, checks, st)
    return r == 1

def restart(scr):
    scr.close(); os.execv(sys.executable, [sys.executable, os.path.join(HERE, "ui.py")] + sys.argv[1:])

# ---------------------------------------------------------------- plain text (no framebuffer)
def plain_list(title, items, checks, st, extra):
    print(f"\n== {title} ==")
    for i, it in enumerate(items): print(f" {i}  {label(it, checks, st) if not it.startswith('name_') else it}")
    print(extra)
    return input("Choice: ").strip().lower()

def plain_more(scr, st, checks):
    while True:
        au = "on" if V.settings().get("auto_update", True) else "off"
        print(f"\n== More settings ==\n 1  CW folder: {checks['names']['cw']}\n 2  CCW folder: {checks['names']['ccw']}\n 3  Reset folder names\n 4  Auto-update at start: {au}\n 5  Hide adult games: {'on' if checks['noadult'] else 'off'} (Install applies it)\n b  Back\n{vline()}")
        if rename_pending(st, checks): print("Run Install to rename folders")
        k = input("Choice: ").strip().lower()
        if k in ("1", "2"):
            menu = "cw" if k == "1" else "ccw"
            set_name(scr, checks, menu, input(f"New {menu.upper()} folder name ({NAME_RULES}): "))
        elif k == "3": checks["names"] = dict(V.DIRS)
        elif k == "4": s = V.settings(); s["auto_update"] = au == "off"; V.save_settings(s)
        elif k == "5": checks["noadult"] = not checks["noadult"]
        elif k in ("b", "x", ""): return

# ---------------------------------------------------------------- main
def main():
    s = V.settings(); scr = open_screen(s["menu_rot"])
    note = auto_update(scr)
    if note == "restart": restart(scr)
    st = {"rot": s["menu_rot"]}; load_state(st)
    checks = init_checks(st); st["checks"] = checks
    cnt = lambda: tally(checks); focus, btn = 0, 0     # "Rotate this menu" starts highlighted
    vm("started")       # the menu came up: a script update needs no rollback
    try:
        if note: ask(scr, "Game data", note, ["OK"])
        o = st["state"].get("other_tool")
        if o:      # another TATE tool flips the original games: say so once at the start (Install's list repeats it)
            ask(scr, "Warning", V.OTHER_WARN + (f"\n\n{o['games']} TATE games share its settings files." if o["games"] else ""), ["OK"])
        while True:
            if isinstance(scr, Plain):
                print("\n" + status_line(st, checks))
                if pending(st, checks): print("Changes not installed yet")
                k = plain_list("Vertical Menu Setup", ITEMS, checks, st, " i  Install   r  Remove   x  Exit")
                if k.isdigit() and int(k) < len(ITEMS): focus = int(k)
                elif k in ("i", "r", "x"): focus, btn = len(ITEMS), "irx".index(k)
                else: continue
            else:
                import fbmenu as F
                if not F.pending(): draw_main(scr, st, checks, focus, btn, cnt())
                raw = F.read_key()
                if focus < len(ITEMS) and raw in F.KEY_RIGHT and ITEMS[focus] in OPENS: raw = b"\r"     # Right opens a screen, like A
                elif page_key(raw, focus < len(ITEMS)): continue
                if raw in F.KEY_UP: focus = (focus - 1) % (len(ITEMS) + 1); DESC["pg"] = 0; continue
                if raw in F.KEY_DOWN + (b"\t",): focus = (focus + 1) % (len(ITEMS) + 1); DESC["pg"] = 0; continue
                if raw in F.KEY_LEFT and focus == len(ITEMS): btn = (btn - 1) % len(BUTTONS); continue
                if raw in F.KEY_RIGHT and focus == len(ITEMS): btn = (btn + 1) % len(BUTTONS); continue
                if raw in (b"r", b"R"): focus = 0; raw = b"\r"
                if raw in F.KEY_BACK:
                    if confirm_exit(scr, st, checks): break
                    load_state(st); continue
                if raw not in F.KEY_OK: continue
            it = ITEMS[focus] if focus < len(ITEMS) else None
            if it == "rotate":
                s = V.settings(); s["menu_rot"] = st["rot"] = ROT_NEXT.get(st["rot"], "cw"); V.save_settings(s)
                scr.close(); scr = open_screen(st["rot"])
            elif it == "mods":
                if isinstance(scr, Plain):
                    while True:
                        k = plain_list("Install modified cores", MODS, checks, st, " b  Back")
                        if k.isdigit() and int(k) < len(MODS): checks[MODS[int(k)]] = not checks[MODS[int(k)]]
                        elif k in ("b", "x", ""): break
                else: mods_screen(scr, st, checks, cnt())
            elif it == "roms":
                if isinstance(scr, Plain):
                    while True:
                        print(scan_line(checks))
                        k = plain_list("Only games with ROMs", ["romcheck"], checks, st, " s  Scan now   l  List   b  Back")
                        if k == "0": checks["romcheck"] = not checks["romcheck"]
                        elif k in ("s", "l"):
                            scan_roms(scr, checks, fresh=k == "s")
                            if k == "l": print(missing_list(checks).replace("\f", "\n"))
                        elif k in ("b", "x", ""): break
                else: roms_screen(scr, st, checks, cnt())
            elif it == "updates":
                if isinstance(scr, Plain):
                    while True:
                        k = plain_list("Update handling", UITEMS, checks, st, " b  Back   l  Log")
                        if k.isdigit() and int(k) < len(UITEMS): checks[UITEMS[int(k)]] = not checks[UITEMS[int(k)]]
                        elif k == "l": show_log(scr)
                        elif k in ("b", "x", ""): break
                else: update_screen(scr, st, checks, cnt())
            elif it == "more":
                if isinstance(scr, Plain): plain_more(scr, st, checks)
                else: more_screen(scr, st, checks, cnt())
            elif it == "checkupd":
                if check_updates(scr): restart(scr)
            elif it:
                checks[it] = not checks[it]
            elif BUTTONS[btn] == "Exit":
                if confirm_exit(scr, st, checks): break
                load_state(st)
            elif BUTTONS[btn] == "Install":
                if do_install(scr, checks, st):
                    installed_now(st, checks)
            elif BUTTONS[btn] == "Remove":
                opts = ask_settings(scr, ("cw", "ccw")) if ask(scr, "Remove", REMOVE_TEXT, ["Remove", "Cancel"]) == 0 else None
                if opts is not None:
                    busy(scr, "Removing..."); out = vm("revert", *opts)
                    load_state(st); checks.clear(); checks.update(init_checks(st))
                    ask(scr, "Removed", out or "Nothing was installed.", ["OK"])
    finally:
        w = None if isinstance(scr, Plain) else launcher()
        scr.close(BYE if w else None)
        if w: back_to_menu(w)

if __name__ == "__main__":
    main()
