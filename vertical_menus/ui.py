#!/usr/bin/env python3
"""Menu for rt-tate-setup.sh: a list of tick boxes in sections, what the highlighted line does under it,
Install / Remove / Exit buttons and a line of key hints (the "Night" style).
Drawn on the framebuffer, rotated as chosen with "Rotate this menu" (kept in settings.json);
falls back to plain console text without a framebuffer (or with VM_PLAIN=1).
Layout and wording were tried out first in a browser prototype of this menu."""
import threading
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vm as V

def vm(*a, ticks=None):
    env = dict(os.environ)
    if ticks is not None: env["VM_TICKS"] = json.dumps(ticks)
    r = subprocess.run([sys.executable, os.path.join(HERE, "vm.py"), *a], capture_output=True, text=True, env=env)
    return (r.stdout + r.stderr).strip()

def vm_live(scr, title, *a, ticks=None):
    """vm.py with the progress screen: its "\x01P done total step" lines move the bar (never backwards), "\x01L" (the checklist)
    and "\x01I key" (the current line) draw the checklist (2026-12-16), the rest is its report. A reader thread, so the
    elapsed time still moves during a long quiet step"""
    import threading, queue
    env = dict(os.environ, VM_PROGRESS="1", PYTHONUNBUFFERED="1")
    if ticks is not None: env["VM_TICKS"] = json.dumps(ticks)
    working(True)       # until the next question: a second copy started meanwhile leaves this one alone (U2)
    busy(scr, title, 0, 1, step="Starting")
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "vm.py"), *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=env, bufsize=1)
    q = queue.Queue()
    def reader():
        for line in p.stdout: q.put(line)
        q.put(None)
    threading.Thread(target=reader, daemon=True).start()
    out = []; st = {"f": 0.0, "step": "Starting", "items": None, "cur": -1, "probs": 0, "t0": time.monotonic(), "log": [], "spin": 0, "done": False}
    drawn = 0.0
    while True:
        try: line = q.get(timeout=1)
        except queue.Empty: line = ""
        if line is None: break
        if line.startswith("\x01P "):
            f = line.rstrip("\n").split(" ", 3) + [""]
            try: st["f"] = max(st["f"], min(1.0, int(f[1]) / max(1, int(f[2]))))
            except ValueError: continue
            st["step"] = f[3]
            if f[3] == "Done" and st["items"]: st["cur"] = len(st["items"]); st["done"] = True      # every line ticked off before the Done window
        elif line.startswith("\x01L "):
            try: st["items"] = json.loads(line[3:]) or None; st["cur"] = -1; st["f"] = 0.0     # a new checklist (Install after a game data download): its own bar
            except ValueError: pass
        elif line.startswith("\x01I "):
            keys = [k for k, _ in st["items"] or []]; k = line[3:].strip()
            if k in keys:
                i = keys.index(k)
                for j in range(max(0, st["cur"]), i): st["log"].append(("ok", st["items"][j][1]))       # the lines it finished
                st["cur"] = max(st["cur"], i)
        elif line.startswith("\x01G "):
            g = line[3:].rstrip("\n").split(" ", 1) + [""]; st["log"] = (st["log"] + [(g[0], g[1])])[-40:]
        elif line:
            out.append(line)
            if ERR.search(line): st["probs"] += 1
        if not q.empty() and time.time() - drawn < 0.2: continue      # lines waiting: draw at most 5 times a second
        drawn = time.time(); st["spin"] += 1
        if st["items"]: meters(scr, title, st)
        else: busy(scr, title, st["f"], 1, step=st["step"])
    p.wait(); _last_rc[0] = p.returncode
    if st["items"] and p.returncode == 0 and not isinstance(scr, Plain): st["cur"] = len(st["items"]); st["done"] = True; st["f"] = 1.0; meters(scr, title, st)
    flush_keys()        # keys pressed while it ran: dropped, not acted on in the next window
    return "".join(out).strip()

_plain_item = [None]
def checklist(scr, title, st):
    """the Install / Remove screen: title and elapsed time, the bar and percentage, then the steps: [X] done (green),
    [>] now (white, what it is doing under it), [ ] to come (grey); a yellow problem count; "Don't turn off the MiSTer" """
    import fbmenu as F
    items, cur, pct = st["items"], st["cur"], f"{int(100 * st['f'])}%"
    if isinstance(scr, Plain):
        if 0 <= cur < len(items) and cur != _plain_item[0]: _plain_item[0] = cur; print(f"  [{pct:>4}] {items[cur][1]}", flush=True)
        return
    W, R = scr.cols, scr.rows; GREEN = 0x55FF55
    F.panel(scr, title, V.mmss(time.monotonic() - st["t0"]), F.WHITE)
    scr.box(1, 2, W - 6, 3, F.BAR); scr.box(1, 2, 1 + int((W - 7) * st["f"]), 3, F.WHITE)
    scr.text(W - 5, 2, f"{pct:>4}", F.YEL)
    sub = re.sub(r"^(CW|CCW): (installing |linking files, )?", "", st["step"] or "")
    sub = sub[:1].upper() + sub[1:]
    lines = []
    for i, (_, label) in enumerate(items):
        if i < cur: lines.append(("[X] " + label, GREEN))
        elif i == cur:
            lines.append(("[>] " + label, F.WHITE))
            if sub and sub != "Done": lines += [("    " + l, F.HEAD) for l in F.wrap(sub, W - 6)[:2]]
        else: lines.append(("[ ] " + label, F.GREYED))
    top, bottom = 4, R - 3          # the problem count and the notice below the list
    room = bottom - top
    first = 0
    if len(lines) > room:           # a short screen: keep the current line (and the one under it) in view
        at = next((j for j, (t, _) in enumerate(lines) if t.startswith("[>]")), 0)
        first = max(0, min(at - 1, len(lines) - room))
    for j, (t, c) in enumerate(lines[first:first + room]): scr.text(1, top + j, t[:W - 2], c)
    if st["probs"]: scr.text(1, R - 2, f"{st['probs']} problem{'s' if st['probs'] > 1 else ''} so far"[:W - 2], F.YEL)
    scr.text(1, R - 1, "Don't turn off the MiSTer"[:W - 2], F.DIM)
    scr.flush()

METER = {"cores": "CORES", "other": "CHECK", "build": "", "cfg": "CFG", "clean": "CLEAN", "ini": "INI", "org": "ORG", "rm": "-",
         "sam": "SAM", "auth": "AUTH", "seen": "LIST", "script": "SCRIPT", "dl": "GET", "sha": "CHECK", "unpack": "UNPACK"}
LOGCOL = {"add": (0x55FF55, "+ "), "old": (0xA8A8A8, "- "), "del": (0xFF5555, "- "), "org": (0x00A800, "+ "), "core": (0x55FF55, "\u221a "),
          "ok": (0x55FF55, "\u221a ")}
def meter_of(key):
    """the meter a checklist line counts on: build:cw -> CW, rm:ccw -> -CCW, cores:cw (modified cores) -> MODS, cfg:cw -> CFG"""
    k, _, menu = key.partition(":")
    if k == "cores" and menu: return "MODS"
    if k == "build": return menu.upper()
    return METER.get(k, k.upper()[:6]) + (menu.upper() if k == "rm" else "")

def meters(scr, title, st):
    """the Install / Remove / Updating screen (2026-12-16; prototype mock D + C): a meter per job (green with a tick when done,
    red for a menu being removed, the current one light blue with a spinner), what it is doing now, TOTAL, a rule, then a live
    log of the games and files as they go; a yellow problem count; "Don't turn off the MiSTer" """
    import fbmenu as F
    items, cur = st["items"], st["cur"]
    if isinstance(scr, Plain): return checklist(scr, title, st)
    W, R = scr.cols, scr.rows; GREEN, GREY, RED = 0x55FF55, 0x606060, 0xFF5555
    F.panel(scr, "\u2550 " + title.upper() + " \u2550", V.mmss(time.monotonic() - st["t0"]), F.WHITE)
    names = list(dict.fromkeys(meter_of(k) for k, _ in items))
    cnt = re.search(r"([\d,.]+) (?:/|of) ([\d,.]+)( MB)?$", st["step"] or "")
    try: part = min(1.0, float(cnt.group(1).replace(",", "")) / max(1e-9, float(cnt.group(2).replace(",", "")))) if cnt else None
    except ValueError: part = None
    bw = W - 13; r = 2
    def meter(r, name, fr, active, fin):
        if active: scr.text(0, r, "|/-\\"[st["spin"] % 4], F.HEAD)
        rm = name.startswith("-")
        scr.text(1, r, name[:6], GREEN if fin else RED if rm else F.WHITE if active or name == "TOTAL" else GREY)
        scr.box(7, r + .2, 7 + bw, r + .8, 0x303030)
        if fr is not None and fr > 0: scr.box(7, r + .2, 7 + int(bw * min(1, fr) + .5), r + .8, 0x00A800 if fin else RED if rm else F.METER if active else F.WHITE)
        elif fr is None and active:            # no count for this job: a block that moves along the meter
            p = st["spin"] % max(1, bw - 2); scr.box(7 + p, r + .2, 7 + p + 3, r + .8, F.METER)
        scr.text(W - 5, r, "   \u221a" if fin else f"{int(100 * fr):>3}%" if fr is not None else "", GREEN if fin else F.WHITE if active else GREY)
    for nm in names:
        idx = [i for i, (k, _) in enumerate(items) if meter_of(k) == nm]
        fin = st["done"] or all(i < cur for i in idx); act = not fin and cur in idx
        if fin: fr = 1.0
        elif act: fr = (sum(1 for i in idx if i < cur) + (part if part is not None else 0)) / len(idx) if part is not None else None
        else: fr = sum(1 for i in idx if i < cur) / len(idx)     # a meter shared by both menus: half full after the first
        if r < R - 6: meter(r, nm, fr, act, fin); r += 1
    now = items[cur][1] if 0 <= cur < len(items) else ""
    step = re.sub(r"^(CW|CCW): ", "", st["step"] or ""); step = re.sub(r"\s+[\d,.]+ (/|of) [\d,.]+( MB)?$", "", step).replace("linking files, ", "Organized: ")
    say = (step[:1].upper() + step[1:]) if step and step not in ("Done", "Starting") else now
    scr.text(1, r, ("\u25ba " + say)[:W - 2] if say and not st["done"] else "", F.HEAD); r += 1
    f = st["f"] if st["done"] else min(st["f"], 0.99)
    meter(r, "TOTAL", f, False, st["done"]); r += 1
    F.rule(scr, r + 0.4); r += 1
    bottom = R - 2 - (1 if st["probs"] else 0)
    for j, (kind, txt) in enumerate(st["log"][-max(0, bottom - r + 1):] if bottom >= r else []):
        col, mark = LOGCOL.get(kind, (F.HELP, "  ")); scr.text(1, r + j, (mark + txt)[:W - 2], col)
    if st["probs"]: scr.text(1, R - 2, f"{st['probs']} problem{'s' if st['probs'] > 1 else ''} so far"[:W - 2], F.YEL)
    scr.text(1, R - 1, "Don't turn off the MiSTer"[:W - 2], F.DIM)
    scr.flush()

_last_rc = [0]
ERR = re.compile(r"\w*Error\b|\berror:|failed|Could not|can't apply|SystemExit", re.I)
EXC = re.compile(r"^[\w.]*(Error|Exception|Exit|Interrupt)\b")      # the last line of a Python error: what went wrong

def plain_error(text):
    """the reason in plain words for the errors a MiSTer can run into, or None"""
    if re.search(r"Errno 28\b|No space left", text): return "The MiSTer's storage is full. Free some space and run Install again."
    if re.search(r"Errno 30\b|Read-only file system", text): return "The MiSTer's storage can't be written (read-only). Restart the MiSTer; if it stays, check the SD."
    if re.search(r"Errno 5\b|Input/output error", text): return "The MiSTer's storage gave a read or write error. Check the SD, then try again."
    return None

def report_errors(lines):
    """the error lines of a report: a Python error is shown as its reason (the last line), not as "Traceback ..." """
    out = []; i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("Traceback (most recent call last)"):
            j = i + 1
            while j < len(lines) and not EXC.match(lines[j]): j += 1
            if j < len(lines): out.append(lines[j]); i = j + 1; continue
        elif l and ERR.search(l) and not l.startswith('File "'): out.append(l)
        i += 1
    return list(dict.fromkeys(out))
def outcome(what, report):
    """the Done window: "Installed with no errors." and the time, or the errors (one per line) and where the whole report is,
    so a user can attach it to a bug report. The whole report goes to last_<what>.txt next to the script"""
    path = os.path.join(HERE, f"last_{what.lower()}.txt"); saved = True
    try:
        with open(path, "w") as f: f.write(report + "\n")
    except OSError: saved = False
    lines = [l.strip() for l in report.splitlines()]
    took = next((l for l in lines if re.match(r"(Install|Remove) took ", l)), "")
    errs = [e for e in report_errors(lines) if not e.startswith("WARNING")]      # warnings have their own (yellow) lines
    warns = list(dict.fromkeys(l for l in lines if l.startswith("WARNING")))
    if _last_rc[0] and not errs: errs = [l for l in lines if l][-3:] or [f"{what} stopped (exit code {_last_rc[0]})"]
    past = {"Install": "Installed", "Remove": "Removed"}[what]
    blocks = []        # per menu: what this Install did (Install only; the numbers come from vm.py's per-menu line)
    for l in lines if what == "Install" else []:
        m = re.match(r"(.+): (\d+) already (CW|CCW), (\d+) by settings, (\d+) via modified cores$", l)
        if m:
            n, up, M, bs, cu = m.group(1), int(m.group(2)), m.group(3), int(m.group(4)), int(m.group(5))
            blocks.append(f"{n} installed\n{up:,} already {M} upright\n\x01+{bs:,} now {M} by settings\n\x01+{cu:,} via modified cores\n{up + bs + cu:,} {M} games in total")
        m = re.match(r"(_.+): removed \d+ files$", l)
        if m: blocks.append(f"\x03{m.group(1)} removed")
        if re.match(r"Game data updated to ", l): blocks.append(l + "\n(needed for the newer\nmodified cores)")
        m = re.match(r"(\d+) settings and save files changed since Install: deleted", l)
        if m: blocks.append(f"Removed {m.group(1)} per-game settings\n(a backup is kept)")
    menus = "".join("\n\n" + b for b in blocks)
    wtext = "".join("\n\x02- " + w[len("WARNING:"):].strip() for w in warns)
    if not errs and warns:
        text = f"\x02{past}, with {len(warns)} warning{'s' * (len(warns) > 1)}:" + wtext + menus + (f"\n\n{took}." if took else "")
    elif not errs:
        text = f"\x01{past} with no errors." + menus + (f"\n\n{took}." if took else "")
        if any(re.match(r"downloader: added \d+ core author", l) for l in lines):
            text += "\n\nNew core authors added:\nrun update_all from the\nScripts menu, then Install\nagain for their games."
        if what == "Remove":
            text += "\n\n" + "\n".join("- " + l for l in lines if l and not re.match(r"(Install|Remove) took ", l))
    else:
        head = f"{what} stopped with an error:" if _last_rc[0] else f"{past} with {len(errs)} error{'s' * (len(errs) > 1)}:"
        why = plain_error("\n".join(lines))
        text = head + ("\n\x03" + why if why else "") + "\n" + "\n".join("- " + e for e in errs) + wtext
        if saved: text += f"\n\nWhole report:\nScripts/vertical_menus/\nlast_{what.lower()}.txt"
        text += "\n\nReport it at:\ngithub.com/rtype-cpu/\nMiSTer-TATE/issues" + ("\n(attach the report)" if saved else "") + menus
    return text

# Rotate this menu: CW -> CCW -> normal -> CW (CW and CCW are 180 apart, so a flipped screen is one press away)
ROT_NEXT = {"cw": "ccw", "ccw": "0", "0": "cw"}
ROT_NAME = {"cw": "CW", "ccw": "CCW", "0": "Normal"}
ROT_LONG = {"cw": "CW (Clockwise)", "ccw": "CCW (Counter-clockwise)", "0": "Normal (not rotated)"}

OK = ("link", "dip", "osd", "nvram", "scaler")
COUNTED = ("modcores", "fbflips", "mras", "gamefixes", "scaler", "noadult", "romcheck", "no50", "noalt", "organize")      # the ticks the game counts depend on
HZ50, alt_keep = V.HZ50, V.alt_keep     # Hide 50 Hz games / Hide alternate versions: vm.py's data and rule (groups.json)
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

COUNT_VER = "2:"      # how tally counts (2: games whose MRA isn't on this MiSTer left out); in the record of the last Install's count
def tally_key(checks):
    return (modsel(checks), bool(checks["mras"]), bool(checks["gamefixes"]), V.scaler_on(checks), bool(checks["noadult"]), bool(checks.get("romcheck")), bool(checks.get("no50")), bool(checks.get("noalt")) and bool(checks.get("organize", True)))

def tally(checks):
    """what Install would give with these ticks on this MiSTer (games whose MRA isn't here left out, as Install), per menu: games in the main list (the scaler's are in
    it when ticked), games the scaler is for, adult games in the list, Other folder. Counts as vm.install does, without looking at the card"""
    mod, mras, gfix = modsel(checks), bool(checks["mras"]), bool(checks["gamefixes"]); sc, noadult = V.scaler_on(checks), bool(checks["noadult"])
    roms = bool(checks.get("romcheck")); no50 = bool(checks.get("no50")); noalt = bool(checks.get("noalt")) and bool(checks.get("organize", True))      # as vm.apply: Organized hidden too keeps them in _Alternatives
    key = ("tally", mod, mras, gfix, sc, noadult, roms, no50, noalt)
    if key in _cache: return _cache[key]
    keep = {m: alt_keep(tally(dict(checks, noalt=False, no50=False))[m]["sets"]) for m in ("cw", "ccw")} if noalt else None
    ship, waiting = fix_entries(); out = {}; rs = _cache.get(("rows", mod, mras)); miss = {"cw": [], "ccw": []}
    if rs is None: rs = _cache[("rows", mod, mras)] = V.rows(mod, mras=mras, pack=True)
    prog = _progress if roms and not noalt else None; step = max(1, len(rs) // 25); n = 0     # the scan's bar: every ~4 %
    for menu in ("cw", "ccw"):
        c = {"main": 0, "scaler": 0, "adult": 0, "other": 0, "modcores": 0, "fbflips": 0, "mras": 0, "gamefixes": 0, "rt": 0, "gfile": 0,
             "hz50": 0, "hz50names": [], "sets": [], "altfall": keep[menu][1] if keep else 0, "althid": 0}
        for g in rs:
            ui_yield()
            if prog and n % step == 0: prog(n // 2, len(rs))      # both menus: games checked (the second pass reads the cache)
            n += 1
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
            if not on_card(g["mra"]) and not (f and gfix and f["type"] in ("replace_file", "derive_patch")): continue     # the MRA isn't on this MiSTer: not in the menu, as Install
            if f and not gfix and (f["type"] == "derive_patch" or f["type"] == "replace_file" and g["mra"].startswith("@own/")): continue     # the fix is the only file
            if f and f["type"] == "derive_patch" and not derive_zip(f): continue     # made from the user's own ROM: not without it, as Install
            if f and f["type"] != "nvram" and not (gfix and (mod or not (f.get("to_rbf") or "").startswith("RT-"))) and stock_dead(f, g, p): p = "broken"
            if p in ("parked", "horizontal", "one-way"): continue
            rbf = g.get("rbf") or g["core"]
            if p in OK and (g.get("need_zip") or (not g.get("modcore") and (rbf.startswith("RT-") or rbf == "jtslap"))): p = "other"    # no such official core
            if p in OK and roms and rom_missing(g, ship.get(g["mra"]) if here and gfix else None):      # Only games with ROMs: Other / Missing ROMs, as Install
                p = "other"; miss[menu].append(os.path.basename(g["mra"])[:-4])
            if p in OK and keep and g["mra"] not in keep[menu][0]:     # Hide alternate versions: not in the main list
                c["althid"] += 1; continue
            if p in OK: c["sets"].append((g["setname"], g["mra"], "main" if g.get("kind") in ("main", "main-" + menu) else "alternative"))     # as vm.install's main list / _Alternatives
            if p in OK and g["setname"] in HZ50:     # a 50 Hz game that would be in the menu: counted, and left out with Hide 50 Hz games
                c["hz50"] += 1; c["hz50names"].append(os.path.basename(g["mra"])[:-4])
                if no50: continue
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
    if roms: _cache[("missing",) + key[1:-3]] = miss; V.save_romcache()
    return out

def on_card(mra):
    """the game's MRA is on this MiSTer (vm.src_path), looked up once"""
    c = _cache.setdefault("oncard", {})
    if mra not in c: c[mra] = V.src_path(mra) is not None
    return c[mra]

_progress = None      # the ROM scan's bar while scan_roms runs (n, total)

def scanned(checks):
    """Only games with ROMs: the games with missing ROMs that the ticks would put in the menus ({menu: [names]}), or None before a scan"""
    k = tally_key(checks)
    return _cache.get(("missing",) + k[:-3]) if ("tally",) + k[:-3] + (True,) + k[-2:] in _cache else None

def scan_roms(scr, checks, fresh=False):
    """check every game's ROM zips now (read-only: the MRAs and the zips they name); fresh = Scan now: look again"""
    if fresh:
        for k in [k for k in _cache if k[0] == "rom" or k[0] == "tally" and k[-3]]: del _cache[k]     # k[-3]: the romcheck flag (k[-1] is noalt)
    global _progress
    if scanned(checks) is None:
        _progress = lambda n, total: busy(scr, "Scanning ROMs...", n, total)
        try: tally(dict(checks, romcheck=True))
        finally: _progress = None; flush_keys()
    _cache["scan_at"] = time.strftime("%H:%M")
    return scanned(checks)

def scan_line(checks):
    m = scanned(checks)
    if m is None: return "Not scanned yet"
    return f"Missing ROMs: CW {len(m['cw'])} / CCW {len(m['ccw'])}"      # fits the 29-character line of the turned screen

def derive_zip(f):
    """a derive_patch fix's ROM zip is on this MiSTer (vm.derive_patch makes the game from it)"""
    z = (f.get("derive") or {}).get("zip") or ""
    return bool(z) and any(os.path.isfile(os.path.join(r, z)) for r in V.romdirs())      # SD, USB or network share

def rom_missing(g, fix=None):
    """Only games with ROMs: the game's MRA (a corrected copy's, for a replace_file game fix) loads something that isn't on this
    MiSTer (vm.rom_problem, as Install checks it). Kept for the session (lag fix 2026-12-16: each option change recounted and
    looked up ~28,000 files on the card, 2-11 s); Install, Remove and Scan now forget it"""
    ck = ("rom", g["mra"], id(fix) if fix and fix["type"] == "replace_file" else 0)
    if ck in _cache: return _cache[ck]
    src = V.gfix_state(fix, True, V.gfix_core(fix, g))[2] if fix and fix["type"] == "replace_file" else None
    src = src or V.src_path(g["mra"])
    _cache[ck] = r = bool(src and os.path.isfile(src) and V.rom_problem(src))
    return r

ITEMS = ["rotate", "cw", "ccw", "mods", "roms", "sam", "more", "checkupd"]     # Update handling gone (2026-12-15): its jobs always run at Install
ROMS = ["romcheck", "romscan", "romlist"]      # the Only games with ROMs screen
MODS = ["modcores", "fbflips", "mras", "gamefixes", "scaler"]          # the Modified cores and fixes screen (Scaler games moved here 2026-12-15)
UITEMS = ["u_new", "u_clean", "u_retire", "u_restore"]       # the Update handling screen (no boot check: they run at Install)
UKEYS = tuple(UITEMS)
MITEMS = ["name_cw", "name_ccw", "names_reset", "noalt", "noorg", "noadult", "no50", "newdir", "autoupd", "status", "authors"]     # the Advanced options screen (Install is on the main menu; the log stays in Scripts/vertical_menus/update.log)
BUTTONS = ["Install", "Remove", "Exit"]
UBUTTONS = ["Back", "Log"]
NAMES = {"cw": "Vertical CW menu", "ccw": "Vertical CCW menu", "scaler": "Scaler games", "mods": "Modified cores and fixes",
         "modcores": "Modified core files", "fbflips": "Frame-buffer flip cores", "mras": "Modified MRAs", "gamefixes": "Game fixes",
         "romcheck": "Only games with ROMs", "roms": "Only games with ROMs", "romscan": "Scan now", "romlist": "Show missing games", "organize": "Organized folders", "updates": "Update handling", "sam": "Super Attract Mode", "log": "Show the last Install log", "status": "Show status",
         "noalt": "Hide alternate versions", "noorg": "Hide organized folders", "noadult": "Hide adult games", "no50": "Hide 50 Hz games", "newdir": "New games folder",
         "more": "Advanced options", "checkupd": "Check for updates", "authors": "Extra core authors",
         "u_new": "Add new vertical games", "u_clean": "Clean up after updates", "u_retire": "Use official cores", "u_restore": "Restore flip settings"}
ACTIONS = ("rotate", "updates", "more", "checkupd", "romscan", "romlist", "status", "log")
OPENS = ("mods", "roms", "more", "name_cw", "name_ccw", "custom", "authors")       # lines that open a screen: a ">" at the right
HEADS = {"cw": "MENUS", "mods": "GAMES", "sam": "SETTINGS", "name_cw": "FOLDER NAMES", "noalt": "OPTIONS", "authors": "EXTRA CORES"}     # a section starts at this line
SHORT = {"rotate": "Turn this menu's picture", "cw": "Add a CW monitor folder", "ccw": "Add a CCW monitor folder", "organize": "Sort games into folders",
         "mods": "Add cores, MRAs, game fixes", "romcheck": "Move ROM-less games to Other", "roms": "Move ROM-less games to Other", "romscan": "Check every game's ROMs",
         "romlist": "List games missing ROMs", "scaler": "Add MiSTer.ini scaler lines", "updates": "Pick jobs after update_all", "sam": "Play only TATE games in SAM", "log": "See what Install changed", "status": "See versions and counts",
         "more": "Options and core authors", "authors": "Pick core authors", "checkupd": "Check for updates now", "modcores": "Use cores changed to flip", "fbflips": "Flip in a frame buffer",
         "mras": "Flip games with MRA copies", "gamefixes": "Fix games", "u_new": "Put new games in the menus", "u_clean": "Tidy removed/renamed games",
         "u_retire": "Switch to official cores", "u_restore": "Put back deleted flip files", "name_cw": "Rename the CW folder", "name_ccw": "Rename the CCW folder",
         "names_reset": "Go back to the default names", "noadult": "Leave adult-only games out", "no50": "Leave 50 Hz games out", "noalt": "One version of each game", "noorg": "No By A-Z, year... folders", "newdir": "List what updates added", "autoupd": "Check updates at start", "apply": "Install with these settings",
         "Install": "Install selected options", "Remove": "Remove all installed options", "Exit": "Leave without installing", "Back": "Back to the main menu",
         "Log": "See what the update jobs did", "p0": "Use this folder name", "p1": "Use this folder name", "p2": "Use this folder name",
         "p3": "Use this folder name", "custom": "Type a name"}
XS = {}         # one screen's own short lines, over SHORT (the folder-name screen's Back)
HIDE_WARN = ""      # "Hide other games" is gone (older installs: Install shows the hidden games again)

PRESETS = {"cw": ["_[ TATE CW ]", "_TATE CW", "_Vertical CW", "_Arcade TATE CW"],
           "ccw": ["_[ TATE CCW ]", "_TATE CCW", "_Vertical CCW", "_Arcade TATE CCW"]}
NAME_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-[]().,"
NAME_RULES = f'Starts with _ like every main menu folder (added for you), up to {V.NAME_MAX} characters, none of / \\ : * ? " < > |.'

# ---------------------------------------------------------------- help texts
_cache = {}
ORDER = V.ORDER

def organize_help(checks, top=999):
    """the groups, then each menu's System folders by game count"""
    ck = ("orghelp", tally_key(dict(checks, noalt=False)), top)      # describe() builds every help text on each move: work it out once
    if ck in _cache: return _cache[ck]
    out = "- in the _Organized folder\n- by A-Z, year, decade, maker\n- system, genre, core\n- players, fix"
    t = tally(dict(checks, noalt=False))
    for m in ("cw", "ccw"):
        n = {}
        for s_, _, _ in t[m]["sets"]: k = V.SYSTEM.get(s_) or "Other boards"; n[k] = n.get(k, 0) + 1
        c = dict(sorted(n.items(), key=lambda kv: (-kv[1], kv[0])))
        if not c: continue
        rows = [f"{k[:23]} {v}" for k, v in list(c.items())[:top]]
        more = len(c) - top
        out += f"\f{m.upper()}: {len(c)} System folders\n" + "\n".join(rows) + (f"\n+{more} more" if more > 0 else "")
    _cache[ck] = out; return out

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

def memo(key, fn):
    """help pages that read the card's files (game fixes ~1.4 s on the MiSTer): once per visit of the menu; Install and Remove clear them"""
    if key not in _cache: _cache[key] = fn()
    return _cache[key]

_WARM = [None]        # the start-up thread's id: its long loops stop while keys come (ui_yield)
def ui_yield():
    """called inside long loops: in the start-up thread, wait while a key is waiting or one came in the last 0.5 s,
    so a job already under way never holds up the menu (2026-12-16). Elsewhere it does nothing"""
    if _WARM[0] != threading.get_ident(): return
    import fbmenu as F
    for _ in range(1200):
        if not (F.pending() or time.time() - F.last_key[0] < 0.5): return
        time.sleep(0.05)

def warm_up(checks):
    """after the menu is up: work out the slow help pages and the counts More settings shows, so the first visit doesn't stall.
    A background thread; anything it hasn't finished is simply worked out when asked (same result, nothing shared is changed half-way)"""
    if os.environ.get("VM_NOWARM"): return       # lag tests: compare with no start-up work
    c = dict(checks)
    jobs = [lambda: sam_ver() != "none" and sam_date(),      # first: samd version + GitHub, never on the menu's time (pass 3, P10)
            lambda: tally(dict(c, noalt=True)), lambda: tally(dict(c, noadult=False)), lambda: tally(dict(c, no50=False)),
            lambda: memo(("help", "modcore"), modcore_table), lambda: memo(("help", "fb"), fb_table),
            lambda: memo(("help", "gamefixes", bool(c["gamefixes"])), lambda: gamefix_help(bool(c["gamefixes"]))),
            lambda: memo(("help", "mras"), mra_help)]
    def run():
        import fbmenu as F
        _WARM[0] = threading.get_ident(); V.YIELD = ui_yield
        for j in jobs:
            for _ in range(600):         # a key waiting or just pressed: the menu first (lag fix 2026-12-16)
                if not (F.pending() or time.time() - F.last_key[0] < 1.5): break
                time.sleep(0.2)
            try: j()
            except Exception: pass
    threading.Thread(target=run, daemon=True).start()

def recount():
    """forget every count: the game list changed (new games learned at Install, new game data)"""
    V._games = None; V._flipinfo = None
    for k in [k for k in _cache if k[0] in ("tally", "rows", "missing", "help", "rom")]: del _cache[k]
    _cache.pop("oncard", None)

def forget_help():
    for k in [k for k in _cache if k[0] in ("help", "rom")]: del _cache[k]

def modcore_table():
    """games in each menu's main list that run on a modified (RT-) core, per core (rbf name before the date)"""
    if "mc" in _cache: return _cache["mc"]
    ex = V.extra_cores(); per = {}
    for menu in ("cw", "ccw"):
        for g in V.rows(True, pack=True):
            ui_yield()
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
            ui_yield()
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
    """Modified MRAs: modified MRAs on official cores and which games use one"""
    if "mra" in _cache: return _cache["mra"]
    games = {}; tot = {"cw": 0, "ccw": 0}
    for menu in ("cw", "ccw"):
        for g in V.rows(True, pack=True):
            ui_yield()
            if not g["mra"].startswith("@own/") or g.get("modcore") or V.place(g, menu, False) not in OK: continue
            n = re.sub(r"\s*\[[^]]*\]", "", g.get("name") or os.path.basename(g["mra"])[:-4])
            n = re.sub(r"\s*\((?!Program|Twin|Less|Explicit)[^)]*\)", "", n)        # short: the sets of one game on one line
            e = games.setdefault(n, [set(), False]); tot[menu] += 1; e[0].add(menu.upper())
            e[1] |= (g.get("flip_impl") or "").startswith("rom-patch")
    lines = [f"{n[:28]}{'*' if v[1] else ''} {'/'.join(sorted(v[0], reverse=True))}" for n, v in sorted(games.items(), key=lambda kv: kv[0].lower())]
    pages = "".join("\fGames" + (" (cont.)" if i else "") + ":\n" + "\n".join(lines[i:i + 9]) for i in range(0, len(lines), 9))
    _cache["mra"] = (f"- the official cores run them\n- CW {tot['cw']} / CCW {tot['ccw']} games\n"
        "- *: patched as it loads\n- no ROM data included" + pages)
    return _cache["mra"]

def modsel(checks):
    """rows() mode from the ticks: False, True or "nofb" (see vm.modsel)"""
    return False if not checks["modcores"] else (True if checks.get("fbflips", True) else "nofb")

def mods_state(checks):
    """the Install modified cores line: "X" all of its ticks are on, "-" some, " " none (the frame-buffer tick alone does nothing)"""
    return "X" if all(checks[k] for k in MODS) else "-" if checks["modcores"] or checks["mras"] or checks["gamefixes"] or checks["scaler"] else " "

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
        if r["type"] == "derive_patch": return "boots: decrypts the program ROM from the ROM file on this MiSTer (made at Install; no ROM data ships with this script)"
        if r["type"] == "nvram": return "a ready-made save (English, factory settings), put in only when the game has no save yet; existing saves are never changed"
        if r["type"] == "rbf_swap": return f"a copy of the MRA that loads the {r['to_rbf']} core instead of {r['from_rbf']}"
        src = r.get("source", ""); return "a corrected MRA: " + (src.split("Fix: ", 1)[1] if "Fix: " in src else src)
    out = (f"- {len(groups)} fixes for {len(ship)} games\n- MRA, save or core changes\n- each checked on a CRT\n"
           "- official MRAs unchanged")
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
    if callable(cnt): cnt = cnt()       # the Remove window passes the count as a function: its buttons' help crashed on it (2026-12-16)
    ch = st["state"].get("changes", {}).get("todo", 0)
    name = lambda m: checks["names"][m][1:]
    def games(m):          # what Install would give with the ticks as they are now (the main line's number)
        g = give(st, checks).get(m) if "menus" in st["state"] else None
        return g[0] if g else cnt[m]["main"]
    if key == "mods":
        ms = [m for m in ("cw", "ccw") if checks[m]] or ["cw", "ccw"]     # the menus that are ticked (both when neither is)
        on = [k for k in MODS if checks[k] and (k != "fbflips" or checks["modcores"])]
        if not on: return "Selected: none"
        short = {"fbflips": "Frame-buffer flips"}      # one line each: a help line on the turned screen is 29 characters
        return (f"Selected ({'/'.join(m.upper() for m in ms)} games):\n"
                + "\n".join(f"- {short.get(k, NAMES[k])} " + "/".join(str(cnt[m][k]) for m in ms) for k in on))
    if key == "mras": return memo(("help", "mras"), mra_help)
    if key == "gamefixes": on = bool(checks["gamefixes"]); return memo(("help", "gamefixes", on), lambda: gamefix_help(on))
    if key == "fbflips":
        tot, ncores, table = memo(("help", "fb"), fb_table)
        return ("- for boards with no flip\n- 1 frame (1/60 s) late\n"
                f"- CW {tot['cw']} / CCW {tot['ccw']} games\n- {ncores} cores"
                + ("" if checks["modcores"] else "\n- needs Modified core files") + "\f" + table)
    if key == "modcores":
        tot, table = memo(("help", "modcore"), modcore_table)
        return (f"- CW {tot['cw']} / CCW {tot['ccw']} games\n- off: official core or Other"
                "\fInstall cores modified to allow screen rotation where they previously did not support it\n"
                "Methods used, in order:\n"
                "1. Implement or fix the original DIP settings.\n"
                "2. Connect the board's own flip circuit (used for cocktail mode) to a core setting.\n"
                "3. Use the game's own test-menu flip, but the core is modified so the setting is saved.\n"
                "4. Fix core bugs that stopped a game running on a CRT.\n"
                "5. Last resort: add a flip the board never had (marked * below)."
                "\fModified cores are added under their own names next to the official ones. No official core or MRA is replaced.\n"
                "Each change is sent to the core's developer and may or may not be accepted. When an official core supports the flip, "
                "the script switches back to it and removes the modified one.\f" + table)
    return {
        "rotate": f"- now: {ROT_LONG[st['rot']].replace(' (C', ', c').replace(' (n', ', n').rstrip(')')}\n- A steps CW, CCW, normal\n- select the matching menu",
        "cw": f"- named {name('cw')}\n- {games('cw')} games\n- off: Install removes it",
        "ccw": f"- named {name('ccw')}\n- {games('ccw')} games\n- off: Install removes it",
        "scaler": (f"- for games that can't flip\n\x02- for a 15 kHz CRT only\n- {cnt['cw']['scaler']} CW / {cnt['ccw']['scaler']} CCW more games\n"
                   "- keeps any 15 kHz mode\n- else adds one for the CRT\n- off: lines out, to Other\f" + scaler_list(checks)),
        "romcheck": "- off: they stay in the list\n- scan them when turned on",
        "roms": (scan_games(checks) if scanned(checks) is not None else "- open to scan now"),
        "romscan": (f"- last scan {_cache['scan_at']}" if _cache.get("scan_at") and scanned(checks) is not None else ""),
        "romlist": missing_list(checks),
        "organize": organize_help(checks),
        "updates": "- run by Install\n- nothing runs at boot",
        "sam": sam_help(st, games),
        "log": "- new games, cores, restores\n- written at each Install",
        "status": "- versions, menus, counts",
        "more": "- folder names, options\n- auto-update, status\n- extra core authors\n- adds downloader .inis\n- more cores, more games",
        "checkupd": "- script and game database\n- asks before downloading\fInstalled:\n" + vline().replace(" / ", "\n"),
        "u_new": "- untested ones go to Other\n- off: Install skips this",
        "u_clean": "- also replaced ones\n- off: Install skips this",
        "u_retire": "- once they gain the flip\n- the modified one is removed\n- off: Install skips this",
        "u_restore": "- settings, saves, MiSTer.ini\n- never ones you changed\n- off: Install skips this",
        "Back": "- Install there applies them",
        "Log": "- at the last Install",
        # the buttons' help: one page (Left/Right picks a button there), the details are in the window that opens
        "Install": (f"- update_all changed {ch} games\n" if ch else "")
                   + "- remove unselected options\n- tidy up after update_all\n- saved options kept",
        "Remove": "- remove both menus\n- other files stay",
        "Exit": "- nothing is installed\n- changes are dropped",
        "Cancel": "- close, remove nothing",
    }.get(key, "")      # a line or button with no help here: none (a missing one crashed the Remove window, 2026-12-16)

# ---------------------------------------------------------------- MiSTer SAM (Super Attract Mode)
# "TATE games in SAM": Install writes SAM's arcade game list,
# Scripts/.MiSTer_SAM/SAM_Gamelists/arcade_gamelist_custom.txt, with the full path of every game in the menu Rotate names
# (flipped copies, as-is links), so one file and no change to MiSTer_SAM.ini. SAM (samd) from 2026-12-11 (commit 186b2b2) reads it
# by itself and takes a line with "/" as that exact path, also outside _Arcade, and follows links (tested on a spare: only the
# listed games played, flipped copies from their own MRA). Older SAM can't, so the line greys out.
SAM_DIR, SAM_LIST = V.SAM_DIR, V.SAM_LIST

def sam_ver():
    """"new" (samd reads a game list), "old" or "none" (not installed)"""
    if "samver" not in _cache:      # read once per run (samd is ~4 MB)
        exe = os.path.join(SAM_DIR, "samd")
        try:
            with open(exe, "rb") as f: _cache["samver"] = "new" if b"_gamelist_custom.txt" in f.read() else "old"
        except FileNotFoundError: _cache["samver"] = "none"
        except OSError: _cache["samver"] = "old"
    return _cache["samver"]

def sam_date():
    """SAM's build date (YYYY-MM-DD): the date of samd's commit (samd version gives main-<commit>; the binary holds no date).
    Asked of GitHub once and kept in sam_dates.json next to this script; offline and not known yet: samd's file date"""
    if "samdate" in _cache: return _cache["samdate"]
    if _WARM[0] and threading.get_ident() != _WARM[0]:     # the menu: never wait on samd or the network (up to ~7 s offline); warm_up
        try: return time.strftime("%Y-%m-%d", time.gmtime(os.path.getmtime(os.path.join(SAM_DIR, "samd"))))      # asks, this is shown until then
        except OSError: return ""
    c, d = sam_version().split("-")[-1], ""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sam_dates.json")
    try: known = json.load(open(p))
    except (OSError, ValueError): known = {}
    d = known.get(c, "")
    if c and not d:
        try:
            import urllib.request
            r = urllib.request.urlopen(f"https://api.github.com/repos/mrchrisster/MiSTer_SAM/commits/{c}", timeout=4)
            d = json.load(r)["commit"]["committer"]["date"][:10]
            known[c] = d; json.dump(known, open(p, "w"))
        except Exception: d = ""
    if not d:
        try: d = time.strftime("%Y-%m-%d", time.gmtime(os.path.getmtime(os.path.join(SAM_DIR, "samd"))))
        except OSError: d = ""
    _cache["samdate"] = d
    return d

def sam_version():
    """samd's own version string (e.g. main-eac9ef3), "" when it can't say"""
    if "samvs" not in _cache:
        try: _cache["samvs"] = subprocess.run([os.path.join(SAM_DIR, "samd"), "version"], capture_output=True, text=True,
                                              timeout=3).stdout.strip().split()[-1][:16]
        except (OSError, IndexError, subprocess.SubprocessError): _cache["samvs"] = ""
    return _cache["samvs"]

def sam_menu(st):
    """the menu SAM plays (as vm.sam_menu): the one Rotate names when it is selected, else the only selected menu"""
    if sam_ver() != "new": return None
    c = st.get("checks") or {}; r = {"cw": "cw", "ccw": "ccw"}.get(st["rot"])
    if r and c.get(r, True): return r
    on = [m for m in ("cw", "ccw") if c.get(m)]
    return on[0] if len(on) == 1 else None

def sam_why(st=None):
    c = (st or {}).get("checks") or {}
    if sam_ver() == "new" and st and not (c.get("cw") or c.get("ccw")): return "Select a CW or CCW menu"
    return {"none": "Needs MiSTer SAM", "old": "Needs a newer SAM"}.get(sam_ver(), "Needs a turned screen")

def sam_help(st, n):
    v = sam_ver()
    if v == "none": return "\x02- SAM isn't installed\nInstall SAM with\nupdate_all or SAM's own\ninstaller to use this."
    d = sam_date()
    if v == "old": return f"- plays only TATE games\n\x02- needs a newer SAM\n- update it in SAM's menu"
    found = f"\x01- SAM build {d}" if d else "\x01- SAM found"
    m = sam_menu(st)
    if not m: return f"- set Rotate to CW or CCW\n{found}"
    how = ", as Rotate says" if m == st["rot"] else " (the only one)"
    return f"- writes SAM's arcade list\n- {m.upper()} menu{how}\n- {n(m)} games, flips included\n- off: SAM list restored\n{found}"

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
    t = {k: bool(checks[k]) for k in ("cw", "ccw", "scaler", "modcores", "fbflips", "mras", "gamefixes", "romcheck", "noadult", "no50", "noalt", "newdir", "sam") + UKEYS}
    t.update(hide=False, boot=False)          # both gone from the menu: Install shows hidden games again, takes an old boot line out
    return {"ticks": t, "organize": list(ORDER) if checks["organize"] else [], "names": dict(checks["names"]), "authors": sorted(checks["authors"])}

def init_checks(st):
    """the ticks as installed (and that as the baseline Exit compares with); a first run gets the defaults"""
    s = st["state"]; sm = s["menus"]
    checks = {"cw": sm["cw"]["installed"], "ccw": sm["ccw"]["installed"],
              "scaler": sm["cw"]["scaler"] + sm["ccw"]["scaler"] > 0, "organize": s["organize"],
              "modcores": s.get("modcores", True), "fbflips": s.get("fbflips", True), "mras": s.get("mras", s.get("modcores", True)), "gamefixes": s.get("gamefixes", True), "romcheck": s.get("romcheck", False),
              "noadult": s.get("noadult", False), "no50": s.get("no50", True), "noalt": s.get("noalt", False), "newdir": s.get("newdir", True), "names": dict(s.get("names") or V.DIRS),
              "sam": s.get("sam", False), **{k: True for k in UKEYS},
              "authors": sorted(k for k, v in V.authors_state().items() if v == "ours")}      # Extra core authors: our downloader .ini files      # the update jobs: always on (no screen for them any more)
    st["saved"] = json.dumps(ticks_of(checks), sort_keys=True); st["base"] = {k: checks[k] for k in COUNTED}
    if s.get("first_run"):     # never installed: every update job ticked, and Hide alternate versions (an install keeps its own)
        checks.update(organize=True, **{k: True for k in UKEYS})
    # the menu ticks follow the saved Rotate (CW: CW menu, CCW: CCW menu, Normal: CW menu) unless the user picked them before:
    # the saved "menus_by_hand" setting, or installed menus that differ from what Rotate would give
    want = {"cw": st["rot"] != "ccw", "ccw": st["rot"] == "ccw"}
    inst = sm["cw"]["installed"] or sm["ccw"]["installed"]
    st["hand_menus"] = bool(V.settings().get("menus_by_hand")) or (inst and any(sm[m]["installed"] != want[m] for m in want))
    if not st["hand_menus"] or not inst: checks.update(want)      # nothing installed: no earlier pick to keep
    return checks

def pending(st, checks):
    if json.dumps(ticks_of(checks), sort_keys=True) != st["saved"]: return True
    sm = st["state"].get("sam_menu")      # SAM on: Rotate picked the other menu since Install (its list is that menu's after Install)
    return bool(checks.get("sam") and sm and sam_menu(st) and sm != sam_menu(st))

def rename_pending(st, checks):
    return any(st["state"]["menus"][m]["installed"] and checks["names"][m] != st["state"]["names"][m] for m in ("cw", "ccw"))

def give(st, checks):
    """{menu: (games, scaler games) or None (off)} that Install would give with the current ticks: the installed numbers, changed by what
    the touched ticks add or take away; a menu that isn't installed: the numbers Install would give on this MiSTer"""
    sm = st["state"]["menus"]; now = tally(checks); was = tally(dict(checks, **st["base"])); out = {}
    rec = _cache.get("at_install")
    if rec is None: rec = _cache["at_install"] = V.settings().get("tally_at_install") or {}       # what tally gave at the last Install: a newer script may count another way
    if rec.get("key") != COUNT_VER + repr(tally_key(dict(checks, **st["base"]))): rec = {}     # counted another way (an older script): not used
    for m in ("cw", "ccw"):
        sc = now[m]["scaler"] if checks["scaler"] else 0
        if not checks[m]: out[m] = None
        elif not sm[m]["installed"]: out[m] = (now[m]["main"], sc)
        else: out[m] = (max(0, sm[m]["games"] + now[m]["main"] - rec.get(m, was[m]["main"])),
                        max(0, sm[m]["scaler"] + sc - (was[m]["scaler"] if st["base"]["scaler"] else 0)))
    return out

def status_line(st, checks):
    """what the ticks give, on one line (the screens other than the main one)"""
    g = give(st, checks); sc = sum(v[1] for v in g.values() if v)
    return f"CW {g['cw'][0] if g['cw'] else 'off'}  CCW {g['ccw'][0] if g['ccw'] else 'off'}  Scaler {sc or 'off'}"

SAMCOL = {"new": 0x55FF55, "old": 0xFF5555, "none": 0xFFFF55}     # the SAM line's word: Found green / Found red (too old) / Missing yellow
HELPCOL = {"\x01": 0x55FF55, "\x02": 0xFFFF55, "\x03": 0xFF5555}     # a help line starting with \x01 is green, \x02 yellow

def line_value(it, st, checks, g):
    """the number (or word) at the right end of a main menu line"""
    if it == "rotate": return ROT_NAME[st["rot"]]
    if it in ("cw", "ccw"): return str(g[it][0]) if g[it] else ""
    if it == "scaler" and checks["scaler"]: return str(sum(v[1] for v in g.values() if v) or "")
    if it == "sam": return "Missing" if sam_ver() == "none" else "Found"      # SAM: green when it reads a game list, red when too old
    return ""

# ---------------------------------------------------------------- drawing
DESC = {"key": None, "pg": 0, "n": 1}       # the help box: which text, which page, how many pages

def draw_main(scr, st, checks, focus, btn, cnt, items=ITEMS, buttons=BUTTONS, title="Setup", xl=None, xd=None, warn=None):
    import fbmenu as F
    xl, xd = xl or {}, xd or {}
    W, R = scr.cols, scr.rows; tall = R > 20             # turned screen: section titles; normal (horizontal) screen: fewer rows, a thin line instead
    g = give(st, checks); main = items is ITEMS
    ch = st["state"].get("changes", {}).get("todo", 0)
    # above the buttons: a screen's own notice, else a reminder to press Install (normal screen: in the title bar)
    note = warn() if callable(warn) else warn or ""; wait = ""
    if ch and any(checks[k] for k in UKEYS): wait = f"update_all changed {ch} games"
    elif pending(st, checks): wait = "Changes not installed yet"
    inst = any(st["state"]["menus"][m]["installed"] for m in ("cw", "ccw"))     # the main menu's title bar: installed or not, at the right
    F.panel(scr, title, ("Installed" if inst else "Not installed") if main else "", 0x55FF55 if inst else F.WHITE)
    y = 1.5 if tall else 1.25
    if main and tall:       # the turned screen: the TATE logo with its shadow in place of the title strip, Installed under it
        scr.box(0, 0, W, 4, F.BG); F.logo(scr, max(1, (W - 23) // 2 - 1), 0.25)
        scr.text(1, 3, "Installed" if inst else "Not installed", 0x55FF55 if inst else F.WHITE); scr.text(W - 6, 3, "setup", F.HEAD)
        F.border(scr, 4); y = 4.25
    if not main: scr.text(1, y, xl["_stat"]() if "_stat" in xl else status_line(st, checks), F.DIM); y += 1.5 if tall else 1.25
    def text_of(it): return xl[it]() if callable(xl.get(it)) else xl.get(it) or label(it, checks, st)
    for i, it in enumerate(items):
        if it in HEADS:
            if tall: F.head(scr, y, HEADS[it]); y += 1
            elif i: F.rule(scr, y)
        on = focus == i; full = text_of(it); box = re.match(r"([\[(])(.)[\])] (.*)$", full)
        fg = F.SELFG if on else F.GREYED if (it == "fbflips" and not checks["modcores"]) or (it == "sam" and not sam_menu(st)) or (box and box.group(2) == "#") else F.FG       # greyed: only counts with Modified core files
        if on: scr.box(0, y, W, y + 1, F.SEL)
        if box: F.tick_box(scr, 1, y, "*" if box.group(1) == "(" and box.group(2) == "*" else box.group(2), on)
        name = "Rotate this menu" if it == "rotate" else box.group(3) if box else full
        val = line_value(it, st, checks, g) if main else ""; end = ">" if it in OPENS else val
        scr.text(4, y, name[:W - 5 - (len(end) + 1 if end else 0)], fg)
        if end:
            if val and not on:
                for c in range(5 + len(name), W - 2 - len(end)): scr.text(c, y, ".", F.DOTS)
            scr.text(W - 1 - len(end), y, end, F.SELFG if on else SAMCOL[sam_ver()] if it == "sam" else F.HEAD if val else F.DIM)
        y += 1
    # what the line does: one short line, then the help text; longer than its room: pages (Left/Right on an item line, PgUp/PgDn anywhere),
    # "\f" starts a new page
    on_item = focus < len(items); key = items[focus] if on_item else buttons[btn]
    by = R - 2.25 if tall else R - 2; banner = note or wait       # pending changes: this line (the title bar's notice is gone, 2026-12-16)
    gap = 0.25 if tall else 0.1; bot = by - (1 if banner else 0) - (0.25 if tall else 0)
    y += gap; F.rule(scr, y); y += gap
    line = ("Needs Modified core files" if key == "fbflips" and not checks["modcores"] else sam_why(st) if key == "sam" and not sam_menu(st)
            else XS.get(key, SHORT.get(key)))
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
    for i, l in enumerate(lines[DESC["pg"] * room:DESC["pg"] * room + room]):
        if l[:1] in HELPCOL: scr.text(1, y + i, l[1:], HELPCOL[l[0]])       # a coloured help line (SAM's build date)
        else: scr.text(1, y + i, l, F.HELP)
    if banner: scr.text(1, by - 1 - (0.1 if tall else 0), banner[:W - 2], F.YEL)
    F.draw_buttons(scr, by, buttons, btn, active=not on_item)
    t = text_of(key) if on_item else ""
    verb = ("press" if not on_item else "open" if key in OPENS else "select" if t.startswith("[") else "pick" if t.startswith("(")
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

_plain_step = [None]
def busy(scr, text, n=None, total=None, step=None):
    """a wait box; with n/total (the ROM scan) a bar and "N / total games" under the text;
    with step (Install / Remove) a bar, the percentage and what is being done now"""
    import fbmenu as F
    pct = f"{int(100 * min(n, total) / total)}%" if total and step is not None else ""
    if isinstance(scr, Plain):
        if step is None: print(text + (f" {n} / {total} games" if total else ""), flush=True)
        elif step != _plain_step[0]: _plain_step[0] = step; print(f"  [{pct:>4}] {step}", flush=True)
        return
    W, R = scr.cols, scr.rows; r0 = R // 2 - 3; h = (9 if step is not None else 6) if total else 4
    scr.clear(F.BG); F.strip(scr, r0, r0 + h)
    scr.text(2, r0 + 1.5, text[:W - 4], F.WHITE)
    if total:
        scr.box(2, r0 + 3, W - 2, r0 + 4, F.BG)                           # the bar's track
        scr.box(2, r0 + 3, 2 + int((W - 4) * min(n, total) / total), r0 + 4, F.WHITE)     # whole cells: fill() takes ints
        if step is None: scr.text(2, r0 + 4.5, f"{n} / {total} games"[:W - 4], F.WHITE)
        else:
            scr.text(2, r0 + 4.5, pct, F.YEL)
            for i, l in enumerate(F.wrap(step, W - 4)[:2]): scr.text(2, r0 + 6 + i, l, F.HELP)
    scr.flush()

class Plain:   # no framebuffer (or VM_PLAIN=1): the same choices as numbered text
    cols, rows = 60, 24
    def close(self, goodbye=None): pass

BYE = "Back to the Scripts menu..."      # left on the screen at Exit, while back_to_menu() presses the key the MiSTer waits for

def launcher():
    """the pid of the MiSTer's script wrapper (/tmp/script, run by agetty on tty2), when the Scripts menu started us, else None"""
    try:
        sh = int(open(f"/proc/{os.getppid()}/stat").read().rsplit(")", 1)[1].split()[1])      # rt-tate-setup.sh's parent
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

def ask(scr, title, body, buttons, sel=0):
    working(False)      # the work before it is saved (the ticks after an Install): a second copy may end this one now
    if isinstance(scr, Plain):
        print(f"\n== {title} ==\n{body.replace(chr(1), '').replace(chr(2), '')}")
        if len(buttons) == 1: input(f"[{buttons[0]}] "); return 0
        a = input(" / ".join(f"{i + 1}={b}" for i, b in enumerate(buttons)) + ": ").strip()
        return int(a) - 1 if a.isdecimal() and 0 < int(a) <= len(buttons) else None
    import fbmenu as F; return F.dialog(scr, title, body, buttons, sel)

def open_screen(rot):
    if os.environ.get("VM_PLAIN") or not os.path.exists("/dev/fb0"): return Plain()
    try:
        import fbmenu
        fs = os.environ.get("VM_FBSIZE")         # lag tests: draw into a file this size (e.g. 640x240, the 15 kHz page) instead of /dev/fb0
        if fs: return fbmenu.FBScreen(rot, fbpath="/tmp/vm_fbtest.raw", size=tuple(int(x) for x in fs.split("x")))
        return fbmenu.FBScreen(rot)
    except Exception: return Plain()

# ---------------------------------------------------------------- actions
def do_install(scr, checks, st):
    """True once installed (False: nothing to do, or cancelled)"""
    sm = st["state"]["menus"]
    if not (checks["cw"] or checks["ccw"] or sm["cw"]["installed"] or sm["ccw"]["installed"]):
        ask(scr, "Install", "Select the CW or CCW menu first.", ["OK"]); return False
    t = ticks_of(checks)
    gone = [m for m in ("cw", "ccw") if sm[m]["installed"] and not checks[m]]; new = [m for m in ("cw", "ccw") if checks[m]]
    busy(scr, "Reading...")             # at once (reading the settings files takes a moment): a second press waits for the question
    opts = []
    for q, menus in ((ask_settings, gone), (ask_back, new)):
        o = q(scr, menus) if menus else []
        if o is None: return False
        opts += o
    report = vm_live(scr, "Installing", "apply", *opts, ticks=t)      # the new ticks go in only once Install has run (a crash leaves them pending)
    ok = install_ok(report)
    recount()       # Install may have taken in new games update_all brought (learned.csv): counted again
    newdata = bool(re.search(r"^Game data updated to ", report, re.M))      # data_first: this menu still holds the old groups and fixes
    if ok:
        s = V.settings(); s.update(t)
        if not newdata: s["tally_at_install"] = {"key": COUNT_VER + repr(tally_key(checks)), **{m: tally(checks)[m]["main"] for m in ("cw", "ccw")}}
        else: s.pop("tally_at_install", None)
        save_settings(scr, s); _cache.pop("at_install", None)
    ask(scr, "Done" if ok else "Install failed", outcome("Install", report), ["OK"])
    if newdata:     # counted again with the new game data, as after Check for updates (pass 3, P12)
        if not ok: os.environ["VM_KEEP_CHECKS"] = json.dumps(checks)      # a failed Install: the choices not installed yet stay
        restart(scr)
    if not ok: forget_help(); load_state(st)      # what it did get to shows; the ticks stay "not installed yet"
    return ok      # a failed Install isn't done: "Changes not installed yet" stays

def save_settings(scr, s):
    """settings.json written; on full, read-only or failing storage a note instead of a crash (L8). True once saved"""
    try: V.save_settings(s); return True
    except OSError as e:
        ask(scr, "Settings not saved", f"settings.json could not be written ({e.strerror or e}). The storage may be full or read-only.", ["OK"])
        return False

def install_ok(report):
    """the Install ran to its end: its "Install took" line and no Python error after it"""
    return _last_rc[0] == 0 and "Install took" in report and "Traceback (most recent call last)" not in report

def flush_keys():
    try:
        import fbmenu as F; F.flush_keys()
    except Exception: pass

def ask_settings(scr, menus):
    """our .CFG and .nvm files that changed since Install, when these menus go: always deleted too, with a backup the next Install
    can put back (no question any more since 2026-12-16; the Done window says how many). The unchanged ones hold only our flip"""
    c = json.loads(vm("cfgcheck")); n = sum(c[m]["changed"] for m in menus)
    return ["--delete-cfg"] if n else []

def ask_back(scr, menus):
    """changed settings deleted by an earlier Remove: ["--cfg-back"] = put them back, [] = start fresh, None = back"""
    c = json.loads(vm("cfgcheck")); n = sum(c[m]["back"] for m in menus)
    if not n: return []
    flush_keys()        # a key pressed while it read never answers this unseen
    r = ask(scr, "Changed settings", f"An earlier Remove deleted {n} settings file{'s' if n > 1 else ''} (.CFG) you had changed. The backup is still here."
            "\n\nFresh: start with the normal settings.\n\nPut back: use the changed settings again.", ["Fresh", "Put back"], sel=1)
    return None if r is None else ["--cfg-back"] if r == 1 else []

INSTALL_TEXT = ("\n\nIt writes flip settings (.CFG, some .nvm) for the TATE copies only. Games that can't flip go to Other, sorted by reason.\n\n"
                "Never changes:\n- official games and cores\n- ROMs and saves\n- button maps\n- other MiSTer.ini lines\n\n"
                "Run it again after update_all to refresh the menus.")

REMOVE_TEXT = ("Deletes:\n- both menu folders\n- TATE copies, RT- cores\n- .CFG/.nvm Install made\n  (a backup is kept)\n- its MiSTer.ini lines\n- its SAM game list\n  (the earlier one back)\n"
               "Asks before deleting settings and saves that changed since.\n\n"
               "Stays:\n- official games and cores\n- ROMs and other files\n- other MiSTer.ini lines\n- saved DIPs, button maps\n"
               "- the script, cores, backups\n\nGames an older version hid show again.")

# Show status: one read-only page of versions and counts; A saves it, the settings and the Install log to a file
OKC, WARNC, BADC = "ok", "warn", "bad"      # green / yellow / red

def status_rows(st, checks):
    """[(label, value, colour)] with ("#", heading, None) rows: what is installed now"""
    s = st["state"]; sm = s["menus"]; v = V.versions(); m = V.load_manifest(); t = tally(checks)     # what is installed (state), else the count
    when = m.get("installed_at") or ""
    if not when:
        try: when = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(V.ULOG)))
        except OSError: when = ""
    inst = [x for x in ("cw", "ccw") if sm[x]["installed"]]
    rows = [("Script", v.get("script") or "?", None), ("Game data", v.get("data") or "?", None),
            ("Last Install", when[5:] or "never", None if when else WARNC)]      # MM-DD HH:MM: fits the 29-column line
    if inst:
        rows.append(("#", "MENUS (Main, Other)", None))
        for x in inst: rows.append((checks["names"][x].strip("_[] "), f"{sm[x]['games']}, {sm[x].get('other', t[x]['other'])}", None))
        if checks.get("newdir"):
            new = new_games(); rows.append(("New since last", " / ".join(f"{len(new.get(x, []))}" for x in inst), None))
    rows.append(("#", "MODIFIED CORES & FIXES", None))
    rows.append(("Modified cores", str(s.get("modcores_added", 0)), None))
    rows.append(("Game fixes", str(s.get("gamefixes_used", 0)) if inst else "-", None))
    sc = [sm[x]["scaler"] for x in inst]
    rows.append(("Scaler games", " / ".join(map(str, sc)) or "-", None))
    if any(sc): rows.append(("MiSTer.ini block", "OK" if ini_block_ok() else "check", OKC if ini_block_ok() else BADC))
    rows.append(("#", "OTHER", None))
    rows.append(("Rotate", {"cw": "CW", "ccw": "CCW"}.get(st["rot"], "Normal"), None))
    sv = sam_ver()
    rows.append(("Super Attract Mode", "Missing" if sv == "none" else "Found", OKC if sv == "new" else WARNC if sv == "none" else BADC))
    if sv != "none": rows.append(("SAM build", sam_date() or "?", None))
    ms = scanned(checks)
    rows.append(("Missing ROMs", " / ".join(str(len(ms[x])) for x in inst) if ms is not None else "not scanned",
                 (WARNC if any(ms.values()) else OKC) if ms is not None else WARNC))
    return rows

def ini_block_ok():
    """MiSTer.ini holds our block once, both markers"""
    try: text = open(V.INI, encoding="utf-8", errors="replace").read()
    except (OSError, AttributeError): return False
    return text.count(V.MARK_A) == 1 and text.count(V.MARK_B) == 1 and text.index(V.MARK_A) < text.index(V.MARK_B)

def status_text(rows, w=29):
    out = []
    for k, val, _ in rows:
        if k == "#": out.append(("" if not out else "\n") + val); continue
        out.append(k + " " + "." * max(1, w - len(k) - len(val) - 2) + " " + val)
    return "\n".join(out)

def save_report(st, checks, rows):
    """this page, the settings and the last Install log in one file next to the script; its path"""
    p = os.path.join(V.HERE, time.strftime("report_%Y-%m-%d-%H%M.txt"))
    try: log = open(V.ULOG, encoding="utf-8", errors="replace").read()
    except OSError: log = "(no Install log)\n"
    with open(p, "w", encoding="utf-8") as f:
        f.write(status_text(rows, 60) + "\n\nSETTINGS\n" + json.dumps(V.settings(), indent=1, sort_keys=True) + "\n\nINSTALL LOG\n" + log)
    return p

def show_status(scr, st, checks):
    busy(scr, "Reading the status...")
    rows = status_rows(st, checks)
    while True:
        b = ask(scr, "Status", status_text(rows, scr.cols - 4 if not isinstance(scr, Plain) else 40), ["Back", "Save report"])      # dialog() wraps at cols - 4
        if b != 1: return
        try:
            busy(scr, "Saving the report...")
            p = save_report(st, checks, rows)
            ask(scr, "Report saved", f"Saved as\nScripts/vertical_menus/\n{os.path.basename(p)}\n\nThis page, the settings\nand the last Install log.\n\nReport a problem at:\ngithub.com/rtype-cpu/\nMiSTer-TATE/issues", ["OK"])
        except OSError as e: ask(scr, "Report", f"Could not write the report: {e}", ["OK"])

def show_log(scr):
    try: lines = open(V.ULOG, encoding="utf-8", errors="replace").read().splitlines()[-12:]
    except OSError: lines = []
    ask(scr, "Install log", LF_.join(l[5:] for l in lines) or "Nothing logged yet.", ["OK"])

def vline(v=None):
    v = v or V.versions()
    return f"Script {v.get('script') or '?'} / Games {v.get('data') or '?'} / Cores {v.get('cores') or 'none yet'}"

def ver_table(have, lt, unknown="?"):
    """each part the updates know: what this MiSTer has and the latest published (proof it is the latest). Fits the turned screen"""
    rows = [("Script", "script"), ("Game data (game list,\nMRAs, fixes, saves)", "data"), ("Modified cores", "cores")]
    out = []
    for name, k in rows:       # green when installed is the latest; otherwise the latest line is yellow
        h, l = have.get(k) or "", (lt.get(k) or {}).get("version") or ""
        same = bool(h) and h == l; a, b = ("\x01", "\x01") if same else ("", "\x02")      # (Python 3.9: no backslash inside f-string {})
        out.append(f"{name}:\n{a}installed {h or ('not yet' if k == 'cores' else '?')}\n{b}latest {l or unknown}")
    return "\n\n".join(out)

def data_note(u):
    n = [f"{u[k]} {w}" for k, w in (("new_games", "new"), ("changed_games", "changed"), ("removed_games", "removed")) if u.get(k)]
    return f"Game data updated to {u['version']}" + (": " + ", ".join(n) + " games" if n else "") + ". Press Install to apply."

def check_updates(scr):
    """Check for updates (also what Auto-update at start does, without asking). True = the script changed: restart"""
    busy(scr, "Checking for updates...")
    try: r = json.loads(vm("checkupdate"))
    except ValueError: r = {"ok": False, "why": "offline"}
    if not r.get("ok"):
        nr = r.get("why") == "norelease"
        msg = ("No update is published yet. Try again later." if nr else
               "Can't check for updates (offline?). Check the MiSTer's network connection and try again.")
        msg += "\n\n" + ver_table(r.get("have") or V.versions(), {}, "none published" if nr else "can't check")
        ask(scr, "Check for updates", msg, ["OK"]); return False
    have, lt = r["have"], r["latest"]
    if not (r["script"] or r["data"]):
        msg = "Everything is up to date.\n\n" + ver_table(have, lt)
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
        out = vm_live(scr, "Updating " + ("script" if part == "script" else "games"), "update", part)
        try: u = json.loads(next(l for l in out.splitlines() if l.startswith("\x02R"))[2:])
        except (StopIteration, ValueError): u = {"ok": False, "error": out[-300:]}
        if not u.get("ok"):
            ask(scr, "Check for updates", f"The {part} update failed; nothing was changed.\n" + str(u.get("error", "")), ["OK"]); break
        done.append(u)
    for u in done:
        if u["part"] == "data": ask(scr, "Check for updates", data_note(u), ["OK"])
    if any(u["part"] == "script" for u in done):
        ask(scr, "Check for updates", f"The script restarts now with {lt['script']['version']}.", ["OK"]); return True
    if done: return "\x00shown"      # new game data: the menu starts again, so every count uses it
    return False

def auto_update(scr):
    """at start: a short check (a few seconds at most); an update it finds is downloaded with the progress screen (a time limit
    at start: Check for updates has none). The script restarts the menu; new game data too, so every count uses it"""
    if not V.settings().get("auto_update", True): return None
    busy(scr, "Checking for updates...")
    try: r = json.loads(vm("autoupdate", "--check"))
    except ValueError: return None
    if not r.get("ok"): return None
    part = "script" if r.get("script") else "data" if r.get("data") else None
    if not part: return None
    out = vm_live(scr, "Updating script" if part == "script" else "Updating games", "update", part, "--start")
    working(False)      # nothing is asked when the download fails: without this a second copy was told an Install runs (V3)
    try: u = json.loads(next(l for l in out.splitlines() if l.startswith("\x02R"))[2:])
    except (StopIteration, ValueError): u = {"ok": False}
    if not u.get("ok"): return None          # offline or too slow: starts as before (Check for updates tries again)
    if part == "script": busy(scr, f"Updated to {u['version']}. Restarting..."); return "restart"
    return "restart:" + data_note(u)

LF_ = chr(10)

def load_state(st, start=False):
    """what is installed (vm.py state). What update_all changed (vm.py check: seconds on a full card, ~20 s cold) comes after,
    from a second vm.py in the background (check_later), so the menu is on screen at once; until then the menu counts no changes.
    start: the first time, read in this process (no second Python start: ~1 s on the MiSTer); nothing has changed the card yet"""
    st["state"] = V.state(False) if start else json.loads(vm("state", "--quick"))
    if not start: check_later(st)

def check_later(st):
    s = st["state"]
    if s.get("changes", {}).get("later"):
        import threading
        def run():
            try: c = json.loads(vm("check"))
            except ValueError: return
            if st.get("state") is s:
                s["changes"] = c
                try:
                    import fbmenu as F; F.wake()       # the main page shows "update_all changed ..." now, not at the next key
                except Exception: pass
        threading.Thread(target=run, daemon=True).start()

def installed_now(st, checks):
    """after an Install: the ticks are what is installed"""
    forget_help()
    load_state(st); st["saved"] = json.dumps(ticks_of(checks), sort_keys=True); st["base"] = {k: checks[k] for k in COUNTED}

# ---------------------------------------------------------------- list screens (framebuffer)
def list_screen(scr, st, checks, cnt, items, buttons, title, act, xl=None, xd=None, warn=None, win=None, focus0=0):
    """a list like the main menu; act(item, button) returns None to stay, anything else to leave with it.
    win: show that many lines, the list scrolls (^ / v on the first / last line when there is more above / below)"""
    import fbmenu as F
    focus, btn, n = focus0, 0, len(items); xl = xl or {}; win = min(win or n, n); start = 0
    def text_of(it): return xl[it]() if callable(xl.get(it)) else xl.get(it) or label(it, checks, st)
    while True:
        if focus < n: start = max(0, min(start, focus, n - win), focus - win + 1)
        if not F.pending():
            vis = items[start:start + win]; xv = dict(xl)
            if start > 0: xv[vis[0]] = lambda k=vis[0]: text_of(k) + " ^"
            if start + win < n: xv[vis[-1]] = lambda k=vis[-1]: text_of(k) + " v"
            draw_main(scr, st, checks, focus - start if focus < n else win, btn, cnt, items=vis, buttons=buttons, title=title, xl=xv, xd=xd, warn=warn)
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
    list_screen(scr, st, checks, cnt, MODS, ["Back"], "Modified cores and fixes", act)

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
                )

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
            + (f"\n- installed as {st['state']['names'][menu]}" if inst else ""))

def set_name(scr, checks, menu, raw):
    n = raw.strip().rstrip(". ")
    if not n.startswith("_"): n = "_" + n
    other = checks["names"]["ccw" if menu == "cw" else "cw"]
    bad = "Type a name first." if len(n) < 2 else V.name_problem(menu, n, other)
    ours = {x.lower() for x in (V.DIRS[menu], checks["names"][menu], V.load_manifest().get("dirs", {}).get(menu)) if x}
    if not bad and os.path.isdir(os.path.join(V.ROOT, n)) and n.lower() not in ours:     # the card ignores capitals: "_[ Tate CW ]" is this menu's own folder
        bad = f"{n} is already a folder on this MiSTer. Pick another name."
    if bad: ask(scr, "Folder name", bad, ["OK"]); return False
    checks["names"][menu] = n; return True

NEW_DIR = "_New since last Install"     # inside each TATE menu folder
def new_games():
    """{menu: [game names]} an Install now would add to the menus since the last Install's list (vm keeps it in the manifest), {} if none"""
    return V.new_since_install()

def newdir_help(new):
    """New games folder: what it is, how many are in it now, then their names"""
    cw, ccw = len(new.get("cw", [])), len(new.get("ccw", []))
    out = f"- {NEW_DIR[:4]} folder in each menu\n- {cw} CW / {ccw} CCW new games now\n- refilled at each Install"
    for menu in ("cw", "ccw"):
        if new.get(menu): out += f"\f{menu.upper()} new games:\n" + "\n".join(n[:28] for n in new[menu])
    return out

def noorg_help(checks):
    """Hide organized folders (2026-12-16; was the main menu's Organized folders line): unselected builds each menu's _Organized folder"""
    pages = organize_help(checks).split("\f")
    out = "- no _Organized folder\n- by year, maker, system...\n- no games are removed\n- Other: at the top level"
    return out + "".join("\f" + p for p in pages[1:])

def noalt_help(c, checks):
    """Hide alternate versions: what the main lists keep; the alternates stay in the organized folders (a warning when those are off)"""
    out = "- hide _Alternatives\n- no games are removed\n- find them in _Organized"
    if not checks["organize"]: out += "\n\x02- needs _Organized shown"
    return out

def hz50_help(c):
    """Hide 50 Hz games: the counts, then the games by name from page 2 (the help box pages them)"""
    out = f"- {c['cw']['hz50']} CW / {c['ccw']['hz50']} CCW games\n- for 60 Hz-only TVs\n- off: they're in the menus"
    for menu in ("cw", "ccw"):
        ns = sorted(set(c[menu]["hz50names"]))
        if ns: out += f"\f{menu.upper()} 50 Hz games:\n" + "\n".join(n[:28] for n in ns)
    return out

def more_screen(scr, st, checks, cnt):
    adult = tally(dict(checks, noadult=False))
    xl = {"name_cw": lambda: f"CW: {checks['names']['cw']}", "name_ccw": lambda: f"CCW: {checks['names']['ccw']}",
          "names_reset": "Reset folder names", "apply": "Re-run Install now",
          "noadult": lambda: ("[X] " if checks["noadult"] else "[ ] ") + "Hide adult games",
          "no50": lambda: ("[X] " if checks["no50"] else "[ ] ") + "Hide 50 Hz games",
          "noalt": lambda: ("[X] " if checks["noalt"] else "[ ] ") + "Hide alternate versions",
          "noorg": lambda: ("[ ] " if checks["organize"] else "[X] ") + "Hide organized folders",
          "newdir": lambda: ("[X] " if checks["newdir"] else "[ ] ") + "New games folder",
          "autoupd": lambda: ("[X] " if V.settings().get("auto_update", True) else "[ ] ") + "Auto-update at start",
          "authors": "Extra core authors"}
    xd = {"name_cw": lambda: name_help(st, "cw"), "name_ccw": lambda: name_help(st, "ccw"),
          "autoupd": lambda: "- off: only Check for updates\n- saved at once\f" + vline().replace(" / ", "\n"),
          "noadult": lambda: (f"- {adult['cw']['adult']} CW / {adult['ccw']['adult']} CCW games\n"
                              "- from catver.ini, the MRAs\n- and Arcade Organizer data"),
          "no50": lambda: hz50_help(tally(dict(checks, no50=False))),
          "noalt": lambda: noalt_help(tally(dict(checks, noalt=True)), checks),
          "noorg": lambda: noorg_help(checks),
          "newdir": lambda: newdir_help(new_games()),
          "names_reset": f"- CW {V.DIRS['cw']}\n- CCW {V.DIRS['ccw']}",
          "apply": lambda: "- asks first" + ("\n- renames the installed folders" if rename_pending(st, checks) else ""),
          "authors": lambda: f"- {len(set(checks['authors']) | {k for k, v in V.authors_state().items() if v == 'theirs'})} of {len(V.AUTHORS)} added\n- more cores, more games",
          }
    warn = lambda: ("Run Install to rename folders" if rename_pending(st, checks) else
                    "Install applies Hide adult" if checks["noadult"] != st["state"].get("noadult", False)
                    else "Install applies Hide 50 Hz" if checks["no50"] != st["state"].get("no50", True)
                    else "Install applies Hide organized" if bool(checks["organize"]) != bool(st["state"].get("organize"))
                    else "Install applies Hide alternates" if checks["noalt"] != st["state"].get("noalt", True)
                    else "Install applies New folder" if checks["newdir"] != st["state"].get("newdir", True)
                    else "Install applies the authors" if authors_pending(checks)
                    else "")
    def act(it, b):
        if b == "Back": return True
        if it == "apply":
            if do_install(scr, checks, st): installed_now(st, checks)
            return None
        if it == "names_reset": checks["names"] = dict(V.DIRS); return None
        if it == "log": show_log(scr); return None
        if it == "status": show_status(scr, st, checks); return None
        if it == "authors": authors_screen(scr, st, checks, cnt); return None
        if it == "noadult": checks["noadult"] = not checks["noadult"]; return None
        if it == "no50": checks["no50"] = not checks["no50"]; return None
        if it == "noalt": checks["noalt"] = not checks["noalt"]; return None
        if it == "noorg": checks["organize"] = not checks["organize"]; return None
        if it == "newdir": checks["newdir"] = not checks["newdir"]; return None
        if it == "autoupd":
            s = V.settings(); s["auto_update"] = not s.get("auto_update", True); save_settings(scr, s); return None
        name_screen(scr, st, checks, cnt, "cw" if it == "name_cw" else "ccw")
    list_screen(scr, st, checks, cnt, MITEMS, ["Back"], "Advanced options", act, xl, xd, warn)

def authors_pending(checks): return sorted(checks["authors"]) != sorted(k for k, v in V.authors_state().items() if v == "ours")

def authors_screen(scr, st, checks, cnt):
    """Extra core authors: a downloader .ini per selected author, written at Install (selections wait for it, like every line).
    Authors already set up in another downloader .ini show as (*) and are left alone"""
    A = V.AUTHORS; where = V.authors_where(); yours = set(where)
    free = [a for a in A if a[0] not in yours]; on = set(checks["authors"]) - yours
    items = ["auth_all"] + [f"auth{i}" for i in range(len(A))]
    def line(nm, n): return f"{nm} {'.' * max(1, 20 - len(nm) - len(n))} {n}"
    def added(c): return sum(a[c] for a in A if a[0] in on)      # what this script adds (the grey ones are there already)
    def file(a): return os.path.basename(V.auth_file(a[0]))
    xl = {"_stat": lambda: f"Added  CW +{added(3)}  CCW +{added(4)}",
          "auth_all": lambda: ("[#] " if not free else "[X] " if all(a[0] in on for a in free) else "[-] " if any(a[0] in on for a in free) else "[ ] ") + "All authors"}
    xd = {"auth_all": (f"- {len(A)} authors\n- CW +{sum(a[3] for a in A)}, CCW +{sum(a[4] for a in A)} games\n- adds an .ini per author\n- in /media/fat/downloader\n- update_all gets the cores\f"
                       "Install writes one .ini\nfile per selected author\ninto the downloader folder\n(made if it isn't there).\nThen run update_all, and\nInstall again.\f"
                       "Authors already set up\n(in downloader.ini or any\nother downloader .ini) are\nleft as they are.")}
    for i, a in enumerate(A):
        xl[f"auth{i}"] = lambda a=a: ("[#] " if a[0] in yours else "[X] " if a[0] in on else "[ ] ") + line(a[1], f"{a[3]}/{a[4]}")
        xd[f"auth{i}"] = (("\x01- detected as installed\n" if a[0] in yours else "")
                          + f"- CW +{a[3]}, CCW +{a[4]} games\n- {a[5]} cores by {a[2]}\n"
                          + (f"- db {a[0]}" if a[0] in yours else f"- adds downloader/\n  {file(a)}\f- db {a[0]}"))
        XS[f"auth{i}"] = "Already installed" if a[0] in yours else f"{a[1]} by {a[2]}"[:26]
    XS["auth_all"] = "Already installed" if not free else ""
    if not free: xd["auth_all"] = "\x01- all detected as installed\f" + xd["auth_all"].split("\f", 1)[1]
    def act(it, b):
        if b == "Back": return True
        if it == "auth_all" and not free:      # every author is in the user's own downloader .inis (the cabinet, 2026-12-16): say so, not a box that doesn't tick
            ask(scr, "All authors", "Every author was detected\nas already installed.", ["OK"]); return None
        if it == "auth_all":
            full = all(a[0] in on for a in free)
            for a in free: (on.discard if full else on.add)(a[0])
        else:
            a = A[int(it[4:])]
            if a[0] in yours: ask(scr, a[1], f"{a[1]} was detected as already installed.", ["OK"]); return None
            (on.discard if a[0] in on else on.add)(a[0])
        checks["authors"] = sorted(on)
        return None
    warn = lambda: "Install applies the authors" if authors_pending(checks) else ""
    try: list_screen(scr, st, checks, cnt, items, ["Back"], "Extra core authors", act, xl, xd, warn, win=7)
    finally:
        for k in items: XS.pop(k, None)

def name_screen(scr, st, checks, cnt, menu):
    ps = PRESETS[menu]; items = [f"p{i}" for i in range(len(ps))] + ["custom"]
    xl = {"custom": lambda: "( ) Custom" if checks["names"][menu] in ps else f"(*) {checks['names'][menu]}"}
    xd = {"custom": f"- _ first, {V.NAME_MAX} chars at most", "Back": lambda: ""}
    for i, p in enumerate(ps):
        xl[f"p{i}"] = (lambda p=p: ("(*) " if checks["names"][menu] == p else "( ) ") + p)
        xd[f"p{i}"] = "- the default" if not i else (lambda: "")
    def act(it, b):
        if b == "Back": return True
        if it == "custom": return True if name_editor(scr, checks, menu) else None
        return True if set_name(scr, checks, menu, ps[int(it[1:])]) else None
    XS["Back"] = "Keep the current name"
    try: list_screen(scr, st, checks, cnt, items, ["Back"], f"{menu.upper()} folder name", act, xl, xd)
    finally: XS.pop("Back", None)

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

# Remove (2026-12-16): a window of selectable parts, "Remove everything" on top. The menus take their scaler lines,
# modified cores and SAM list with them (a menu without them would show games that don't start); changed settings and
# saves go only with the menus (they are the menus' copies); the script itself goes last and takes everything with it.
def remove_screen(scr, st, checks):
    s = st["state"]; sm = s["menus"]; inst = [m for m in ("cw", "ccw") if sm[m]["installed"]]
    busy(scr, "Reading...")             # at once: keys pressed while it reads are dropped, not taken by the window below
    c = json.loads(vm("cfgcheck")); ncfg = sum(c[m]["changed"] for m in c)      # also those an earlier Remove kept: removable later
    flush_keys()
    nauth = sum(1 for v in V.authors_state().values() if v == "ours")
    parts = [k for k, on in (("rm_menus", inst), ("rm_cfg", ncfg), ("rm_auth", nauth), ("rm_script", True)) if on]
    sel = {"rm_menus": bool(inst), "rm_cfg": False, "rm_auth": False, "rm_script": False}
    def fix(k):        # keep the choices consistent
        if k == "rm_script" and sel["rm_script"]:
            for p in parts: sel[p] = True        # no script left to remove the rest later
        if k == "rm_cfg" and sel["rm_cfg"]: sel["rm_menus"] = True       # the saves are the menus' own copies
        if k == "rm_menus" and not sel["rm_menus"]: sel["rm_cfg"] = sel["rm_script"] = False
        if k == "rm_auth" and not sel["rm_auth"]: sel["rm_script"] = False
    if isinstance(scr, Plain):
        names = {"rm_menus": "TATE menus", "rm_cfg": "Changed settings, saves", "rm_auth": f"Core author .inis ({nauth})", "rm_script": "The script itself"}
        print("\n== Remove ==\n" + "\n".join(f" {i + 1}  {names[p]}" for i, p in enumerate(parts)) + "\n a  Remove everything")
        k = input("Remove which (numbers, a = all, Enter = cancel): ").strip().lower()
        if not k: return None
        for p in (parts if k == "a" else [parts[int(x) - 1] for x in k.replace(",", " ").split() if x.isdecimal() and 0 < int(x) <= len(parts)]):
            sel[p] = True; fix(p)
        sel["rm_menus"] = sel["rm_menus"] and bool(inst)
    else:
        mark = lambda k: "[X] " if sel[k] else "[ ] "
        xl = {"rm_all": lambda: ("[X] " if all(sel[p] for p in parts) else "[-] " if any(sel[p] for p in parts) else "[ ] ") + "Remove everything",
              "rm_menus": lambda: mark("rm_menus") + "TATE menus (" + " + ".join(m.upper() for m in inst) + ")",
              "rm_cfg": lambda: mark("rm_cfg") + "Changed settings, saves",
              "rm_auth": lambda: mark("rm_auth") + f"Core author .inis ({nauth})", "rm_script": lambda: mark("rm_script") + "The script itself",
              "_stat": lambda: "Select what to remove"}
        xd = {"rm_all": "- a complete uninstall",
              "rm_menus": "- " + "\n- ".join(f"{s['names'][m]} {sm[m]['games']}" for m in inst) + " games\n- with their scaler lines,\n  modified cores, SAM list",
              "rm_cfg": (f"- {ncfg} changed since Install\n- not selected: they stay\n  for a reinstall\n- selected: deleted, with\n  a backup" if inst else
                         f"- {ncfg} kept by a Remove\n- selected: deleted, with\n  a backup"),
              "rm_auth": f"- {nauth} rt-tate_*.ini files\n  in the downloader folder\n- the cores they brought\n  stay on the MiSTer\n- other .ini files stay",
              "rm_script": "\x02- remove rt-tate-setup\n\x02- and its folder",
              "Remove": "- remove what is selected", "Cancel": "- close, remove nothing"}
        XS.update(rm_all="", rm_menus="Folders, links, copies", rm_cfg="Options and high scores", rm_auth="Only rt-tate_*.ini files", rm_script="")
        def act(it, b):
            if b: return b
            if it == "rm_all":
                full = all(sel[p] for p in parts)
                for p in parts: sel[p] = not full
            else: sel[it] = not sel[it]; fix(it)
            return None
        try: r = list_screen(scr, st, checks, lambda: tally(checks), ["rm_all"] + parts, ["Remove", "Cancel"], "Remove", act, xl, xd,
                             lambda: "Removes rt-tate-setup too" if sel["rm_script"] else "", focus0=1)      # on the first part, not on Remove everything
        finally:
            for k in ("rm_all", "rm_menus", "rm_cfg", "rm_auth", "rm_script"): XS.pop(k, None)
        if r != "Remove": return None
    if not any(sel[p] for p in parts): ask(scr, "Remove", "Select something to remove first.", ["OK"]); return None
    if sel["rm_script"] and ask(scr, "Remove everything", "This removes the menus and the script itself.\n\nRemove everything?", ["Yes", "No"]) != 0: return None
    args = (["menus"] if sel["rm_menus"] or sel["rm_cfg"] else []) + (["--delete-cfg"] if sel["rm_cfg"] else []) + (["authors"] if sel["rm_auth"] else []) + (["script"] if sel["rm_script"] else [])
    out = vm_live(scr, "Removing", "uninstall", *args)
    if not sel["rm_script"]: load_state(st); checks.clear(); checks.update(init_checks(st)); forget_help()
    ask(scr, "Removed", outcome("Remove", out) if out else "Nothing was installed.", ["OK"])
    return "gone" if sel["rm_script"] and _last_rc[0] == 0 else "done"

def confirm_exit(scr, st, checks):
    """Exit and Esc/B leave at once and never install: ticks not installed are dropped (2026-12-16)"""
    return True

def restart(scr, note=None):
    if note: os.environ["VM_DATA_NOTE"] = note       # shown by the new process (the game data note)
    scr.close(); os.execv(sys.executable, [sys.executable, os.path.join(HERE, "ui.py")] + sys.argv[1:])

# ---------------------------------------------------------------- plain text (no framebuffer)
def plain_list(title, items, checks, st, extra):
    print(f"\n== {title} ==")
    for i, it in enumerate(items): print(f" {i}  {label(it, checks, st) if not it.startswith('name_') else it}")
    print(extra)
    return input("Choice: ").strip().lower()

def plain_more(scr, st, checks):
    onoff = lambda k: "on" if checks[k] else "off"
    while True:
        au = "on" if V.settings().get("auto_update", True) else "off"
        print(f"\n== Advanced options ==\n 1  CW folder: {checks['names']['cw']}\n 2  CCW folder: {checks['names']['ccw']}\n 3  Reset folder names\n"
              f" 4  {NAMES['noalt']}: {onoff('noalt')}\n o  {NAMES['noorg']}: {'off' if checks['organize'] else 'on'}\n 5  {NAMES['noadult']}: {onoff('noadult')}\n 6  {NAMES['no50']}: {onoff('no50')}\n"
              f" 7  {NAMES['newdir']}: {onoff('newdir')}\n 8  Auto-update at start: {au}\n 9  {NAMES['status']}\n a  {NAMES['authors']}\n"
              f" (Install applies the changes)\n b  Back\n{vline()}")
        if rename_pending(st, checks): print("Run Install to rename folders")
        k = input("Choice: ").strip().lower()
        if k in ("1", "2"):
            menu = "cw" if k == "1" else "ccw"
            set_name(scr, checks, menu, input(f"New {menu.upper()} folder name ({NAME_RULES}): "))
        elif k == "3": checks["names"] = dict(V.DIRS)
        elif k == "o": checks["organize"] = not checks["organize"]
        elif k in ("4", "5", "6", "7"): x = ("noalt", "noadult", "no50", "newdir")[int(k) - 4]; checks[x] = not checks[x]
        elif k == "8": s = V.settings(); s["auto_update"] = au == "off"; save_settings(scr, s)
        elif k == "9": show_status(scr, st, checks)
        elif k == "a": plain_authors(checks)
        elif k in ("b", "x", ""): return

def plain_authors(checks):
    """Extra core authors in the text menu (L16): as authors_screen, by number"""
    A = V.AUTHORS; yours = set(V.authors_where())
    while True:
        on = set(checks["authors"]) - yours
        print("\n== Extra core authors ==")
        for i, a in enumerate(A):
            print(f" {i + 1:2}  {'[#]' if a[0] in yours else '[X]' if a[0] in on else '[ ]'} {a[1]} by {a[2]}: CW +{a[3]}, CCW +{a[4]}")
        print(" [#] already installed\n (Install applies the authors)\n b  Back")
        k = input("Choice: ").strip().lower()
        if k.isdecimal() and 0 < int(k) <= len(A):
            a = A[int(k) - 1]
            if a[0] in yours: print(f"{a[1]} was detected as already installed."); continue
            (on.discard if a[0] in on else on.add)(a[0]); checks["authors"] = sorted(on)
        elif k in ("b", "x", ""): return

# ---------------------------------------------------------------- main
PIDF = os.path.join(HERE, ".ui.pid")
_WORK = [None]
def working(on):
    """held from the start of an Install, Remove or update until the next question, so its results (the ticks) are saved
    before a second copy may end this one (seventh pass, U2)"""
    try:
        import fcntl
        if on and not _WORK[0]:
            f = open(os.path.join(HERE, ".ui.busy"), "a"); fcntl.flock(f, fcntl.LOCK_EX); _WORK[0] = f
        elif not on and _WORK[0]: _WORK[0].close(); _WORK[0] = None
    except (ImportError, OSError): pass

def one_copy():
    """an older copy of this menu still running (a core was loaded while it was open, then the Scripts menu started it again):
    it is ended, so two copies never share the keys and the screen. While it installs, removes or updates, this copy
    leaves at once instead (seventh pass, U2): ending it then would lose what it saves at its end"""
    try: pid = int(open(PIDF).read().split()[0])
    except (OSError, ValueError, IndexError): pid = 0
    def alive(p):
        try: return b"ui.py" in open(f"/proc/{p}/cmdline", "rb").read()
        except OSError: return False
    if pid and pid != os.getpid() and alive(pid):
        try:
            import fcntl
            with open(os.path.join(HERE, ".ui.busy"), "a") as bz:
                try: fcntl.flock(bz, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(bz, fcntl.LOCK_UN)
                except OSError:
                    print("This script is already running and still installing.\nStart it again once that is done.", flush=True)
                    time.sleep(5); sys.exit(0)
            with open(os.path.join(HERE, ".lock"), "a") as lk:
                try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    print("The other copy of this script is still installing: waiting for it...", flush=True)
                    fcntl.flock(lk, fcntl.LOCK_EX)
                fcntl.flock(lk, fcntl.LOCK_UN)
        except ImportError: pass
        import signal
        for sg, wait in ((signal.SIGTERM, 50), (signal.SIGKILL, 20)):
            try: os.kill(pid, sg)
            except OSError: break
            for _ in range(wait):
                if not alive(pid): break
                time.sleep(0.1)
            if not alive(pid): break
    try: V.put_atomic(PIDF, str(os.getpid()))
    except OSError: pass

def main():
    one_copy()
    stopped = []
    def stop(sig, frame): stopped.append(sig); raise SystemExit(128 + sig)     # ended from outside: the screen and console are put back
    import signal
    for sg in (signal.SIGTERM, signal.SIGHUP): signal.signal(sg, stop)
    s = V.settings(); scr = open_screen(s["menu_rot"])
    try:
        busy(scr, "Starting...", 0, 2, step="Reading what is installed")       # something on screen at once (it was black for seconds)
        note = os.environ.pop("VM_DATA_NOTE", None) or auto_update(scr)
        if note == "restart": restart(scr)
        if note and note.startswith("restart:"): restart(scr, note[len("restart:"):])
        if note == "\x00shown": note = None        # Check for updates showed it before the restart
        st = {"rot": s["menu_rot"]}; load_state(st, start=True)
        checks = init_checks(st); st["checks"] = checks
        kept = os.environ.pop("VM_KEEP_CHECKS", None)      # restarted after a failed Install that updated the game data
        if kept:
            try: checks.update({k: v for k, v in json.loads(kept).items() if k in checks})
            except ValueError: pass
        busy(scr, "Starting...", 1, 2, step="Counting games"); tally(checks)
        cnt = lambda: tally(checks); focus, btn = 0, 0     # "Rotate this menu" starts highlighted
        vm("started")       # the menu came up: a script update needs no rollback
        warm = [not isinstance(scr, Plain)]
        if not warm[0]: check_later(st)
        if note: ask(scr, "Game data", note, ["OK"])
        o = st["state"].get("other_tool")
        if o:      # another TATE tool flips the original games: say so once at the start (Install's list repeats it)
            ask(scr, "Warning", V.OTHER_WARN + (f"\n\n{o['games']} TATE games share its settings files." if o["games"] else ""), ["OK"])
        while True:
            if isinstance(scr, Plain):
                print("\n" + status_line(st, checks))
                if pending(st, checks): print("Changes not installed yet")
                print("Installed" if any(st["state"]["menus"][m]["installed"] for m in ("cw", "ccw")) else "Not installed")
                k = plain_list("Setup", ITEMS, checks, st, " i  Install   r  Remove   x  Exit")
                if k.isdecimal() and int(k) < len(ITEMS): focus = int(k)
                elif k in ("i", "r", "x"): focus, btn = len(ITEMS), "irx".index(k)
                else: continue
            else:
                import fbmenu as F
                if not F.pending(): draw_main(scr, st, checks, focus, btn, cnt())
                if warm[0]: warm[0] = False; check_later(st); warm_up(checks)
                raw = F.read_key(wake=True)
                if raw == F.WAKE: continue          # update_all's changes came in: drawn again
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
                s = V.settings(); s["menu_rot"] = st["rot"] = ROT_NEXT.get(st["rot"], "cw"); save_settings(scr, s)
                if st["rot"] in ("cw", "ccw") and not st.get("hand_menus"):      # the menu for this turn ticked, the other not, until the user ticks one by hand
                    checks["cw"], checks["ccw"] = st["rot"] == "cw", st["rot"] == "ccw"
                if hasattr(scr, "turn"): scr.turn(st["rot"])       # the same screen turned (HDMI: the page size stays as it is)
                else: scr.close(); scr = open_screen(st["rot"])
            elif it == "mods":
                if isinstance(scr, Plain):
                    while True:
                        k = plain_list("Modified cores and fixes", MODS, checks, st, " b  Back")
                        if k.isdecimal() and int(k) < len(MODS):
                            if MODS[int(k)] == "fbflips" and not checks["modcores"]: print("Needs Modified core files")     # as on the screen (L16)
                            else: checks[MODS[int(k)]] = not checks[MODS[int(k)]]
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
                        if k.isdecimal() and int(k) < len(UITEMS): checks[UITEMS[int(k)]] = not checks[UITEMS[int(k)]]
                        elif k == "l": show_log(scr)
                        elif k in ("b", "x", ""): break
                else: update_screen(scr, st, checks, cnt())
            elif it == "more":
                if isinstance(scr, Plain): plain_more(scr, st, checks)
                else: more_screen(scr, st, checks, cnt())
            elif it == "checkupd":
                r = check_updates(scr)
                if r: restart(scr, r if isinstance(r, str) and r != "\x00shown" else None)      # the data note was shown already
            elif it:
                if it != "sam" or sam_menu(st): checks[it] = not checks[it]      # greyed out with Rotate on Normal
                if it in ("cw", "ccw") and not st.get("hand_menus"):      # Rotate leaves the menu ticks alone from now on, also next time
                    st["hand_menus"] = True; s = V.settings(); s["menus_by_hand"] = True; save_settings(scr, s)
            elif BUTTONS[btn] == "Exit":
                if confirm_exit(scr, st, checks): break
                load_state(st)
            elif BUTTONS[btn] == "Install":
                if do_install(scr, checks, st):
                    installed_now(st, checks)
            elif BUTTONS[btn] == "Remove":
                if remove_screen(scr, st, checks) == "gone": break      # the script removed itself: nothing left to run
    except (KeyboardInterrupt, EOFError): pass       # text menu: Ctrl-C or the end of the input
    finally:
        w = None if isinstance(scr, Plain) or stopped else launcher()
        scr.close(BYE if w else None)
        try: os.remove(PIDF) if open(PIDF).read().split()[0] == str(os.getpid()) else None
        except (OSError, IndexError): pass
        if w: back_to_menu(w)

if __name__ == "__main__":
    main()
