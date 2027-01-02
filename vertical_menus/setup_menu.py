#!/usr/bin/env python3
"""Menu for rt-tate-setup.sh: a short main menu (the screen's turn, Options), a button at the end of every line,
what the highlighted line does under it, Install / Remove / Exit and a line of key hints, in one of the art styles of fbart.py.
Drawn on the framebuffer, turned as chosen with "Screen" (kept in settings.json);
falls back to plain console text without a framebuffer (or with VM_PLAIN=1)."""
import json, os, random, re, signal, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from starting import MARK, PIDF, mark_aside
import vm as V
import arcade as A
import arcade_open
import safe_restart
import fbsheet as S

VM = [sys.executable, "-m", "vm"]      # run in HERE: as a module Python keeps it compiled (as a file it compiles it at every call, ~1 s on the MiSTer)
def vm(*a, ticks=None, behind=False):
    """vm.py's answer. behind: at the lowest priority, the menu comes first"""
    env = dict(os.environ)
    if ticks is not None: env["VM_TICKS"] = json.dumps(ticks)
    r = subprocess.run(VM + list(a), cwd=HERE, capture_output=True, text=True, env=env, preexec_fn=(lambda: os.nice(19)) if behind else None)
    return (r.stdout + r.stderr).strip()

AFTER = .88      # an Install's own part of the bar; what the setup does after it (vm_live's after) is the rest
def vm_live(scr, title, *a, ticks=None, draw=None, after=None):
    """vm.py with the progress screen: its "\x01P done total step" lines move the bar (never backwards), "\x01L" (the checklist)
    and "\x01I key" (the current line) draw the checklist (draw(state) instead of jobs_page when given), the rest is its report. A reader thread, so the
    elapsed time still moves during a long quiet step. after: work that belongs to the checklist's last line, done here once vm.py is through:
    after(its output) runs in a thread, so the clock and the bar go on. Between "\x01C 1" and "\x01C 0" B ends it: vm.py has changed nothing yet"""
    import threading, queue
    stop_helper()      # the card and the processor are this job's
    env = dict(os.environ, VM_PROGRESS="1", PYTHONUNBUFFERED="1")
    if ticks is not None: env["VM_TICKS"] = json.dumps(ticks)
    working(True)       # until the next question: a second copy started meanwhile leaves this one alone
    show = draw or (lambda st: jobs_page(scr, title, st))
    p = subprocess.Popen(VM + list(a), cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=env, bufsize=1)
    q = queue.Queue()
    def reader():
        for line in p.stdout: q.put(line)
        q.put(None)
    threading.Thread(target=reader, daemon=True).start()
    out = []; st = {"f": 0.0, "step": "Starting", "items": None, "cur": -1, "probs": 0, "t0": time.monotonic(), "log": [], "spin": 0, "done": False, "cancel": ""}
    drawn = rest = 0.0; share = AFTER if after else 1.0; show(st)
    while True:
        try: line = q.get(timeout=0.2 if st["cancel"] == "can" else 1)
        except queue.Empty: line = ""
        if line is None: break
        if st["cancel"] == "can" and pressed_back(scr): p.send_signal(signal.SIGUSR1); st["cancel"] = "asked"
        elif not line and time.time() - drawn < 1: continue
        if line.startswith("\x01P "):
            f = line.rstrip("\n").split(" ", 3) + [""]
            try: st["f"] = max(st["f"], share * min(1.0, int(f[1]) / max(1, int(f[2]))))
            except ValueError: continue
            st["step"] = f[3]
            if f[3] == "Done" and st["items"] and not after: st["cur"] = len(st["items"]); st["done"] = True      # every line ticked off before the Done window
        elif line.startswith("\x01L "):
            try: st["items"] = json.loads(line[3:]) or None; st["cur"] = -1; st["f"] = 0.0     # a new checklist (Install after a game data download): its own bar
            except ValueError: pass
        elif line.startswith("\x01I "):
            keys = [k for k, _ in st["items"] or []]; k = line[3:].strip()
            if k in keys: st["cur"] = max(st["cur"], keys.index(k))
        elif line.startswith("\x01C "):
            if line[3:4] == "1": flush_keys(); st["cancel"] = "can"      # what was pressed before the screen offers it doesn't count
            else: st["cancel"] = ""
        elif line.startswith("\x01G "):
            g = line[3:].rstrip("\n").split(" ", 1) + [""]; st["log"] = (st["log"] + [(g[0], g[1])])[-40:]
        elif line:
            out.append(line)
            if ERR.search(line): st["probs"] += 1
        if time.time() - drawn < rest: continue
        st["spin"] += 1; rest = draw_rest(scr, show, st); drawn = time.time()
    p.wait(); _last_rc[0] = p.returncode
    if after and p.returncode == 0: run_after(scr, st, after, "".join(out), show); out = [re.sub(r"^(Install took ).*", lambda m: m.group(1) + V.mmss(time.monotonic() - st["t0"]), l) for l in out]
    if st["items"] and p.returncode == 0 and not isinstance(scr, Plain): st["cur"] = len(st["items"]); st["done"] = True; st["f"] = 1.0; show(st)
    flush_keys()        # keys pressed while it ran: dropped, not acted on in the next window
    return "".join(out).strip()

def draw_rest(scr, show, st):
    """draw the progress screen; how long to leave it then. The MiSTer has two slow cores, so what is drawn is taken from
    the work: a tenth of the time at most"""
    t = time.thread_time(); show(st)
    return 0.0 if isinstance(scr, Plain) else min(1.0, max(.25, 9 * (time.thread_time() - t)))

def run_after(scr, st, work, out, show):
    """vm_live's last line: the work in a thread, the screen drawn meanwhile. What goes wrong in it is raised here"""
    global _progress
    st["cur"] = len(st["items"] or []) - 1; st["step"] = ""; st["f"] = AFTER; bad = []
    def bar(n, total): st["f"] = max(st["f"], AFTER + (1 - AFTER) * n / max(1, total))
    def run():
        try: work(out)
        except Exception as e: bad.append(e)
    was, _progress = _progress, bar
    t = threading.Thread(target=run, daemon=True); t.start()
    try:
        while t.is_alive(): st["spin"] += 1; t.join(1 if isinstance(scr, Plain) else max(.5, draw_rest(scr, show, st)))
    finally: _progress = was
    if bad: raise bad[0]

def pressed_back(scr):
    """B among the keys that came while a job runs; the others are dropped"""
    if isinstance(scr, Plain): return False
    import fbmenu as F
    while F.pending():
        if F.read_key(timeout=0) in F.KEY_BACK: return True
    return False

def marked(out, mark):
    """what follows vm.py's marked line (None: no such line), and the output without that line"""
    lines = out.splitlines(); found = [l for l in lines if l.startswith(mark)]
    return (found[-1][len(mark):] if found else None), "\n".join(l for l in lines if not l.startswith(mark))

def result_of(out):
    """a command's result as vm.py marks it (see vm.RESULT), or None when it never got that far"""
    r, _ = marked(out, V.RESULT)
    try: return json.loads(r) if r else None
    except ValueError: return None

_plain_item = [None]
def plain_step(st):
    """the text menu's progress: one line per step"""
    items, cur = st["items"] or [], st["cur"]
    if 0 <= cur < len(items) and cur != _plain_item[0]: _plain_item[0] = cur; print(f"  [{int(100 * st['f']):>3}%] {items[cur][1]}", flush=True)

LOGCOL = {"add": (0x55FF55, "+ "), "same": (0xA8A8A8, "  "), "old": (0xA8A8A8, "- "), "del": (0xFF5555, "- "), "org": (0x00A800, "+ "), "core": (0x55FF55, "\u221a "),
          "ok": (0x55FF55, "\u221a ")}
JOB_SHORT = {"Removing modified cores": "Removing cores", "Removing .ini settings": "Removing .ini lines", "Removing organized folders": "Removing organized"}
def job_lines(items, w):
    """the checklist's lines, at most w characters: a job done for both menus says which, and one that gets too long has a shorter name (for both menus alike)"""
    menu = [k.split(":")[-1] if k.split(":")[-1] in V.DIRS and k.split(":")[:-1] not in (["build"], ["rm"]) else "" for k, _ in items]
    both = len(set(menu) - {""}) > 1; tail = [f" ({m.upper()})" if m and both else "" for m in menu]
    names = [re.sub(r"^(Building|Removing) _", r"\1 ", t) for _, t in items]       # a folder as the MiSTer's menu shows it
    long = {t for t, e in zip(names, tail) if len(t + e) > w}
    return [(JOB_SHORT.get(t, t) if t in long else t)[:w - len(e)] + e for t, e in zip(names, tail)]

def jobs_page(scr, title, st):
    """the Install / Remove screen: a line per job (a tick when done, the running one white with its count, the waiting ones grey),
    one bar for all of it, then a live log of the games and files as they go; a yellow problem count; "Don't turn off the MiSTer".
    More jobs than fit: the list moves along with the running one"""
    import fbmenu as F
    if isinstance(scr, Plain): return plain_step(st)
    items = st["items"] or [("", st["step"] or "Starting")]; cur = st["cur"] if st["items"] else 0; n = len(items); W, R = scr.cols, scr.rows
    F.panel(scr, title, V.mmss(time.monotonic() - st["t0"]), F.WHITE)
    cnt = re.search(r"([\d,.]+) (?:/|of) ([\d,.]+)( MB)?$", st["step"] or ""); lines = job_lines(items, W - 4)
    last = R - 1 - bool(st["probs"])                # the row after the log
    show = min(n, last - 3); top = max(0, min(n - show, cur - show * 2 // 3)); y = 1 + min(.5, (last - 3 - show) / 2)
    for i in range(top, top + show):
        fin = st["done"] or i < cur; run = i == cur and not fin; t = lines[i]
        scr.text(1, y, "\u221a" if fin else "|/-\\"[st["spin"] % 4] if run else "", 0x55FF55 if fin else F.HEAD)
        scr.text(3, y, t, F.WHITE if run else F.HELP if fin else S.SOFT)
        if run and cnt:
            try: part = f"{int(100 * min(.99, float(cnt.group(1).replace(',', '')) / max(1e-9, float(cnt.group(2).replace(',', ''))))):>3}%"
            except ValueError: part = ""
            wide = 2 * len(cnt.group(2)) + len(cnt.group(0)) - len(cnt.group(1)) - len(cnt.group(2))      # at its longest: a job doesn't change from the count to % halfway
            v = cnt.group(0) if 4 + len(t) + wide < W else part if 3 + len(t) + len(part) < W else ""; scr.text(W - 1 - len(v), y, v, F.HEAD)
        y += 1
    y += min(.5, max(0, last - 2 - y)); f = 1.0 if st["done"] else min(st["f"], 0.99)
    scr.text(1, y, "TOTAL", F.WHITE); scr.box(7, y + .1, W - 6, y + .9, 0x303030)
    if f > 0: scr.box(7, y + .1, 7 + (W - 13) * f, y + .9, 0x00A800 if st["done"] else F.METER)
    scr.text(W - 5, y, f"{int(100 * f):>3}%", F.WHITE); y += 1
    y += min(.5, max(0, last - 1 - y)); room = int(last - y + .01)
    for j, (kind, txt) in enumerate(st["log"][-room:] if room > 0 else []):
        col, mark = LOGCOL.get(kind, (F.HELP, "  ")); scr.text(1, y + j, (mark + txt)[:W - 2], col)
    if st["probs"]: scr.text(1, R - 2, f"{st['probs']} problem{'s' if st['probs'] > 1 else ''} so far"[:W - 2], F.YEL)
    if st.get("cancel") == "can": F.hint_bar(scr, [("B", "cancel")])
    else: scr.text(1, R - 1, ("Cancelling..." if st.get("cancel") else "Don't turn off the MiSTer")[:W - 2], F.YEL)
    scr.flush()

_last_rc = [0]
ERR = re.compile(r"\w*Error\b|\berror:|failed|Could not|can't apply|SystemExit", re.I)
EXC = re.compile(r"^[\w.]*(Error|Exception|Exit|Interrupt)\b")      # the last line of a Python error: what went wrong

def storage_error(text):
    """the storage errors a MiSTer can run into: ([what happened], [what to do]), or None"""
    if re.search(r"Errno 28\b|No space left", text): return ["The storage is full."], ["- free some space"]
    if re.search(r"Errno 30\b|Read-only file system", text): return ["The storage can't be written (read-only)."], ["- restart the MiSTer", "- if it stays, check the storage"]
    if re.search(r"Errno 5\b|Input/output error", text): return ["The storage gave a read or write error."], ["- check the storage"]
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
        elif l and ERR.search(l) and not l.startswith(('File "', "WARNING")): out.append(l)
        i += 1
    return list(dict.fromkeys(out))

ISSUES = "github.com/rtype-cpu/MiSTer-TATE/issues"
def kept_report(what, report):
    """the whole report in last_<what>.txt next to the script, for a bug report: the lines that say where it is ([] when it can't be written)"""
    f = f"last_{what.lower()}.txt"
    try:
        with open(os.path.join(HERE, f), "w") as o: o.write(report + "\n")
    except OSError: return []
    return ["- whole report: Scripts/vertical_menus/" + f]

def took(lines): return next((m.group(1) for m in (re.match(r"(?:Install|Remove) took (.*)", l) for l in lines) if m), "")

def shown_dir(name): return name.lstrip("_")      # as the MiSTer's menu shows a folder

def settings_changed(was, checks):
    """[(name, its new setting)]: what this Install changed in the setup's settings. was: ticks_of the Install before"""
    now = ticks_of(checks); a, b = was["ticks"], now["ticks"]; mode = mode_of(checks); only = mode == "only"; onoff = lambda v: "on" if v else "off"; out = []
    if mode_of(a) != mode: out.append(("Mode", MODES[mode]))
    if [a[m] for m in ("cw", "ccw")] != [b[m] for m in ("cw", "ccw")] and (mode_of(a) == "only") == only: out.append(("List" if only else "Folders", " + ".join(m.upper() for m in ("cw", "ccw") if b[m]) or "none"))
    if a.get("arcade_hdmi") != b.get("arcade_hdmi"): out.append((NAMES["arcade_hdmi"], screen_type(checks["arcade_hdmi"], auto_screen(checks))))
    for k, v in b.items():
        if a.get(k, False) == v or k in ("cw", "ccw", "arcade", "arcade_only", "arcade_hdmi", "hide", "boot") or only and k in ("sam", "newdir"): continue
        out.append((NAMES[k], A.PICKS[k][v] if k in A.PICKS else minutes(v) if k in TIMERS else ("all" if v else "main") if k == "arcade_all" else onoff(v)))
    if not only:
        if bool(was["organize"]) != bool(now["organize"]): out.append((NAMES["noorg"], onoff(not now["organize"])))
        out += [(f"{m.upper()} folder", shown_dir(now["names"][m])) for m in ("cw", "ccw") if was["names"].get(m) != now["names"].get(m)]
    return out + [(x[1], onoff(x[0] in now["authors"])) for x in V.authors() if (x[0] in was["authors"]) != (x[0] in now["authors"])]

def install_rows(checks, report, saved, held=False, arcade=None, changed=()):
    """Install finished: (the page, its Details). The page has the result and what is left to do, Details the numbers and how things work.
    held: TATE Arcade is off only because no ROMs were found. arcade: arcade_rows()'s two parts, when TATE Arcade is on or was. changed: settings_changed()"""
    lines = [l.strip() for l in report.splitlines()]; errs = report_errors(lines); todo, about = arcade or ([], [])
    warns = [l[len("WARNING:"):].strip() for l in dict.fromkeys(lines) if l.startswith("WARNING")]; bad = len(errs) + len(warns)
    page = [(f"! Installed, {bad} problem{'s' * (bad > 1)}", S.WARN) if bad else ("\u221a Installed, no errors", S.OK)]
    if bad: page += [{"gap": .5}, {"h": "PROBLEMS"}] + [("- " + w, S.WARN) for w in warns] + [("- " + e, S.BAD) for e in errs] + saved + ["- report it at " + ISSUES]
    rows = [{"k": "Time", "v": took(lines)}] * bool(took(lines))
    if changed: rows += [{"gap": .5}, {"h": "SETTINGS CHANGED"}] + [{"k": k, "v": v} if len(k + v) < 25 else f"- {k}: {v}" for k, v in changed]
    gone = []; games = {}; miss = {}; away = {}; on = []; M = ""; maps = []; back = wait = 0; none = False; only = mode_of(checks) == "only"
    for l in lines:
        m = re.match(r"(.+): (\d+) already (CW|CCW), (\d+) by settings, (\d+) via modified cores$", l)
        if m:
            up, bs, cu = int(m.group(2)), int(m.group(4)), int(m.group(5)); M = m.group(3); on.append(m.group(1)); games[M] = up + bs + cu
            rows += [{"gap": .5}, {"h": f"{M} LIST" if only else f"{M} FOLDER"}, {"k": "Games", "v": f"{up + bs + cu:,}"}, {"k": f"{M} already", "v": f"{up:,}"},
                     {"k": "By settings", "v": f"+{bs:,}"}, {"k": "By modified cores", "v": f"+{cu:,}"}]
        m = re.match(r"(?:Other folder|Not in the list): \d+ games \((\d+) with missing ROMs", l)
        if m: miss[M] = int(m.group(1))
        m = re.match(r"(\d+) games kept: their ROMs are on a drive", l)
        if m: away[M] = int(m.group(1))
        none = none or l.startswith("No ROMs found")
        m = re.match(r"(_.+): removed \d+ files$", l)
        if m: gone.append((f"{shown_dir(m.group(1))} removed", S.BAD))
        m = re.match(r"(\d+) settings and save files changed since Install: deleted", l)
        if m: rows.append(f"- {m.group(1)} changed settings and saves deleted, a backup is kept")
        m = re.match(r"button maps (set aside|put back|left): (\d+)", l)
        if m: maps.append({"k": {"set aside": "Set aside", "put back": "Put back", "left": "Left: no main map"}[m.group(1)], "v": m.group(2)})
        m = re.match(r"changed settings (put back|kept until their games return): (\d+)$", l)
        if m and m.group(1) == "put back": back += int(m.group(2))
        elif m: wait += int(m.group(2))
        m = re.match(r"Game data updated to (\S+?):? ?", l + " ")
        if m: rows += [{"gap": .5}, f"- game data {m.group(1)} came first: the newer modified cores need it"]
    new = new_games() if checks.get("newdir") and on else {}; names = list(dict.fromkeys(n for M in ("cw", "ccw") for n in new.get(M, [])))
    def each(what, n, **o): return [{"k": what + f", {M}" * (len(games) > 1), "v": f"{v:,}", **o} for M, v in n.items()]
    page += [{"gap": .5}, *gone, *each("Games in your list" if only else "Games", games)] + [{"k": "New games", "v": f"{len(names):,}"}] * bool(names) + [{"k": "Settings changed", "v": f"{len(changed):,}"}] * bool(changed)
    if none: page += [("! No ROMs found", S.WARN), "- run update_all, or connect their drive", "- then Install again"] + ["- TATE Arcade stays off: with ROMs here, pick it under Mode"] * bool(held)
    else: page += each("Missing ROMs", miss, c=S.WARN)
    if away: page += each("ROM drive away", away, c=S.WARN) + ["- connect the drive to play them"]
    if any(re.match(r"downloader: added \d+ core author", l) for l in lines): page += [{"gap": .5}, "- run update_all for the new core authors", "- then Install again for their games"]
    page += [{"gap": .5}] * bool(todo) + todo
    if on and not only and not arcade: page += [{"gap": .5}, "In MiSTer's menu:"] + [("  " + shown_dir(d), S.OK) for d in on]
    rows += about
    if maps: rows += [{"gap": .5}, {"h": "BUTTON MAPS"}, *maps]
    if back or wait: rows += [{"gap": .5}, {"h": "CHANGED SETTINGS"}, {"k": "Put back", "v": f"{back:,}"}]
    if wait: rows += [{"k": "Waiting for their games", "v": f"{wait:,}"}, "- put back when Install lists them again"]
    if none: rows += [{"gap": .5}, {"h": "MISSING ROMS"}, "- none found: every game stays in the list"]
    elif miss: rows += [{"gap": .5}, {"h": "MISSING ROMS"}] + [{"k": f"{M}: left out" if only else f"{M}: moved to Other", "v": f"{n:,}", "c": S.WARN} for M, n in miss.items()] \
                    + ["- got their ROMs? Install puts them back in the list", "- which games: Options, Games, Show missing games"]
    if away: rows += [{"gap": .5}, {"h": "ROM DRIVE AWAY"}] + [{"k": f"{M}: kept", "v": f"{n:,}", "c": S.WARN} for M, n in away.items()] + ["- no longer used? Scan now, then Install"]
    if names: rows += [{"gap": .5}, {"h": "NEW GAMES"}] + ["- " + n for n in names] + ["- also in the New games folder"] * (not only)
    if on and only: rows += [{"gap": .5}, {"h": "WHERE TO FIND THEM"}, "- in TATE Arcade's list", "- no TATE folder in MiSTer", {"gap": .5}, {"h": "TO ADD A FOLDER"}, "- pick another Mode", "- press Install"]
    elif on: rows += [{"gap": .5}, {"h": "WHERE TO FIND THEM"}, "- MiSTer's menu, folder"] + [("  " + shown_dir(d), S.OK) for d in on]
    return page, rows

def install_page(scr, rows, buttons, **o):
    """Install finished, with its Details behind the last button: the number of the other button, None for B"""
    sel = 0; rows, more = rows
    while True:
        sel = page(scr, "Install finished", rows, buttons + ["Details"], sel=sel, **o)
        if sel != len(buttons): return sel
        page(scr, "Install details", more, ["Back"])

def arcade_rows(on, only=False):
    """after an Install or Undo, when TATE Arcade is on or stops at the next restart: (what to do now, how it works). A list that is running keeps its games and looks until then or the next game"""
    hdmi = ["- on HDMI: set Screen type"] * V.arcade_auto()
    def leave(hold): return [{"gap": .5}, {"h": "TO LEAVE TATE ARCADE"}, "In the list, to get back to MiSTer's menu:", "- keyboard: Esc, then Y"] + ["- or hold Start for 10 s"] * hold
    if not on: return ["TATE Arcade is off: " + menu_back() + ".", "Restart to finish."] + later_rows(), []
    if not V.record("arcade").get("start", True):
        return (["To open TATE Arcade: MiSTer's menu, Scripts, TATE_Arcade"] + hdmi + (["Restart to finish."] + later_rows()) * bool(A.running()),
                [{"gap": .5}, {"h": "TATE ARCADE"}, "- MiSTer starts as usual", *leave(True)])
    have, want = A.pictures_count() if V.arcade_pics_on() else (0, 0); pictures = [{"gap": .5}, {"h": "GAME PICTURES"}, "- downloading in background"] if have < want else []
    if A.listing():
        return (["Open TATE Arcade to see the new list." if opens() else "Restart to see the new list." if not (A.on_screen() and A.list_lost()) else "The new list opens " + ("when this script closes." if A.at_menu() else "after the game.")] + later_rows(),
                pictures)
    return (["TATE Arcade is ready. It replaces MiSTer's menu." if opens() else "Restart to open TATE Arcade. It replaces MiSTer's menu."] + hdmi + later_rows() + leave(V.arcade_hold()),
            [{"gap": .5}, {"h": "TATE ARCADE"}, "- to open it now: Scripts, TATE_Arcade", "- hold Start 5 s: leave game", "- to remove it: run rt-tate-setup.sh, Remove",
             {"gap": .5}, {"h": "MISTER'S MENU"}] + ["- it has no TATE folder"] * only + ["- without a keyboard: SSH only"] * (not V.arcade_hold()) + ["- the list is back after a restart"] + pictures)

def opens():
    """TATE Arcade can open right now, without a restart"""
    return bool(V.record("arcade").get("on")) and V.record("arcade").get("start", True) and A.running() != "old" and A.at_menu() and not arcade_open.cant()

def finish(scr):
    """after Install: the list opens with what Install changed. Where it can't, the MiSTer restarts"""
    if not opens(): return reboot(scr)
    busy(scr, "Opening TATE Arcade"); os.system("sync"); scr.close()
    if subprocess.run([sys.executable, "-B", os.path.join(HERE, "arcade_open.py"), "new"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode: safe_restart.hold(); os.system("reboot"); time.sleep(60)
    sys.exit(0)

def after_undo(on, only=False):
    """arcade_rows in one piece"""
    todo, about = arcade_rows(on, only); return [{"gap": .5}, *todo, *about]

def by_hand():
    """TATE Arcade is opened from Scripts only, and its program isn't running: nothing waits for a restart"""
    return not V.record("arcade").get("start", True) and not A.running()

def menu_back():
    """when MiSTer's menu takes the place of the list that ran"""
    return "MiSTer's menu is back" + (" after the game" if A.running() and not A.at_menu() else "")

def later_rows():
    """what Later means once the main program that runs was removed: it can't start a game any more, and restarts the MiSTer instead"""
    return [f"- Later: {'the next' if A.at_menu() else 'leaving the'} game restarts the MiSTer once"] if A.running() == "old" else []

NOTHING = "Nothing was changed."       # vm.py says so when it stopped before the first change; what to do follows
def install_failed(scr, report, buttons):
    """Install stopped: why, what it left, what to do. The number of the button"""
    lines = [l.strip() for l in report.splitlines() if l.strip()]; saved = kept_report("Install", report)
    if V.CANCELLED in lines:
        page(scr, "Install", [("Install was cancelled", S.WARN), {"gap": .5}, {"h": "WHAT CHANGED"},
             "- only the game data was updated" if any(l.startswith("Game data updated to") for l in lines) else "- nothing"], ["OK"])
        return None
    stop = next((l for l in reversed(lines) if NOTHING in l), None)
    if stop:
        full = storage_error("\n".join(lines))
        if full: return trouble(scr, "Install", full[0], ["- nothing"], full[1] + ["- then Install again"], buttons)
        why, todo = [x.strip() for x in stop.split(NOTHING, 1)]
        return trouble(scr, "Install", [why], ["- nothing"], ["- " + t for t in re.split(r"(?<=\.) ", todo) if t] or ["- then try again"], buttons)
    why, todo = storage_error("\n".join(lines)) or (report_errors(lines) or lines[-3:] or [f"Exit code {_last_rc[0]}"], [])
    return trouble(scr, "Install", why + ["Install stopped partway."], ["- the game list may be incomplete", "- original games are untouched"],
                   todo + ["- then Install again"] + saved + ([] if todo else ["- report it at " + ISSUES]), buttons)

# The Screen line: CW -> CCW -> normal -> CW (CW and CCW are 180 apart, so a flipped screen is one press away)
ROT_NEXT = {"cw": "ccw", "ccw": "0", "0": "cw"}
ROT_NAME = {"cw": "CW", "ccw": "CCW", "0": "Normal"}
ROT_LONG = {"cw": "CW (Clockwise)", "ccw": "CCW (Counter-clockwise)", "0": "Normal (not rotated)"}

OK = V.LISTED
COUNTED = ("modcores", "fbflips", "mras", "gamefixes", "scaler", "noadult", "romcheck", "no50", "noalt", "organize", "arcade", "arcade_only", "arcade_all", "authors")      # the ticks the game counts depend on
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
    return f.get("without") == "broken" or bool(f.get("without") not in (None, "", "nofix") and not (g.get("modcore") and p in ("osd", "dip", "nvram")))

COUNT_VER = "3:"      # how tally counts (3: as Install when a game's replacement or a folder for the alternates is missing); in the record of the last Install's count
def hides_alts(checks):
    """Hide alternate versions counts: with folders they need a place, the organized folders. TATE Arcade's list leaves them out"""
    return bool(checks.get("noalt")) and (bool(checks.get("organize", True)) or mode_of(checks) == "only")

def wants_issues(checks):
    """as vm.issues_on, for these selections; the downloader .ini files are read once"""
    return V.ISSUES in checks["authors"] or memo(("rom", "issues"), lambda: V.ISSUES in V.authors_where())

def tally_key(checks):
    return (modsel(checks), bool(checks["mras"]), bool(checks.get("more")), bool(checks["gamefixes"]), V.scaler_on(checks), bool(checks["noadult"]), wants_issues(checks), bool(checks.get("romcheck")), bool(checks.get("no50")), hides_alts(checks))

COUNTS = os.path.join(HERE, "counts.json")      # the last count: shown at once at the next start, counted again behind the menu
def counts_key(checks): return json.dumps([tally_key(checks), V.versions()], sort_keys=True)

def last_count(checks):
    """the count of the start before, when the ticks and the versions are the same. False: there is none"""
    try:
        with open(COUNTS, encoding="utf-8") as f: d = json.load(f)
        if d["key"] != counts_key(checks): return False
        out = {m: dict(c, sets=[tuple(x) for x in c["sets"]]) for m, c in d["count"].items()}; key = tally_key(checks)
        if key[-3]: _cache[("missing",) + key[:-3]] = d["missing"]
    except (OSError, ValueError, KeyError, TypeError): return False
    _cache[("tally",) + key] = out; return True

def count_stays(was):
    """the last count still holds after an update from these versions that left the games as they were"""
    try:
        with open(COUNTS, encoding="utf-8") as f: d = json.load(f)
        ticks, made = json.loads(d["key"])
        if made == was: d["key"] = json.dumps([ticks, V.versions()], sort_keys=True); V.put_atomic(COUNTS, json.dumps(d))
    except (OSError, ValueError, KeyError, TypeError): pass

def keep_count(checks):
    key = tally_key(checks); d = {"key": counts_key(checks), "count": _cache.get(("tally",) + key), "missing": _cache.get(("missing",) + key[:-3])}; now = json.dumps(d)
    try:
        with open(COUNTS, encoding="utf-8") as f: was = f.read()
    except OSError: was = ""
    if d["count"] and now != was:
        try: V.put_atomic(COUNTS, now)
        except OSError: pass

class Unknown(int):
    """a number that is still being counted: a page shows it as "...". What is worked out from it is one too"""
    def _same(self, *_): return self
    __add__ = __radd__ = __sub__ = __rsub__ = _same
    def __str__(self): return "..."
    __repr__ = __str__
    def __format__(self, _): return "..."
    def __gt__(self, _): return True       # max(0, n) is n
    def __lt__(self, _): return False
    def __eq__(self, other): return self is other
    def __ne__(self, other): return self is not other
    __hash__ = int.__hash__
UNKNOWN = Unknown(); NOT_COUNTED = dict({k: UNKNOWN for k in ("main", "alts", "scaler", "adult", "other", "modcores", "fbflips", "mras", "gamefixes", "rt", "gfile", "hz50", "althid")}, hz50names=[], sets=[])
class Counting(Exception): """a text that is still being worked out"""
_page = {"draws": False, "wants": [], "short": False}      # a page is being drawn; what it lacked; the last page lacked something
def later(name, checks):
    """a page lacks what the function called name gives with these ticks: True when the helper gets it, so that the page comes up without"""
    if not (_page["draws"] and _helper and _helper.pid and threading.current_thread() is threading.main_thread()): return False
    if (name, checks) not in _page["wants"]: _page["wants"].append((name, dict(checks)))
    return True

def tally(checks, again=False):
    """what Install would give with these ticks on this MiSTer (games whose MRA isn't here left out, as Install), per menu: games in the main list (the scaler's are in
    it when ticked), games the scaler is for, adult games in the list, Other folder. Counts as vm.install does, without looking at the card"""
    mod, mras, more, gfix = modsel(checks), bool(checks["mras"]), bool(checks.get("more")), bool(checks["gamefixes"]); sc, noadult, issues = V.scaler_on(checks), bool(checks["noadult"]), wants_issues(checks)
    roms = bool(checks.get("romcheck")); no50 = bool(checks.get("no50")); noalt = hides_alts(checks)      # as vm.apply
    key = ("tally", mod, mras, more, gfix, sc, noadult, issues, roms, no50, noalt)
    got = _cache.get(key); since = _forgot[0]
    if got is not None and not again: return got
    if later("tally", checks): return {"cw": NOT_COUNTED, "ccw": NOT_COUNTED}
    kept = {m: alt_keep(tally(dict(checks, noalt=False, no50=False))[m]["sets"]) for m in ("cw", "ccw")} if noalt else None
    ship, waiting = fix_entries(); out = {}; rs = _cache.get(("rows", mod, mras, more)); miss = {"cw": {}, "ccw": {}}
    if rs is None: rs = keep(("rows", mod, mras, more), V.rows(mod, mras=mras, pack=True, more=more), since)
    prog = _progress if roms and not noalt else None; step = max(1, len(rs) // 25); n = 0     # the scan's bar: every ~4 %
    for menu in ("cw", "ccw"):
        c = {"main": 0, "alts": 0, "scaler": 0, "adult": 0, "other": 0, "modcores": 0, "fbflips": 0, "mras": 0, "gamefixes": 0, "rt": 0, "gfile": 0,
             "hz50": 0, "hz50names": [], "sets": [], "altfall": kept[menu][1] if kept else 0, "althid": 0}; shown = []
        for g in rs:
            if prog and n % step == 0: prog(n // 2, len(rs))      # both menus: games checked (the second pass reads the cache)
            n += 1
            g = V.menu_row(g, menu); p = V.place(g, menu, sc); f = ship.get(g["mra"])
            here = f and menu in (f.get("menus") or [menu])
            w = (None if here else f) if f else waiting.get(g["mra"])
            if w and p in OK and stock_dead(w, g, p): p = "broken"
            if not here or f.get("to_rbf") in V.LOADFIX: f = None
            if f and f["type"] in V.GFIX_DROP:
                if gfix and memo(("rom", "drop", f["id"]), lambda: V.gfix_state(f)[0]) == "dropped": continue      # it stays while the entry that replaces it isn't here
                if stock_dead(f, g, p): p = "broken"
                f = None
            if V.left_out(g, issues) or (noadult and g.get("adult")): continue
            if not on_card(g["mra"]) and not (f and gfix and f["type"] in ("replace_file", "derive_patch") and fix_made(f, g)): continue     # the MRA isn't on this MiSTer: not in the menu, as Install
            if f and not gfix and (f["type"] == "derive_patch" or f["type"] == "replace_file" and g["mra"].startswith("@own/")): continue     # the fix is the only file
            if f and f["type"] == "derive_patch" and not derive_zip(f): continue     # made from the user's own ROM: not without it, as Install
            if f and f["type"] != "nvram" and not (gfix and (mod or not (f.get("to_rbf") or "").startswith("RT-"))) and stock_dead(f, g, p): p = "broken"
            if f and p in OK and memo(("rom", "upside", f["id"], gfix), lambda: V.gfix_upside(f, V.src_path(g["mra"])) and (not gfix or V.gfix_state(f)[0] not in ("needed", "unknown"))): p = "nofix"
            if p in ("parked", "horizontal", "one-way"): continue
            rbf = g.get("rbf") or g["core"]
            if p in OK and (g.get("need_zip") and rom_missing(g, zips=V.romfiles.AWAY) or (not g.get("modcore") and (rbf.startswith("RT-") or rbf == "jtslap"))): p = "other"    # no such official core
            if p in OK and memo(("rom", "core", g["mra"], p, mod, g.get("rbf")), lambda: V.no_core(g, p, cores())): p = "other"
            romfix = ship.get(g["mra"]) if here and gfix else None
            if p in OK and (roms or V.roms_must(g)) and rom_missing(g, romfix):      # Other / Missing ROMs, as Install
                miss[menu][g["mra"]] = g, romfix
                if V.roms_must(g) or not no_roms(): p = "other"
            if p in OK and kept and g["mra"] not in kept[menu][0]:     # Hide alternate versions: not in the main list
                c["althid"] += 1; continue
            if p in OK: c["sets"].append((g["setname"], g["mra"], "main" if g.get("kind") in ("main", "main-" + menu) else "alternative"))     # as vm.install's main list / _Alternatives
            if p in OK and g["setname"] in HZ50:     # a 50 Hz game that would be in the menu: counted, and left out with Hide 50 Hz games
                c["hz50"] += 1; c["hz50names"].append(os.path.basename(g["mra"])[:-4])
                if no50: continue
            if p in OK:
                c["main"] += 1; shown.append(g["mra"]); c["scaler"] += p == "scaler"; c["adult"] += bool(g.get("adult"))
                own = g["mra"].startswith("@own/")      # what brought it (the Install modified cores help): as modcore_table, fb_table, mra_help
                mc = on_modcore(g, p)
                fx = bool(f and gfix and (mod or not (f.get("to_rbf") or "").startswith("RT-")))     # a fix on our core needs it
                c["modcores"] += mc; c["fbflips"] += mc and V.is_fb(g); c["mras"] += own and not g.get("modcore"); c["gamefixes"] += fx
                c["rt"] += mc or (fx and (f.get("to_rbf") or "").startswith("RT-"))     # on one of our cores (the tests count these)
                c["gfile"] += fx and f["type"] != "nvram"       # a fixed MRA (not a start-up save)
            else:
                c["other"] += 1; c["scaler"] += p == "scaler-off"
        own = alt_keep(c["sets"])[0]; c["alts"] = sum(x not in own for x in shown)      # as vm.keep_fallbacks: a game with no main version has one alternate in the main list
        out[menu] = c
    if roms: keep(("missing",) + key[1:-3], miss, since); V.save_romcache()
    keep(key, out, since)
    return out

def fix_made(f, g):
    """this game fix gives an MRA of its own on this MiSTer"""
    return memo(("rom", "made", f["id"], g.get("modcore")), lambda: V.gfix_state(f, True, V.gfix_core(f, g))[0] in ("needed", "unknown"))

def cores():
    """the cores in _Arcade/cores that Install judges the games by: without the modified ones it put there"""
    return memo(("rom", "cores"), lambda: V.core_files({os.path.basename(p).lower() for p in V.record("rbfs")}))

def counted(checks):
    """the menus whose numbers count here: the selected ones, both when none is"""
    return V.ticked_menus(checks) or ["cw", "ccw"]

def number(checks, n, what="games"):
    """{menu: count} in words: "43 games", and only with both menus "CW 43 / CCW 42 games\""""
    ms = counted(checks)
    if len(ms) == 2: return f"CW {n['cw']} / CCW {n['ccw']} {what}".rstrip()
    return f"{n[ms[0]]} {re.sub('games', 'game', what) if n[ms[0]] == 1 else what}".rstrip()

def heads(checks): return {m: f"{m.upper()} " if len(counted(checks)) == 2 else "" for m in ("cw", "ccw")}      # in front of a list of one menu's games

def on_card(mra):
    """the game's MRA is on this MiSTer (vm.src_path), looked up once"""
    c = _cache.setdefault("oncard", {})
    if mra not in c: c[mra] = V.src_path(mra) is not None
    return c[mra]

_progress = None      # the ROM scan's bar while scan_roms runs (n, total)

def scanned(checks):
    """Only games with ROMs: the games with missing ROMs that the ticks would put in the menus ({menu: {MRA: (row, game fix)}}), or None before a scan"""
    k = tally_key(checks)
    if checks.get("romcheck") and ("tally",) + k not in _cache and later("tally", checks): raise Counting
    return _cache.get(("missing",) + k[:-3]) if ("tally",) + k[:-3] + (True,) + k[-2:] in _cache else None

def scan_roms(scr, checks, fresh=False):
    """check every game's ROM zips now (read-only: the MRAs and the zips they name); fresh = Scan now: look again"""
    if fresh:
        V.forget_away(); V.look_again()
        drop("rom"); drop("tally", only=lambda k: k[-3])      # k[-3]: the romcheck flag (k[-1] is noalt)
    global _progress
    if scanned(checks) is None:
        if isinstance(scr, Plain): print("Looking for ROM files...", flush=True)
        spin = iter(range(10 ** 9))
        _progress = lambda n, total: progress(scr, "ROM scan", [{"chk": "run", "t": "Looking for ROM files"}, {"gap": .5}, {"bar": n / total}, f"{n:,} of {total:,} games", {"gap": .5},
                                                                "- only looks, changes nothing"], next(spin))
        try: tally(dict(checks, romcheck=True))
        finally: _progress = None; flush_keys()
    _cache["scan_at"] = time.strftime("%H:%M")
    return scanned(checks)

def scan_done(scr, checks):
    """the page after Scan now"""
    if no_roms():
        page(scr, "ROM scan", [("! No ROMs found", S.WARN), {"gap": .5}, {"h": "WHAT TO DO"}, "- run update_all to get them", "- or connect their drive", "- then Install",
                               {"gap": .5}, "- until then every game stays in the list"], ["OK"]); return
    ms = [(m, len(l)) for m, l in missing_menus(checks).items()]; n = sum(x for _, x in ms)
    page(scr, "ROM scan", [("! Some games have no ROMs", S.WARN) if n else ("\u221a Every game has its ROMs", S.OK), {"gap": .5}, {"h": "MISSING"}]
         + [{"k": f"{m.upper()} games", "v": x, "c": S.WARN if x else S.OK} for m, x in ms] + [{"gap": .5}, {"h": "WHAT TO DO"}]
         + (["- run update_all to get them", "- names: Show missing games", "- Only games with ROMs leaves them out"] if n else ["- nothing"]), ["OK"])

def rescan(scr, checks):
    """Scan everything again: the next Install takes nothing from the ones before. The ROMs are looked up now, with a bar: the Setup page counts by them"""
    try: V.forget_scans()
    except OSError as e: trouble(scr, "Scan again", storage_error(str(e))[0] if storage_error(str(e)) else [str(e.strerror or e)], ["- nothing"], ["- try again"], ["OK"]); return
    drop("rom"); drop("tally")
    if checks.get("romcheck"): scan_roms(scr, checks)
    else: busy(scr, "Counting the games...")
    tally(checks); flush_keys()
    page(scr, "Scan again", [("\u221a Ready to scan again", S.OK), {"gap": .5}, "- the next Install reads every game file", "- it takes longer, once"], ["OK"])

def scan_line(checks):
    m = scanned(checks)
    if m is None: return "Not scanned yet"
    if no_roms(): return "No ROMs found"
    return "Missing ROMs: " + number(checks, {k: len(v) for k, v in m.items()})

def derive_zip(f):
    """a derive_patch fix's ROM zip is on this MiSTer (vm.derive_patch makes the game from it)"""
    z = (f.get("derive") or {}).get("zip") or ""
    return bool(z) and any(os.path.isfile(os.path.join(r, z)) for r in V.romdirs())      # SD, USB or network share

def rom_missing(g, fix=None, zips=()):
    """Only games with ROMs: the game's MRA (a corrected copy's, for a replace_file game fix) loads something that isn't on this
    MiSTer (vm.rom_problem, as Install checks it). Kept for the session (a recount looks up
    ~28,000 files on the card, 2-11 s); Install, Remove and Scan now forget it. zips: more folders with zips"""
    ck = ("rom", g["mra"], fix["id"] if fix and fix["type"] == "replace_file" else "", bool(zips))
    got = _cache.get(ck); since = _forgot[0]
    if got is not None: return got
    src = rom_src(g, fix)
    return keep(ck, bool(src and V.is_file(src) and V.rom_problem(src, zips)), since)

def rom_src(g, fix=None):
    """the MRA whose ROMs count for this game: a corrected copy's, for a replace_file game fix"""
    return (V.gfix_state(fix, True, V.gfix_core(fix, g))[2] if fix and fix["type"] == "replace_file" else None) or V.src_path(g["mra"])

def no_roms():
    """vm.no_roms, kept and forgotten as rom_missing"""
    return memo(("rom", "none"), V.no_roms)

OPTIONS = ["o_arcade", "o_games", "o_cores", "authors", "o_updates", "o_folders", "both", "sam", "undo"]
MENU_LINES = ("o_folders", "both", "sam")      # these are about the CW and CCW folders: not there with TATE Arcade only
def main_items(st, checks):
    """the main menu's lines. Screen type is TATE Arcade's: without it there only when it decides whether TATE Arcade can run"""
    return ["rotate"] + ["arcade_hdmi"] * bool(checks["arcade"] or st["type_counts"]) + ["mode", "options"]

def option_items(checks):
    """the Options lines that do something in this mode"""
    mode = mode_of(checks); return [it for it in OPTIONS if not (mode == "only" and it in MENU_LINES or mode == "menus" and it == "o_arcade" or it == "undo" and not undoable())]

GROUPS = {"o_games": ["romcheck", "romscan", "romlist", "noadult", "no50", "noalt"],
          "o_cores": ["modcores", "fbflips", "mras", "gamefixes", "scaler", "coinstart", "onemap"],
          "o_folders": ["name_cw", "name_ccw", "names_reset", "noorg", "newdir"],
          "o_arcade": ["arcade_start", "arcade_hold", "arcade_coin", "o_attract", "arcade_volume", "arcade_repeat", "arcade_all", "arcade_pics", "arcade_layout", "arcade_look"],
          "o_attract": list(A.ATTRACT),
          "o_updates": ["checkupd", "autoupd", "status", "rescan"]}
MODS = ["modcores", "fbflips", "mras", "gamefixes", "scaler"]          # the ticks counted per game
BUTTONS = ["Install", "Remove", "Exit"]
NAMES = {"options": "Options", "mode": "Install mode", "both": "Both CW and CCW", "o_arcade": "TATE Arcade",
         "arcade_hdmi": "Screen type", "o_attract": "Attract mode", "arcade_all": "Games to show", "arcade_pics": "Preview pictures",
         "arcade_layout": "Layout", "arcade_look": "Theme", "arcade_repeat": "Stick repeat", "arcade_start": "Start at power-on", "arcade_hold": "Hold Start for MiSTer", "arcade_coin": "Start adds a coin", "arcade_volume": "Even game volume",
         "arcade_attract": "Attract mode", "arcade_attract_start": "Start after", "arcade_attract_change": "Change every",
         "arcade_attract_resume": "Resume after", "arcade_attract_left": "Take over idle games", "arcade_attract_sound": "Game sound",
         "o_games": "Games", "o_cores": "Cores and fixes", "o_folders": "Folders", "o_updates": "Updates and status",
         "modcores": "Modified core files", "fbflips": "Frame-buffer flip cores", "mras": "Modified MRAs", "gamefixes": "Game fixes", "scaler": "Scaler games",
         "coinstart": "Fix game buttons", "onemap": "Consistent controls",
         "romcheck": "Only games with ROMs", "romscan": "Scan now", "romlist": "Show missing games", "noadult": "Hide adult games", "no50": "Hide 50 Hz games",
         "noalt": "Hide alternate versions", "names_reset": "Reset folder names", "noorg": "Hide organized folders", "newdir": "New games folder",
         "sam": "Super Attract Mode", "authors": "Extra core authors", "more": "More vertical games", "checkupd": "Check for updates", "autoupd": "Auto-update at start", "status": "Show status", "rescan": "Scan everything again", "undo": "Undo last install"}
SHORTER = {"noalt": "Hide alternates", "fbflips": "Frame-buffer flips", "sam": "Super Attract"}      # where the name has no room beside the line's button
MODES = {"only": "TATE Arcade only", "plus": "TATE Arcade + menus", "menus": "Menus only"}
OPENS = ("mode", "options", "romlist", *GROUPS, "name_cw", "name_ccw", "custom", "authors", *A.PICKS)       # lines that open a screen
TIMERS = tuple(k for k, (default, _) in A.ATTRACT.items() if not isinstance(default, bool))
CHANGES = ("arcade_all", "arcade_hdmi", *TIMERS)                                # lines that step to the next value
RUNS = ("romscan", "names_reset", "checkupd", "status", "rescan", "undo")              # lines that do something at once
HEADS = {"o_folders": "FOLDERS", "undo": "INSTALL", "arcade_all": "LIST", "arcade_attract_start": "TIMERS", "arcade_attract_sound": "SOUND", "romcheck": "ROMS", "noadult": "HIDE", "modcores": "CORES AND MRAS", "gamefixes": "FIXES",
         "name_cw": "FOLDER NAMES", "noorg": "INSIDE EACH FOLDER"}     # a section starts at this line
SHORT = {"rotate": "Turn the picture", "options": "Change what Install does", "both": "Add the other folder too", "o_arcade": "Frontend for MiSTer",
         "arcade_hdmi": "Pick CRT or HDMI", "o_attract": "Show games when left alone", "arcade_all": "Pick what the list shows", "arcade_pics": "A picture of each game",
         "arcade_layout": "Where things go in the list", "arcade_look": "Colours and art of the list", "arcade_repeat": "Speed while the stick is held",
         "arcade_start": "Open the list by itself", "arcade_hold": "MiSTer's menu by stick", "arcade_coin": "Play without the Coin button", "arcade_volume": "Bring games to one volume",
         "arcade_attract": "Show games when left alone", "arcade_attract_start": "Wait before the first game", "arcade_attract_change": "Time each game is shown",
         "arcade_attract_resume": "Wait after someone played", "arcade_attract_left": "When a player walks away",
         "arcade_attract_sound": "Sound while games change",
         "o_games": "Choose which games to list", "o_cores": "Add cores, MRAs, game fixes", "o_folders": "Name and arrange folders",
         "o_updates": "Check updates, see status",
         "romcheck": "Leave out games without ROMs", "romscan": "Check every game's ROMs", "romlist": "The files each game needs",
         "noadult": "Leave adult-only games out", "no50": "Leave 50 Hz games out", "noalt": "One version of each game",
         "more": "Vertical games, extra cores", "modcores": "Use cores changed to flip", "fbflips": "Flip in a frame buffer", "mras": "Flip games with MRA copies", "gamefixes": "Fix games",
         "scaler": "Add MiSTer.ini scaler lines", "coinstart": "Better default buttons", "onemap": "Same buttons in every game",
         "name_cw": "Rename the CW folder", "name_ccw": "Rename the CCW folder", "names_reset": "Go back to the default names",
         "noorg": "No By A-Z, year... folders", "newdir": "List what updates added",
         "sam": "Play only TATE games in SAM", "authors": "Pick core authors",
         "checkupd": "Check for updates now", "autoupd": "Check updates at start", "status": "See versions and counts", "rescan": "Forget what Install knows", "undo": "Back to the one before",
         "Install": "Install selected options", "Remove": "Remove what Install added", "Back": "Back to Setup",
         "p0": "Use this folder name", "p1": "Use this folder name", "p2": "Use this folder name",
         "p3": "Use this folder name", "custom": "Type a name"}
XS = {}         # one screen's own short lines, over SHORT

PRESETS = {"cw": ["_[ TATE CW ]", "_TATE CW", "_Vertical CW", "_Arcade TATE CW"],
           "ccw": ["_[ TATE CCW ]", "_TATE CCW", "_Vertical CCW", "_Arcade TATE CCW"]}
NAME_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-[]().,"
NAME_RULES = f'Starts with _ (added by itself), up to {V.NAME_MAX} characters, none of / \\ : * ? " < > |.'

# ---------------------------------------------------------------- help texts
_cache = {}
_forgot = [0]       # how often something was forgotten
def drop(*kinds, only=lambda k: True, ends=True):
    """forget what is kept of these kinds; what another thread began before is not kept (keep). ends: the helper works with what was before, it is started again"""
    if ends: stop_helper()
    _forgot[0] += 1
    for k in list(_cache):
        if k[0] in kinds and only(k): _cache.pop(k, None)

def keep(key, value, since):
    """value, kept under key unless something was forgotten since then (_forgot[0] when working it out began)"""
    if since == _forgot[0]: _cache[key] = value
    return value

ORDER = V.ORDER

def organize_help(checks, top=999):
    """the groups, then each menu's System folders by game count"""
    ms = counted(checks); ck = ("orghelp", *ms, tally_key(dict(checks, noalt=False)), top)      # describe() builds every help text on each move: work it out once
    if ck in _cache: return _cache[ck]
    if later("organize_help", checks): raise Counting
    out = "- in the _Organized folder\n- by A-Z, year, decade, maker\n- system, genre, core\n- players, fix"
    t = tally(dict(checks, noalt=False))
    for m in ms:
        n = {}
        for s_, _, _ in t[m]["sets"]: k = V.SYSTEM.get(s_) or "Other boards"; n[k] = n.get(k, 0) + 1
        c = dict(sorted(n.items(), key=lambda kv: (-kv[1], kv[0])))
        if not c: continue
        rows = [f"{k[:23]} {v}" for k, v in list(c.items())[:top]]
        more = len(c) - top
        out += f"\f{heads(checks)[m]}{len(c)} System folders\n" + "\n".join(rows) + (f"\n+{more} more" if more > 0 else "")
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

def memo(key, fn, ask=None):
    """help pages that read the card's files (game fixes ~1.4 s on the MiSTer): once per visit of the menu; Install and Remove clear them.
    ask: (the name of the function that gives it, its ticks), for the helper"""
    since = _forgot[0]
    try: return _cache[key]
    except KeyError: pass
    if ask and later(*ask): raise Counting
    return keep(key, fn(), since)

_helper = None      # helper.Helper, which works out ahead what the menu will ask for
_asked = [False]    # the files the start took as unchanged were asked for
HELPED = ("tally", "missing", "help", "sc", "orghelp", "rom", "mc", "mra", "ownrbf", "samver", "samdate", "samvs")      # the kinds it sends
def help_ahead(checks, last=False):
    """once the menu is up: the slow help pages, and the counts with each switch turned the other way, so that nothing stalls when it is asked
    for. What the helper hasn't sent is worked out when asked (the same result). last: the count shown is the last start's"""
    global _helper
    if os.environ.get("VM_NOWARM"): return       # lag tests: compare with no start-up work
    if _helper and _helper.failed: return
    c = dict(checks)
    if not (_helper and _helper.pid):
        import helper
        since = [_forgot[0]]; new = [False]
        def take(piece):
            """what the helper found, unless something was forgotten since it started"""
            if since[0] != _forgot[0]: return
            paths, found, complete = piece
            if paths is not None: _asked[0] = True
            if paths: V.changed_since(paths); drop("tally", "missing", "rom", ends=False); since[0] = _forgot[0]; _helper.told = None
            new[0] = new[0] or bool(paths) or any(k[0] == "tally" and k in _cache and _cache[k] != v for k, v in found.items())
            _cache.update(found)
            if (new[0] or _page["short"]) and complete: new[0] = False; redraw()
        try: _helper = helper.Helper(lambda ask, send: work_ahead(c, not _asked[0], last, ask, send), take, redraw)
        except OSError: pass

def redraw():
    import fbmenu as F
    F.wake()

def stop_helper():
    if _helper: _helper.stop()

def work_ahead(c, first, last, ask, send):
    """the helper's work. A count is sent after what it was made from"""
    global _helper
    _helper = None; sent = dict(_cache)
    def give(paths=None, asked=False):
        new = [(k, v) for k, v in _cache.items() if (k if isinstance(k, str) else k[0]) in HELPED and (k not in sent or sent[k] is not v)]
        sent.update(new); new.sort(key=lambda x: x[0][0] == "tally")
        import helper
        for i in range(0, max(1, len(new)), helper.PIECE):
            if new or asked or paths is not None: send((paths if i == 0 else None, dict(new[i:i + helper.PIECE]), i + helper.PIECE >= len(new)))
    def start():
        """the start took the files it knows as unchanged (vm.look_once): those that aren't are counted again"""
        paths = V.look_changed()
        if paths: drop("tally", "missing", "rom"); tally(c)
        give(paths); keep_count(c)
    starts = [lambda: tally(c, again=last), start] if first else []
    def ahead(c):
        while starts: yield starts.pop(0)
        yield lambda: tally(c)
        for k in ("noalt", "noadult", "no50", "more", "mras", "gamefixes", "modcores", "fbflips", "scaler"):
            if k in c: yield lambda k=k: tally(dict(c, **{k: not c[k]}))
        for f in (modcore_table, author_cores, fb_table, fixes_help, mra_help, scaler_list, organize_help): yield lambda f=f: f(c)
        yield lambda: sam_ver() != "none" and sam_date()
    told = ask(False)
    while True:
        new = None
        for name, ticks in told[1] if told else (): globals()[name](ticks); give(asked=True)      # an error here ends the helper: the menu works it out itself then
        for j in ahead(told[0] if told else c):
            try: j()
            except Exception: pass
            give(); new = ask(False)
            if new: break
        told = new or ask(True)

def recount():
    """forget every count: the game list changed (new games learned at Install, new game data)"""
    V._games = None; V._flipinfo = None
    drop("tally", "rows", "missing", "help", "rom"); _cache.pop("oncard", None); V.look_again()

def forget_help():
    V.look_again(); drop("help", "rom")

def core_name(k): return (k[3:] if k.startswith("RT-") else k).replace("-AddFlip", "").replace("DataEast", "")[:18]      # RT-<core>: all ours

def core_lines(per, ms, mark=lambda k: ""):
    """a table of cores: the games of each selected menu on them"""
    return [f"{'Core (RT-)':<19}" + "".join(f"{m.upper():>{3 + 2 * j}}" for j, m in enumerate(ms))] \
        + [f"{core_name(k) + mark(k):<19}" + "".join(f"{v[m]:>{3 + 2 * j}}" for j, m in enumerate(ms)) for k, v in per]

def modcore_games(ms):
    """[(core, menu, game)] of these menus' main lists that run on a modified (RT-) core (rbf name before the date)"""
    if "mc" not in _cache:
        out = []
        for menu in ("cw", "ccw"):
            for g in V.rows(True, pack=True):
                if on_modcore(g, V.place(g, menu, False)): out.append((g["modcore"].split("_")[0], menu, g))        # an as-is official MRA keeps its stock core (as vm.install)
        _cache["mc"] = out
    return [x for x in _cache["mc"] if x[1] in ms]

def per_core(games):
    per = {}
    for k, menu, _ in games: per.setdefault(k, {"cw": 0, "ccw": 0})[menu] += 1
    return per

def left_out(g, checks):
    """the Game fixes entry that keeps this game out of the menus, as Install, or None"""
    f = fix_entries()[0].get(g["mra"]) if checks["gamefixes"] else None
    return f if f and f["type"] in V.GFIX_DROP and memo(("rom", "drop", f["id"]), lambda: V.gfix_state(f)[0]) == "dropped" else None

def author_cores(checks):
    """[(modified core, the author's core)]: those not used any more on this MiSTer, as all their games run on the author's own core"""
    def find():
        off = V.official_rows(); now = {}; still = set()
        for g in V.games():
            k = g.get("modcore", "").split("_")[0]
            if not k: continue
            f = left_out(g, checks)
            if f and f.get("requires"): now[k] = os.path.basename(f["requires"][0]).split("_")[0]
            elif (g["setname"], k) in off: now[k] = off[g["setname"], k][0]
            else: still.add(k)
        return sorted((k, v) for k, v in now.items() if k not in still)
    return memo(("help", "author", bool(checks["gamefixes"])), find, ("author_cores", checks))

def modcore_table(checks):
    """the games on a modified core: ({menu: number}, the table of the cores; * = added flip)"""
    ms = counted(checks)
    def table():
        ex = V.extra_cores(); per = per_core([x for x in modcore_games(ms) if not left_out(x[2], checks)])
        rows = sorted(per.items(), key=lambda kv: (-kv[1]["cw"], -kv[1]["ccw"], kv[0].lower()))
        return ({m: sum(v[m] for v in per.values()) for m in ("cw", "ccw")}, "\n".join(core_lines(rows, ms, lambda k: "*" * (k in ex)) + ["* adds a flip the board never had"]))
    return memo(("help", "modcore", bool(checks["gamefixes"]), *ms), table, ("modcore_table", checks))

def fb_table(checks):
    """the games whose flip stores the picture in a frame buffer: ({menu: number}, number of cores, the table and pages of games)"""
    ms = counted(checks)
    def table():
        fb = [x for x in modcore_games(ms) if V.is_fb(x[2])]; per = per_core(fb); games = {}
        for _, menu, g in fb:
            n = (re.sub(r"\s*\[[^]]*\]", "", g.get("name") or os.path.basename(g["mra"])[:-4]), " " + menu.upper() if len(ms) == 2 else ""); games[n] = games.get(n, 0) + 1
        gl = [n[:40 - len(end)] + end for (n, m), c in sorted(games.items(), key=lambda kv: kv[0][0].lower()) for end in [f"{f' x{c}' if c > 1 else ''}{m}"]]
        return ({m: sum(v[m] for v in per.values()) for m in ("cw", "ccw")}, len(per), "\n".join(core_lines(sorted(per.items(), key=lambda kv: kv[0].lower()), ms))
                + "".join("\fGames" + (" (cont.)" if i else "") + ":\n" + "\n".join(gl[i:i + 9]) for i in range(0, len(gl), 9)))
    return memo(("help", "fb", *ms), table, ("fb_table", checks))

def scaler_list(checks):
    """games the scaler ini option moves into each menu's main list, one short name a line"""
    mod, mras = modsel(checks), bool(checks["mras"]); ms = counted(checks); key = ("sc", mod, mras, *ms)
    if key in _cache: return _cache[key]
    if later("scaler_list", checks): raise Counting
    def short(g):
        n = g.get("name") or os.path.basename(g["mra"])
        return n[:-4] if n.endswith(".mra") else n
    per = {m: [short(g) for g in V.rows(mod, mras=mras, pack=True) if V.place(g, m, False) == "scaler-off"] if m in ms else [] for m in ("cw", "ccw")}
    names = {}
    for m in ms:
        for n in per[m]: names.setdefault(n, {"cw": 0, "ccw": 0})[m] += 1
    lines = ["Games using the scaler: " + number(checks, {m: len(x) for m, x in per.items()}, "")]
    if not names: lines.append("none")
    for n, c in sorted(names.items(), key=lambda kv: kv[0].lower()):
        k = max(c["cw"], c["ccw"])
        mark = "" if c["cw"] == c["ccw"] or not (per["cw"] and per["ccw"]) else (" (CW)" if not c["ccw"] else " (CCW)" if not c["cw"] else "")
        lines.append(n + (f" x{k}" if k > 1 else "") + mark)
    _cache[key] = "\n".join(lines); return _cache[key]

def mra_help(checks):
    """Modified MRAs: modified MRAs on official cores and which games use one"""
    ms = counted(checks); key = ("help", "mras", *ms); got = _cache.get(key); since = _forgot[0]
    if got: return got
    if later("mra_help", checks): raise Counting
    if "mra" not in _cache:
        own = []
        for menu in ("cw", "ccw"):
            for g in V.rows(True, pack=True):
                if g["mra"].startswith("@own/") and not g.get("modcore") and V.place(g, menu, False) in OK: own.append((menu, g))
        _cache["mra"] = own
    games = {}; tot = {"cw": 0, "ccw": 0}
    for menu, g in _cache["mra"]:
        if menu in ms:
            n = re.sub(r"\s*\[[^]]*\]", "", g.get("name") or os.path.basename(g["mra"])[:-4])
            n = re.sub(r"\s*\((?!Program|Twin|Less|Explicit)[^)]*\)", "", n)        # short: the sets of one game on one line
            e = games.setdefault(n, [set(), False]); tot[menu] += 1; e[0].add(menu.upper())
            e[1] |= (g.get("flip_impl") or "").startswith("rom-patch")
    lines = [f"{n[:28]}{'*' if v[1] else ''}" + (" " + "/".join(sorted(v[0], reverse=True))) * (len(ms) == 2) for n, v in sorted(games.items(), key=lambda kv: kv[0].lower())]
    pages = "".join("\fGames" + (" (cont.)" if i else "") + ":\n" + "\n".join(lines[i:i + 9]) for i in range(0, len(lines), 9))
    return keep(key, f"- the official cores run them\n- {number(checks, tot)}\n"
        "- *: patched as it loads\n- no ROM data included" + pages, since)

def modsel(checks):
    """rows() mode from the ticks: False, True or "nofb" (see vm.modsel)"""
    return False if not checks["modcores"] else (True if checks.get("fbflips", True) else "nofb")

def label(item, checks, st):
    if item == "rotate": return f"Screen: {ROT_NAME[st['rot']]}"
    if item == "mode": return "Mode: " + {"only": "Arcade only", "plus": "Arcade + menus", "menus": "Menus only"}[mode_of(checks)]
    if item == "arcade_hdmi": return "Screen type: " + screen_type(checks[item], auto_screen(checks))
    if item in OPENS or item in RUNS or item in CHANGES: return NAMES[item]
    return ("[X] " if checks[item] or item == "arcade_hold" and not checks["arcade_start"] else "[ ] ") + NAMES[item]

def group_help(group, st, checks, cnt):
    """an Options line's help: what the group is set to now"""
    onoff = lambda k: "on" if checks[k] else "off"; hid = lambda k: "hidden" if checks[k] else "shown"
    if group == "o_games":
        return f"- only with ROMs: {onoff('romcheck')}\n- adult games: {hid('noadult')}\n- 50 Hz games: {hid('no50')}\n- alternate versions: {hid('noalt')}"
    if group == "o_cores":
        ms = counted(checks)
        on = [k for k in MODS if checks[k] and (k != "fbflips" or checks["modcores"])]
        n = cnt() if on else None; out = "Selected: none" if not on else (f"Selected ({'/'.join(m.upper() for m in ms)} games):\n"
               + "\n".join(f"- {SHORTER.get(k, NAMES[k])} " + "/".join(str(n[m][k]) for m in ms) for k in on))
        return out + f"\n- Fix game buttons: {onoff('coinstart')}\n- Consistent controls: {onoff('onemap')}"
    if group == "o_folders":
        return (f"- CW: {checks['names']['cw']}\n- CCW: {checks['names']['ccw']}\n- organized folders: {'shown' if checks['organize'] else 'hidden'}"
                f"\n- new games folder: {onoff('newdir')}")
    if group == "o_arcade": return ("- replaces MiSTer's menu\n- opens at power-on" if checks["arcade_start"] else "- MiSTer starts as usual\n- open it from Scripts:\n  TATE_Arcade") + "\n- hold Start 5 s: leave game\n- Esc on a keyboard, then Y:\n  back to MiSTer's menu" + "\n- or hold Start 10 s" * (checks["arcade_hold"] or not checks["arcade_start"])
    if group == "o_attract": return "".join(f"- {NAMES[k].lower()}: {minutes(checks[k])}\n" for k in TIMERS) + f"- game sound: {onoff('arcade_attract_sound')}"
    v = V.versions()
    return f"- auto-update at start: {'on' if V.settings().get('auto_update', True) else 'off'}\n- script {v.get('script') or '?'}\n- game data {v.get('data') or '?'}"

def minutes(n): return f"{n} min" if n else "never"

def each_value(key):
    """a timer's values in words, as "1, 2 or 5 min" and "5, 10 min or never" """
    values = A.ATTRACT[key][1]; words = [str(n) for n in values if n]; never = " or never" if 0 in values else ""
    return (", ".join(words) if never else ", ".join(words[:-1]) + " or " + words[-1]) + " min" + never

ESC_NOTE = "\n\nOnce installed and running,\npress Esc on a keyboard to\nget back to MiSTer's menu."
def install_help(st, checks):
    """the Install button's help before the first Install: what it brings"""
    menus = " and ".join(m.upper() for m in ("cw", "ccw") if checks[m])
    return f"- the {menus} games" + "\n- no game starts without ROMs" * no_roms() + ("\n- TATE Arcade, a frontend\n- it replaces MiSTer's menu" + "\n- no TATE folder in MiSTer" * (mode_of(checks) == "only") + ESC_NOTE if checks["arcade"] else "")

def exit_help(st, checks):
    """the Exit button's help: what stays, what is dropped"""
    if not any(m["installed"] for m in st["state"]["menus"].values()): return "- nothing is installed"
    return "- changes are dropped\n" * pending(st, checks) + "- what is installed stays" if waiting(st, checks) else "- nothing to install"

def short_line(key, st, checks):
    """the first help line of an item or button: what it does"""
    if key == "mode": return MODE_SHORT[mode_of(checks)]
    if key == "Exit": return "Leave without installing" if waiting(st, checks) or not any(m["installed"] for m in st["state"]["menus"].values()) else "Leave the script"
    return XS.get(key, SHORT.get(key))

def main_authors(): return [a for a in V.authors() if a[0] != V.ISSUES]
def authors_added(checks): return len((set(checks["authors"]) | {k for k, v in V.authors_state().items() if v == "theirs"}) - {V.ISSUES})

def fixes_help(checks):
    on = bool(checks["gamefixes"]); return memo(("help", "gamefixes", on), lambda: gamefix_help(on), ("fixes_help", checks))
def own_maps(checks): return memo(("help", "onemap"), V.map_names, ("own_maps", checks))
def measured(checks): return memo(("help", "arcade_volume"), lambda: len(V.volume_table()), ("measured", checks))

def gamefix_help(on):
    """Game fixes: what each shipped fix does, then this MiSTer's state of every game"""
    rep = V.gfix_report(on); ship = [r for r in rep if r["state"] != "not shipped"]
    groups = []
    for r in ship:
        if r.get("group", r["id"]) not in groups: groups.append(r.get("group", r["id"]))
    game = lambda r: r["games"].split(" [")[0]
    def what(r):
        if r["type"] in V.GFIX_DROP: return "left out while the file is on this MiSTer"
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
        if rs[0].get("menus"): out += "\nOnly in the " + " and ".join(x.upper() for x in rs[0]["menus"]) + " games until the other ones are checked"
    word = {"needed": "fix used", "upstream": "fixed upstream: official file", "unknown": "official changed: copy kept",
            "blocked": "can't apply", "off": "off", "dropped": "left out", "retired": "file gone, rule retired"}
    lines = [f"{game(r)[:38]}: {word.get(r['state'], r['state'])}" for r in ship]
    for k in range(0, len(lines), 9):
        out += "\fStatus on this MiSTer" + (" (cont.)" if k else "") + ":\n" + "\n".join(lines[k:k + 9])
    return out

def describe(key, st, checks, cnt):
    """the help text of an item or button: what it does, then a fact or two ("- "); "\\f" starts a new page"""
    c = st["state"].get("changes", {}); ch = c.get("todo", 0); off = c.get("to_official", 0)
    name = lambda m: checks["names"][m][1:]
    def games(m):          # what Install would give with the ticks as they are now (the main line's number)
        g = give(st, checks).get(m) if "menus" in st["state"] else None
        return g[0] if g else shown_games(checks)[m]
    only = mode_of(checks) == "only"; place = "list" if only else "folder"
    if key in GROUPS: return group_help(key, st, checks, cnt)
    if key == "mras": return mra_help(checks)
    if key == "gamefixes": return fixes_help(checks)
    if key == "onemap":
        names = own_maps(checks)
        return ("- all games use the button\n  map of MiSTer's main menu\n- maps of single games are\n  set aside until it is off\n"
                f"- games with own maps: {len(names) or 'none'}" + "".join(("\f" if i % 6 == 0 else "\n") + "- " + n for i, n in enumerate(names)))
    if key == "arcade_volume":
        return ("- only for games started\n  from TATE Arcade\n- loud games down, quiet ones\n  up, if possible\n- a volume you set stays"
                f"\f- {measured(checks):,} games and versions,\n  the rest isn't measured\n- steps of 6 dB: games still\n  differ a little")
    if key == "fbflips":
        tot, ncores, table = fb_table(checks)
        return ("- for boards with no flip\n- 1 frame (1/60 s) late\n"
                f"- {number(checks, tot)}\n- {ncores} core{'s' * (ncores != 1)}"
                + ("" if checks["modcores"] else "\n- needs Modified core files") + "\f" + table)
    if key == "modcores":
        tot, table = modcore_table(checks); own = author_cores(checks)
        return (f"- {number(checks, tot)}\n- off: official core, or " + ("out" if only else "Other") +
                "\fInstall cores modified to allow screen rotation where they previously did not support it\n"
                "Methods used, in order:\n"
                "1. Implement or fix the original DIP settings.\n"
                "2. Connect the board's own flip circuit (used for cocktail mode) to a core setting.\n"
                "3. Use the game's own test-menu flip, but the core is modified so the setting is saved.\n"
                "4. Fix core bugs that stopped a game running on a CRT.\n"
                "5. Last resort: add a flip the board never had (marked * below)."
                "\fModified cores are added under their own names next to the official ones. No official core or MRA is replaced.\n"
                "Each change is sent to the core's developer and may or may not be accepted. When an official core supports the flip, "
                "the script switches back to it and removes the modified one.\f"
                + ("Now on the author's core:\n" + "\n".join("- " + (v if core_name(k).split("-")[0] == v else f"{core_name(k)}: {v}") for k, v in own) + "\f" if own else "") + table)
    return {
        "rotate": lambda: "- upside down? press A\n- A steps CW, CCW, normal\n" + "\n".join(f"- {m.upper()} {place}: {games(m)} games" for m in ("cw", "ccw") if checks[m])
                  + ("\n- folders stay as they are" if st.get("hand_menus") else ""),
        "both": lambda: f"- CW: {games('cw')} games\n- CCW: {games('ccw')} games\n- off: this screen's only",
        "mode": lambda: mode_help(mode_of(checks), st, checks),
        "arcade_hdmi": lambda: type_help(checks),
        "arcade_attract": lambda: ("\x02Needs the new TATE Arcade\n" if key == "arcade_attract" and A.here() and not A.attracts() else "") + "- the games of the list\n- without ROMs: skipped\n- a random one each time\n- a button: that game stays\n- off: the list stays up",
        "arcade_attract_start": lambda: f"- time untouched at the list\n- any button starts it over\n- {each_value('arcade_attract_start')}",
        "arcade_attract_change": lambda: f"- then the next random game\n- {each_value('arcade_attract_change')}",
        "arcade_attract_resume": lambda: "- a button stops the changes\n" + ("- this long untouched: go on" if checks["arcade_attract_resume"] else "- never: that game stays up") + f"\n- {each_value('arcade_attract_resume')}",
        "arcade_attract_left": lambda: "- for a game from the list\n- on: resume once it's idle\n- off: an idle game stays up" + "\n\x02No effect: Resume after\nis set to never" * (not checks["arcade_attract_resume"]),
        "arcade_attract_sound": lambda: "- off: silent until a press\n- on: every game is heard",
        "arcade_start": lambda: "- on: the list opens at once\n- off: MiSTer starts as usual\n- any time: TATE_Arcade in\n  Scripts opens it",
        "arcade_hold": lambda: ("- hold 10 s in the game list\n- MiSTer's menu then stays\n  until you pick Reboot there\n- players can do it too\n- off: only with a keyboard" if checks["arcade_start"] else
                        "- hold 10 s in the game list\n- always on while Start at\n  power-on is off"),
        "arcade_coin": lambda: ("\x02Needs the new TATE Arcade\n" if key == "arcade_coin" and A.here() and not A.coins() else "") + "- each press of Start puts a\n  coin in, then starts\n- continues too\n- for games from the list\n- Coin still works",
        "arcade_all": lambda: ("- all: the alternates too" if checks["arcade_all"] and not hides_alts(checks) else "- main: one version of each") + "\n- hidden games stay out",
        "arcade_pics": lambda: "- 15 MB, downloaded once\n- they come after Install\n- off: longer names fit",
        "arcade_layout": lambda: f"- {len(A.PICKS['arcade_layout'])} to pick from\n- every theme fits each one" + ("\n- a new one can load the\n  pictures again, larger" if checks["arcade_hdmi"] else ""),
        "arcade_look": lambda: f"- {len(A.PICKS['arcade_look'])} to pick from\n- the layout stays the same",
        "arcade_repeat": lambda: "- a push: one game or page\n- held: it repeats\n- pages repeat slower",
        "scaler": lambda: ("- direct_video sends games\n  past MiSTer's scaler\n- those games are " + ("left out" if only else "in Other") + "\f" + scaler_list(checks) if V.direct_video(*V.GENERAL_SECTIONS) and not checks["scaler"] else
                   "- for games that can't flip\n" + "\x02For a 15 kHz CRT only\n" * (not why_not("scaler", st, checks)) + f"- {number(checks, {m: c[m]['scaler'] for c in [cnt()] for m in ('cw', 'ccw')}, 'more games')}\n"
                   "- keeps any 15 kHz mode\n- else adds one for the CRT\n- off: those games " + ("left out" if only else "in Other") + "\f" + scaler_list(checks)),
        "romcheck": lambda: "- found in Other, Missing ROMs\n" * (not only) + "- Install puts them back once\n  their ROMs are here\n- off: they stay listed",
        "romscan": lambda: "- only looks, changes nothing" + (f"\n- last scan {_cache['scan_at']}\n" + scan_games(checks) if _cache.get("scan_at") and scanned(checks) is not None else ""),
        "romlist": lambda: missing_help(checks),
        "organize": lambda: organize_help(checks),
        "sam": lambda: sam_help(st, games),
        "status": lambda: "- versions, games, settings",
        "rescan": lambda: "- Install remembers games\n  that didn't change\n- after this it reads every\n  game file again, once\n- if a change goes unnoticed",
        "undo": lambda: "- goes back to:\n  " + undo_name(undoable()) + "\n- asks before it starts",
        "options": lambda: "- TATE Arcade's look\n" * checks["arcade"] + "- games, cores and fixes\n" + "- folders, SAM\n" * (not only) + "- updates and status",
        "authors": lambda: f"- {authors_added(checks)} of {len(main_authors())} added\n- more cores, more games\n- more vertical games: {'on' if checks['more'] else 'off'}",
        "coinstart": lambda: "- main button on A\n- Coin: Select, Start: Start\n- no Pause, Service, cheats\n- official games unchanged\n- saved maps are kept",
        "checkupd": lambda: "- script and game database\n- asks before downloading\fInstalled:\n" + vline().replace(" / ", "\n"),
        "Back": lambda: "- Install on the Setup page\n  applies the changes",
        # the buttons' help: one page (Left/Right picks a button there), the details are in the window that opens
        "Install": lambda: install_help(st, checks) if not any(st["state"]["menus"][m]["installed"] for m in ("cw", "ccw")) else (f"- author's core runs {off} game{'s' * (off > 1)}\n" if off else "") + (f"- update_all changed {ch - off} game{'s' * (ch - off > 1)}\n" if ch > off else "")
                   + "- remove unselected options\n- tidy up after update_all\n- saved options kept",
        "Remove": lambda: "- pick what goes\n- original games stay",
        "Exit": lambda: exit_help(st, checks),
        "Cancel": lambda: "- close, remove nothing",
    }.get(key, lambda: "")()      # a line or button with no help here: none

# ---------------------------------------------------------------- MiSTer SAM (Super Attract Mode)
# "TATE games in SAM": Install writes SAM's arcade game list,
# Scripts/.MiSTer_SAM/SAM_Gamelists/arcade_gamelist_custom.txt, with the full path of every game in the menu the Screen line names
# (flipped copies, as-is links), and sets corelist in MiSTer_SAM.ini to arcade. SAM (samd) from 2026-12-11 (commit 186b2b2) reads it
# by itself and takes a line with "/" as that exact path, also outside _Arcade, and follows links (tested on a spare: only the
# listed games played, flipped copies from their own MRA). Older SAM can't, so the line greys out.
SAM_DIR = V.SAM_DIR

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
    if _helper:     # the menu: never wait on samd or the network (up to ~7 s offline); the helper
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
    """the menu SAM plays (as vm.sam_menu): the one Screen names when it is selected, else the only selected menu"""
    if sam_ver() != "new": return None
    c = st.get("checks") or {}; r = {"cw": "cw", "ccw": "ccw"}.get(st["rot"])
    if r and c.get(r, True): return r
    on = [m for m in ("cw", "ccw") if c.get(m)]
    return on[0] if len(on) == 1 else None

def sam_why(st=None):
    c = (st or {}).get("checks") or {}
    if sam_ver() == "new" and st and not (c.get("cw") or c.get("ccw")): return "Select a CW or CCW folder"
    return {"none": "Needs MiSTer SAM", "old": "Needs a newer SAM"}.get(sam_ver(), "Needs a turned screen")

def sam_help(st, n):
    v = sam_ver()
    if v == "none": return "\x02SAM isn't installed\nInstall SAM with\nupdate_all or SAM's own\ninstaller to use this."
    d = sam_date()
    if v == "old": return f"- plays only TATE games\n\x02Needs a newer SAM\n- update it in SAM's menu"
    found = f"\x01SAM build {d}" if d else "\x01SAM found"
    m = sam_menu(st)
    if not m: return f"- set Screen to CW or CCW\n{found}"
    how = ", as Screen says" if m == st["rot"] else " (the only one)"
    return "\x02TATE Arcade pauses SAM\n" * bool(st["checks"]["arcade"] and st["checks"]["arcade_start"]) + f"- SAM: no other systems\n- {m.upper()} folder{how}\n- {n(m)} games, flips included\n- off: SAM as before\n{found}"

def scan_games(checks):
    m = scanned(checks)
    return "- missing ROMs:\n  " + number(checks, {k: len(v) for k, v in m.items()})

def missing_help(checks):
    """Show missing games: how many"""
    m = scanned(checks)
    if m is None: return "- scans first, then lists them\n- A on a game: its files"
    return "- no ROMs found" if no_roms() else f"- {missing_count(checks)}\n- A on a game: its files"

def missing_menus(checks):
    """{menu: its games with missing ROMs}, for the menus whose numbers count"""
    m = scanned(checks) or {}
    return {x: m.get(x, {}) for x in counted(checks)}

def missing_count(checks):
    """their number, by menu, as Install says it"""
    return number(checks, {x: len(l) for x, l in missing_menus(checks).items()})

def missing_games(checks):
    """every game with missing ROMs of these menus, once, by name: {name: (row, game fix)}"""
    return dict(sorted(((V.file_title(g), (g, f)) for l in missing_menus(checks).values() for g, f in l.values()), key=lambda x: x[0].lower()))

def rom_rows(name, g, fix):
    """a game's page: the files it needs, the MAME set they are in, where they go and what is wrong now"""
    f = V.rom_facts(g, rom_src(g, fix)); many = len(f["zips"]) > 1
    rows = [(name, S.WARN), {"gap": .5}, {"h": "FILES IT LOOKS IN" if many else "FILE NEEDED"}] + f["zips"] + (["- add each one your set has"] if many else [])
    rows += [{"gap": .5}, {"h": "FOUND IN"}, f["set"]] + [f"- {t}" for t in f["types"]]
    rows += [f"- also needs {x}" for x in f["files"]] or ["- no CHD needed"]
    return rows + [{"gap": .5}, {"h": "PUT IT IN"}, *f["dirs"], {"gap": .5}, {"h": "NOW"}, f"- {f['now']}"]

def rom_pages(scr, miss, i):
    """the page of one game; Next goes on to the next one in the list. Returns the game it was left at"""
    names = list(miss)
    while True:
        b = page(scr, "Missing ROMs", rom_rows(names[i], *miss[names[i]]), ["Next", "Back"] if i + 1 < len(names) else ["Back"])
        if b != 0 or i + 1 >= len(names): return i
        i += 1

def missing_screen(scr, st, checks, cnt):
    """Show missing games: the games with missing ROMs in one list; A opens a game's page"""
    if scanned(checks) is None: scan_roms(scr, checks)
    miss = missing_games(checks); names = list(miss)
    if not names or no_roms(): scan_done(scr, checks); return
    if isinstance(scr, Plain):
        while True:
            print(f"\n== Missing ROMs ==\n- {missing_count(checks)}\n" + "\n".join(f"{i + 1:>4}  {n}" for i, n in enumerate(names)))
            k = input("Number (Enter: back): ").strip()
            if not k.isdecimal() or not 0 < int(k) <= len(names): return
            print(S.as_text(rom_rows(names[int(k) - 1], *miss[names[int(k) - 1]])))
    at = [0]; ids = [f"rom:{i}" for i in range(len(names))]; xl = dict(zip(ids, names))
    xl.update(_back="Back to Games", _stat=lambda: missing_count(checks))
    def files(n): zips = V.rom_facts(miss[n][0], rom_src(*miss[n]))["zips"]; return "- " + ", ".join(zips if len(zips) < 4 else zips[:2] + [f"{len(zips) - 2} more"])
    xd = {k: (lambda n=n: files(n)) for k, n in zip(ids, names)}; xd["Back"] = lambda: ""
    def act(it, b):
        if b: return True
        at[0] = rom_pages(scr, miss, int(it[4:])); return "again"
    XS.update({k: "Files it looks in:" for k in ids})
    try:
        while list_screen(scr, st, checks, cnt, ids, ["Back"], "Missing ROMs", act, xl, xd, win=13 if scr.rows > 20 else 8, focus0=at[0], jump=True) == "again": pass
    finally:
        for k in ids: XS.pop(k, None)

# ---------------------------------------------------------------- ticks
def auto_hdmi(checks): return checks["hdmi_ini"] and not checks["scaler"]      # as V.arcade_hdmi picks it while TATE Arcade is off
def auto_hdmi_now(checks): return V.arcade_hdmi({"scaler": checks["scaler"]})     # and as it is installed now

def auto_screen(checks): return checks["open_screen"] and not checks["hand_type"]

def ticks_of(checks):
    t = {k: bool(checks[k]) for k in ("cw", "ccw", "scaler", "modcores", "fbflips", "mras", "gamefixes", "romcheck", "noadult", "no50", "noalt", "newdir", "sam", "coinstart", "onemap", "arcade", "arcade_only", "arcade_all", "arcade_pics", "arcade_start", "arcade_hold", "arcade_coin", "arcade_volume", "more")}
    t.update({k: checks[k] for k in (*A.PICKS, *A.ATTRACT)}, hide=False, boot=False)          # both gone from the menu: Install shows hidden games again, takes an old boot line out
    if auto_screen(checks):
        if auto_hdmi_now(checks) or not V.arcade_auto({}): t["arcade_hdmi"] = None       # Auto again: Install doesn't keep the screen it is set up for
    elif checks["open_screen"] or checks["arcade_hdmi"] != auto_hdmi(checks) or checks["arcade_hdmi"] != auto_hdmi_now(checks): t["arcade_hdmi"] = checks["arcade_hdmi"]       # only a pick by hand, or one that MiSTer.ini doesn't give by itself
    return {"ticks": t, "organize": list(ORDER) if checks["organize"] else [], "names": dict(checks["names"]), "authors": sorted(checks["authors"]), "authors_offered": list(V.AUTH_ON)}

def init_checks(st):
    """the ticks as installed (and that as the baseline Exit compares with); a first run gets the defaults"""
    s = st["state"]; sm = s["menus"]
    checks = {"cw": sm["cw"]["installed"], "ccw": sm["ccw"]["installed"],
              "scaler": sm["cw"]["scaler"] + sm["ccw"]["scaler"] > 0, "organize": s["organize"],
              "modcores": s.get("modcores", True), "fbflips": s.get("fbflips", True), "mras": s.get("mras", s.get("modcores", True)), "gamefixes": s.get("gamefixes", True), "romcheck": s.get("romcheck", False),
              "noadult": s.get("noadult", False), "no50": s.get("no50", True), "noalt": s.get("noalt", False), "newdir": s.get("newdir", True), "coinstart": "coinstart" in V.settings()["ticks"] and s["coinstart"], "onemap": s.get("onemap", False), "names": dict(s.get("names") or V.DIRS),
              "sam": s.get("sam", False), "arcade": s.get("arcade", False), "arcade_only": s.get("arcade_only", False), "arcade_pics": V.arcade_pics_on(), "arcade_hdmi": V.arcade_hdmi(), "hdmi_ini": V.arcade_hdmi_ini(kept=V.arcade_on_hdmi({"arcade": V.record("arcade")})), "open_screen": V.arcade_auto({"arcade_hdmi": None}),
              "arcade_all": bool(V.settings()["ticks"].get("arcade_all")), "more": bool(V.settings()["ticks"].get("more")), "arcade_start": V.arcade_start(), "arcade_hold": V.arcade_hold(), "arcade_coin": V.arcade_coin(), "arcade_volume": V.arcade_volume(), **{k: V.arcade_pick(k) for k in A.PICKS}, **{k: V.arcade_attract(k) for k in A.ATTRACT}, "authors": sorted(k for k, v in V.authors_state().items() if v == "ours")}      # Extra core authors: our downloader .ini files
    checks["hand_type"] = V.settings()["ticks"].get("arcade_hdmi") is not None or checks["open_screen"] and not V.arcade_auto()      # on for a CRT since before there was Auto: as picked
    st["saved"] = json.dumps(ticks_of(checks), sort_keys=True); st["base"] = {k: checks[k] for k in COUNTED}
    if "coinstart" not in V.settings()["ticks"]: checks["coinstart"] = True      # on by default; menus installed before it was there get it at the next Install
    checks["authors"] = sorted({*checks["authors"], *V.authors_default()})      # the same for these
    screen_facts(st, checks); st["arcade_auto"] = bool(s.get("first_run")); st.pop("before_only", None); kept = V.settings().get("before_only")
    if s.get("arcade_only") and isinstance(kept, dict): st["before_only"] = kept
    if st["arcade_auto"]:      # never installed: Organized folders on (an install keeps its own), TATE Arcade only where it can run
        checks["organize"] = True; default_mode(checks, not st["cant"])      # main() looks for ROMs after this
    elif V.arcade_on(): checks.update(arcade=True, arcade_only=V.arcade_only())      # picked, but Install couldn't get it: still to install
    # the menus follow the saved Screen line (CW: CW menu, CCW: CCW menu, Normal: CW menu) unless both are on or they were picked
    # by hand in an earlier version: the saved "menus_by_hand" setting, or installed menus that differ from what Screen would give.
    # TATE Arcade only has one list, and that follows Screen
    want = follow(st["rot"])
    inst = sm["cw"]["installed"] or sm["ccw"]["installed"]
    st["hand_menus"] = inst and not s.get("arcade_only") and (bool(V.settings().get("menus_by_hand")) or any(sm[m]["installed"] != want[m] for m in want))
    if not st["hand_menus"]: checks.update(want)      # nothing installed: no earlier pick to keep
    return checks

def follow(rot):
    """the menu that belongs to this Screen line"""
    return {"cw": rot != "ccw", "ccw": rot == "ccw"}

def arcade_default(st): return not st["cant"] and not no_roms()

def mode_of(checks):
    """what Install makes: "only" (TATE Arcade's list), "plus" (the list and the folders) or "menus" (the folders)"""
    return "menus" if not checks.get("arcade") else "only" if checks.get("arcade_only") else "plus"

def default_mode(checks, runs):
    """the mode of a first Install. runs: TATE Arcade can run here"""
    checks.update(arcade=runs, arcade_only=runs)

def set_mode(st, checks, mode):
    """a mode picked by hand. "TATE Arcade only" has one menu and no SAM: what was picked of these is kept, also through an Install (do_install), and back with the next mode"""
    was = mode_of(checks); st["arcade_auto"] = False       # Screen leaves it alone from now on
    checks.update(arcade=mode != "menus", arcade_only=mode == "only")
    if mode == "only" and was != "only":
        st["before_only"] = dict({k: checks[k] for k in ("cw", "ccw", "sam")}, hand=st["hand_menus"])
        checks.update(follow(st["rot"]), sam=False); st["hand_menus"] = False
    elif was == "only" and mode != "only" and "before_only" in st:
        old = {k: bool(st["before_only"].get(k)) for k in ("cw", "ccw", "sam", "hand")}; del st["before_only"]
        st["hand_menus"] = old["hand"] and (old["cw"] or old["ccw"]); menus = old if st["hand_menus"] else follow(st["rot"])
        checks.update(cw=menus["cw"], ccw=menus["ccw"], sam=old["sam"])

def mode_help(mode, st, checks):
    m = arcade_menu(st, checks).upper(); both = checks["cw"] and checks["ccw"]
    if mode != "menus" and st["cant"]: return "\x02It can't show its picture\n- MiSTer's menu stays" + "\n- HDMI screen? Change\n  Screen type first" * (st["type_counts"] and not st["hdmi"])
    note = "" if mode == "menus" or st["state"].get("arcade") else "\x02No ROMs found\n" if no_roms() else "\x02New here: test and report\n" if V.arcade_new(st["hdmi"]) else ""
    return note + {
        "only": f"- a frontend game list opens\n  in place of MiSTer's menu\n- no {m} folder in MiSTer's\n  normal main menu\n- few files, short Install\n- folder options come with\n  the other modes",
        "plus": "- a frontend game list opens\n  in place of MiSTer's menu\n- MiSTer's normal main menu\n  has " + ("CW and CCW folders" if both else f"a {m} folder") + " too\n- press Esc, then Y to see it\n- most files, long Install",
        "menus": "- MiSTer's normal main menu\n  opens, with " + ("CW+CCW folders" if both else f"a {m} folder") + "\n- pick a game there, as usual\n- works with SAM, any screen"}[mode]

MODE_SHORT = {"only": "Only the TATE Arcade frontend", "plus": "The frontend, and folders too", "menus": "No frontend, only folders"}
def mode_screen(scr, st, checks, cnt):
    """Install mode: what each one is, and the pick. Nothing changes until Install"""
    now = mode_of(checks)
    xl = {k: ("(*) " if k == now else "( ) ") + v for k, v in MODES.items()}
    xl.update(_back="Back to Setup", _stat=lambda: "Install applies the change")
    def act(it, b):
        if it and greyed(it, "", st, checks): return None
        if it: set_mode(st, checks, it)
        return True
    XS.update(MODE_SHORT)
    try: list_screen(scr, st, checks, cnt, list(MODES), ["Back"], NAMES["mode"], act, xl, {k: (lambda k=k: mode_help(k, st, checks)) for k in MODES}, focus0=list(MODES).index(now))
    finally:
        for k in MODES: XS.pop(k, None)

def set_both(scr, st, checks):
    """"Both CW and CCW": on adds the other menu, off leaves the one for this screen"""
    on = checks["cw"] and checks["ccw"]; st["hand_menus"] = not on
    checks.update(follow(st["rot"]) if on else {"cw": True, "ccw": True})
    s = V.settings()
    if s.pop("menus_by_hand", None): save_settings(scr, s)      # an earlier version's pick: the Screen line counts again

def next_type(checks):
    """Screen type, one step on: Auto (where MiSTer.ini leaves it open), HDMI, CRT"""
    if checks["open_screen"] and checks["hand_type"] and not checks["arcade_hdmi"]: checks["hand_type"] = False
    else: checks.update(hand_type=True, arcade_hdmi=not checks["arcade_hdmi"])

def type_help(checks):
    """Screen type: what the shown value does, and what MiSTer.ini says"""
    out = "- only TATE Arcade uses it\n" * (not checks["arcade"])
    if V.arcade_direct(): return out + "- a CRT's picture over HDMI\n\x01direct_video=1 is on"
    hdmi = checks["arcade_hdmi"]; ini = None if V.arcade_setup() is None or V.arcade_auto({}, {}) else V.arcade_hdmi_ini(); auto = V.arcade_direct_auto()
    out += "- Picture for an HDMI screen" if hdmi else "- Now: picture for a CRT\n- HDMI shows it too,\n  stretched" if auto_screen(checks) else "- Picture for a CRT"
    out += "\n- converter: found by itself" * auto + (f"\n\x02Don't use with a CRT {'without a converter' if auto else 'connected'}" if hdmi else "")
    if V.arcade_setup() is None: return out
    if ini is None: return out + "\n\x01MiSTer.ini doesn't say"
    return out + f"\n{chr(1 if ini == hdmi else 2)}MiSTer.ini says {'HDMI' if ini else 'CRT'}"

def screen_facts(st, checks):
    """what this Screen type means for TATE Arcade: why it can't run with it, and whether the other type would change that"""
    st["hdmi"] = checks["arcade_hdmi"]; st["cant"] = V.arcade_cant(st["hdmi"]); st["type_counts"] = bool(st["cant"]) != bool(V.arcade_cant(not st["hdmi"]))

def pending(st, checks):
    if json.dumps(ticks_of(checks), sort_keys=True) != st["saved"]: return True
    if arcade_moved(st, checks): return True
    if st["state"].get("arcade_only") and mode_of(checks) != "only": return True       # turned off over SSH: its games are only in the list
    sm = st["state"].get("sam_menu")      # SAM on: Screen picked the other menu since Install (its list is that menu's after Install)
    return bool(checks.get("sam") and sm and sam_menu(st) and sm != sam_menu(st))

def arcade_menu(st, checks):
    """the menu TATE Arcade lists after Install (as vm.arcade_menu)"""
    return st["rot"] if checks.get(st["rot"]) else "cw" if checks["cw"] else "ccw"

ARCADE_TICKS = ("arcade", "arcade_only", "arcade_all", "arcade_pics", "arcade_start", "arcade_hold", "arcade_coin", "arcade_volume", *A.PICKS, *A.ATTRACT)
def arcade_pending(st, checks):
    was = json.loads(st["saved"])["ticks"]
    return ticks_of(checks)["ticks"].get("arcade_hdmi") != was.get("arcade_hdmi") or any(checks[k] != was.get(k, False) for k in ARCADE_TICKS) or arcade_moved(st, checks)

def arcade_moved(st, checks):
    """it lists the other menu after Install: Screen was turned"""
    return bool(checks["arcade"] and st["state"].get("arcade") and st["state"].get("arcade_menu") != arcade_menu(st, checks))

def waiting(st, checks):
    """the reminder to press Install: what update_all or new game data left to do, else ticks that aren't installed yet.
    Before the first Install the menu says "Not installed": only that there are no ROMs"""
    if not any(m["installed"] for m in st["state"]["menus"].values()): return "No ROMs: run update_all first" if no_roms() else ""
    if st["state"].get("arcade_stopped"): return "TATE Arcade stopped: Install"
    c = st["state"].get("changes", {}); n, off = c.get("todo", 0), c.get("to_official", 0)
    if n and n == c.get("arcade"): return "TATE Arcade: press Install"
    if n and n == off: return f"Now on the author's core: {n}"
    if n: return f"update_all changed {n} game{'s' * (n > 1)}"
    if st["state"]["old_menus"] or st["state"].get("old_data"): return "Install updates the " + ("list" if mode_of(checks) == "only" else "folders")
    return "Changes not installed yet" if pending(st, checks) else ""

def rename_pending(st, checks):
    return any(st["state"]["menus"][m]["installed"] and checks["names"][m] != st["state"]["names"][m] for m in ("cw", "ccw"))

def shown_games(checks):
    """{menu: games in the main list}. TATE Arcade only: the ones its list shows, so the alternates only when Games to show has them"""
    return {m: c["main"] - (c["alts"] if mode_of(checks) == "only" and not checks["arcade_all"] else 0) for m, c in tally(checks).items()}

def shown_key(checks):
    """what shown_games depends on"""
    return tally_key(checks), mode_of(checks) == "only", bool(checks["arcade_all"])

def give(st, checks):
    """{menu: (games, scaler games) or None (off)} that Install would give with the current ticks: the installed numbers, changed by what
    the touched ticks add or take away; a menu that isn't installed: the numbers Install would give on this MiSTer"""
    sm = st["state"]["menus"]; now = tally(checks); before = dict(checks, **st["base"]); was = tally(before); n = shown_games(checks); n0 = shown_games(before); out = {}
    rec = _cache.get("at_install")
    if rec is None: rec = _cache["at_install"] = V.settings().get("tally_at_install") or {}       # what tally gave at the last Install: a newer script may count another way
    if rec.get("key") != COUNT_VER + repr(shown_key(dict(checks, **st["base"]))) or rec.get("at") != st["state"].get("installed_at"): rec = {}     # counted another way (an older script), or an Install from the command line since: not used
    for m in ("cw", "ccw"):
        sc = now[m]["scaler"] if checks["scaler"] else 0
        if not checks[m]: out[m] = None
        elif not sm[m]["installed"]: out[m] = (n[m], sc)
        else: out[m] = (max(0, sm[m]["games"] + n[m] - rec.get(m, n0[m])),
                        max(0, sm[m]["scaler"] + sc - (was[m]["scaler"] if st["base"]["scaler"] else 0)))
    return out

def status_line(st, checks):
    """what the ticks give, on one line (the screens other than the main one)"""
    g = {m: v for m, v in give(st, checks).items() if v}; sc = sum(v[1] for v in g.values()); more = f"  Scaler {sc}" if checks["scaler"] else ""
    if len(g) == 1: m = next(iter(g)); return f"{m.upper()} {'list' if mode_of(checks) == 'only' else 'folder'}: {g[m][0]}" + (more or " games")
    return "  ".join(f"{m.upper()} {v[0]}" for m, v in g.items()) + more

SAMCOL = {"new": 0x55FF55, "old": 0xFF5555, "none": 0xFFFF55}     # the SAM line's word: Found green / Found red (too old) / Missing yellow
HELPCOL = {"\x01": 0x55FF55, "\x02": 0xFFFF55, "\x03": 0xFF5555}     # a help line starting with \x01 is green, \x02 yellow

def help_lines(text, width, room=0):
    """a help text as lines. A coloured line is a state or a warning: it stands apart, with an empty line before and after it, unless
    that would take one more page of room lines"""
    import fbmenu as F
    lines = F.wrap(text, width); out = []
    for l in lines:
        if out and out[-1] and l and (out[-1][0] in HELPCOL) != (l[0] in HELPCOL): out.append("")
        out.append(l)
    return out if not room or -(-len(out) // room) <= -(-len(lines) // room) else lines

def for_state(text, line):
    """a help text without the lines about the state that the line isn't in: "- off: " while it is on, "- on: " while it is off"""
    drop = {"[X]": "- off: ", "[ ]": "- on: "}.get(line[:3]); out = []; gone = False
    if not drop: return text
    for l in text.split("\n"):
        gone = l.startswith(drop) or gone and l.startswith("  ")
        if not gone: out.append(l)
    return "\n".join(out)

def screen_type(hdmi, auto=False): return "Direct" if V.arcade_direct() else "HDMI" if hdmi else "Auto" if auto else "CRT"

def line_value(it, st, checks, g):
    """the number (or word) in front of a line's button"""
    if it == "rotate": m = arcade_menu(st, checks); return str(g[m][0]) if g[m] else ""
    if it == "o_attract": return "on" if checks["arcade_attract"] else "off"
    if it in TIMERS: return minutes(checks[it])
    if it == "arcade_all": return "all" if checks[it] and not hides_alts(checks) else "main"
    if it in A.PICKS: return A.PICKS[it][checks[it]]
    if it == "sam": return "Missing" if sam_ver() == "none" else "Found"      # green when it reads a game list, red when too old
    return ""

def why_not(it, st, checks):
    """why the line can't be changed now, or does nothing ("": it can)"""
    if it in ("only", "plus"): return st["cant"]
    if it == "fbflips" and not checks["modcores"]: return "Needs Modified core files"
    if it == "sam" and not sam_menu(st): return sam_why(st)
    if it == "arcade_hdmi" and V.arcade_direct(): return "Set in MiSTer.ini"
    if it == "arcade_hold" and not checks["arcade_start"]: return "On: Start at power-on is off"
    if it == "arcade_all" and hides_alts(checks): return "Hide alternates is on"
    if it == "scaler": return V.scaler_cant() or ("For a 15 kHz CRT only" if checks["arcade_hdmi"] and "arcade_hdmi" in main_items(st, checks) else "")
    return ""

def greyed(it, text, st, checks):
    """A does nothing on this line. Scaler games can always be turned off"""
    return text.startswith("[#]") or bool(why_not(it, st, checks)) and not (it == "scaler" and checks[it])

def verb(it, text):
    """what A does on this line"""
    return "turn" if it == "rotate" else "change" if it in CHANGES else "on/off" if text.startswith("[") else "open" if it in OPENS or it.startswith("rom:") else "pick" if text.startswith("(") else "run"

# ---------------------------------------------------------------- drawing
DESC = {"key": None, "pg": 0, "n": 1}       # the help box: which text, which page, how many pages

PULSE = (1, .88, .75, .63, .53, .63, .75, .88)      # the light bar's brightness, until the first key: it shows where the cursor is
_pulse = {"on": True, "n": 0, "draw": None}

def pulse(scr):
    """the next step of the light bar"""
    _pulse["n"] += 1; _pulse["draw"](); scr.flush()

def next_key(scr, wake=False):
    """the next key; the light bar pulses until the first one"""
    import fbmenu as F
    while True:
        raw = F.read_key(wake=wake, timeout=0.2 if _pulse["on"] else None)
        if raw is None: pulse(scr); continue
        if raw != F.WAKE: _pulse["on"] = False
        return raw

def draw_line(scr, st, checks, it, text, y, on, val):
    """one line of a list: its name, its number and its button"""
    import fbmenu as F
    W = scr.cols; box = re.match(r"([\[(])(.)[\])] (.*)$", text); pick = box and box.group(1) == "("; grey = greyed(it, text, st, checks)
    name = box.group(3) if box else text; face = F.STYLE["face"]
    if box and not pick: word, colour = {" ": ("OFF", face["off"]), "-": ("SOME", 0xA86400)}.get(box.group(2), ("ON", face["on"]))
    else: word, colour = verb(it, text).upper(), face["go"]
    if it.startswith("rom:"): word = ""      # a game in a long list: the whole line is its name
    if on: scr.box(0, y, W, y + 1, F.shaded(F.SEL, PULSE[_pulse["n"] % len(PULSE)]) if _pulse["on"] else F.SEL)
    c = 4 if pick else 2; end = W - 1 - len(word) - 2
    idle = it in A.ATTRACT and it != "arcade_attract" and not checks["arcade_attract"]       # it can be changed, but does nothing until Attract mode is on
    fg = F.SELFG if on else F.GREYED if grey else F.DIM if idle else F.FG
    if pick: F.pick_box(scr, 1, y, box.group(2) == "*", on)
    if not word:
        end = W - 1; mark = name[-1] if name.endswith((" ^", " v")) else ""
        if mark: name = name[:-2]; end -= 2; scr.text(W - 2, y, mark, F.SELFG if on else F.YEL)
        room = end - c; scr.text(c, y, name if len(name) <= room else name[:room - 2] + "..", fg); return
    F.face(scr, W - 1, y, f" {word} ", F.FACE_GREY if grey else face["lit"] if on else colour, 0x909090 if grey else 0x000000 if on else 0xFFFFFF)
    if val: end -= len(val) + 1
    if len(name) > end - 1 - c: name = SHORTER.get(it, name)
    if val:
        scr.text(end, y, val, F.SELFG if on else SAMCOL[sam_ver()] if it == "sam" else F.DIM if idle else F.HEAD)
        if not on and end - c - len(name) > 4:
            for x in range(c + 1 + len(name), end - 1): scr.text(x, y, ".", F.DOTS)
    while c + len(name) + 1 > end and ".." in name: name = name.replace("..", ".", 1)      # a dotted list line: fewer dots
    scr.text(c, y, name[:end - 1 - c], fg)

_ahead = {"on": False, "last": False}      # the helper runs beside the pages; the counts shown are the last start's
def draw_main(scr, st, checks, *a, **k):
    """the main menu, or a list of another screen. It never waits for a count: what isn't there yet shows as "...", and the page is drawn again when it is"""
    if _ahead["on"]: help_ahead(checks, _ahead["last"])
    _page.update(draws=True, wants=[])
    try: draw_page(scr, st, checks, *a, **k)
    finally:
        _page.update(draws=False, short=bool(_page["wants"]))
        if _helper: _helper.tell((dict(checks), _page["wants"]))

def so_far(f):
    """a page's text, or a word that it is being worked out"""
    try: return f()
    except Counting: return "Counting..."

def draw_page(scr, st, checks, focus, btn, cnt, items=None, buttons=BUTTONS, title="Setup", xl=None, xd=None, warn=None):
    import fbmenu as F
    xl, xd = xl or {}, xd or {}
    W, R = scr.cols, scr.rows; tall = R > 20             # turned screen: section titles; normal (horizontal) screen: fewer rows, a thin line instead
    g = give(st, checks); main = items is None; items = main_items(st, checks) if main else items
    # above the buttons: a screen's own notice, else a reminder to press Install
    note = warn() if callable(warn) else warn or ""; wait = waiting(st, checks)
    inst = any(st["state"]["menus"][m]["installed"] for m in ("cw", "ccw")); said = "Installed" if inst else "Not installed"
    if inst and (st["state"]["old_menus"] or st["state"].get("old_data") or st["state"].get("changes", {}).get("todo")): inst = False; said = "Update: press Install"
    y = 1.5 if tall else 1.25
    if main and tall:       # the turned screen: the logo in place of the title bar
        F.page(scr, 5.25); F.logo(scr, 0); scr.text(1, 4.1, said, F.INST if inst else F.WHITE); scr.text(W - 6, 4.1, "setup", F.HEAD); y = 5.25
    else: F.panel(scr, title, said if main else "", F.INST if inst else F.WHITE)
    if not main: scr.text(1, y, so_far(lambda: xl["_stat"]() if "_stat" in xl else status_line(st, checks)), F.DIM); y += 1.5 if tall else 1.25
    def text_of(it): return xl[it]() if callable(xl.get(it)) else xl.get(it) or label(it, checks, st)
    for i, it in enumerate(items):
        if it in HEADS:
            if tall: F.head(scr, y, HEADS[it]); y += 1
            elif i: F.rule(scr, y)
        line = lambda it=it, text=text_of(it), y=y, on=focus == i: draw_line(scr, st, checks, it, text, y, on, line_value(it, st, checks, g))
        line(); y += 1
        if focus == i: _pulse["draw"] = line
    # what the line does: one short line, then the help text; longer than its room: pages (Left/Right on an item line, PgUp/PgDn anywhere),
    # "\f" starts a new page
    on_item = focus < len(items); key = items[focus] if on_item else buttons[btn]
    if not on_item: _pulse["draw"] = lambda: None
    by = R - 2.25 if tall else R - 2; banner = note or wait       # pending changes: this line
    gap = 0.25 if tall else 0.1; bot = by - (1 if banner else 0) - (0.25 if tall else 0)
    y += gap; F.rule(scr, y); y += gap
    line = why_not(key, st, checks) or (xl["_back"] if key == "Back" and "_back" in xl else short_line(key, st, checks))
    if line: scr.text(1, y, line, F.SUM); y += 1
    room = max(1, int(bot - y + 0.01)); lines = []
    parts = so_far(lambda: xd[key]() if callable(xd.get(key)) else xd.get(key) or describe(key, st, checks, cnt)).split("\f")
    if on_item: parts[0] = for_state(parts[0], text_of(key))
    for i, part in enumerate(parts):
        w = help_lines(part, W - 2, room)
        if i < len(parts) - 1:
            while len(w) % room: w.append("")
        lines += w
    n = max(1, -(-len(lines) // room))
    if DESC["key"] != key: DESC.update(key=key, pg=0)
    DESC["n"] = n; DESC["pg"] = min(DESC["pg"], n - 1)
    for i, l in enumerate(lines[DESC["pg"] * room:DESC["pg"] * room + room]):
        if l[:1] in HELPCOL: scr.text(1, y + i, l[1:], HELPCOL[l[0]])       # a coloured help line (SAM's build date)
        else: scr.text(1, y + i, l, F.HELP)
    free = by - 1.15 - (y + len(lines)) if n == 1 else 0        # empty rows under the help: a picture, on the normal main menu the logo
    if main and not tall and free >= 4.1: F.logo(scr, by - 5.15)
    elif free >= 3.55: F.foot(scr, by - 4.65)
    if banner: scr.text(1, by - 1 - (0.1 if tall else 0), banner[:W - 2], F.YEL)
    F.draw_buttons(scr, by, buttons, btn, active=not on_item)
    at = f"{DESC['pg'] + 1}/{n}"      # of a long help text the word "help" has no room beside its page numbers
    F.hint_bar(scr, [("A", verb(key, text_of(key)) if on_item else "press")] * (not (on_item and greyed(key, text_of(key), st, checks))) + [("B", "exit" if main else "back")]
               + ([("<>", "page")] if on_item and key.startswith("rom:") else [("<>", "choose")] if not on_item and len(buttons) > 1 else [("<>" if DESC["pg"] else ">", at if n > 9 else "help " + at)] if on_item and n > 1 else []))
    scr.flush()

def page_key(raw, on_item):
    """Right/Left on an item line and PgDn/PgUp anywhere page the help text. All but Left go round"""
    import fbmenu as F
    if raw in F.KEY_PGDN or (on_item and raw in F.KEY_RIGHT): DESC["pg"] = (DESC["pg"] + 1) % DESC["n"]; return True
    if on_item and raw in F.KEY_LEFT and DESC["pg"] == 0 and DESC["n"] > 1: return True
    if raw in F.KEY_PGUP or (on_item and raw in F.KEY_LEFT): DESC["pg"] = (DESC["pg"] - 1) % DESC["n"]; return True
    return False

def busy(scr, text):
    """a wait box"""
    import fbmenu as F
    if isinstance(scr, Plain): print(text, flush=True); return
    r0 = scr.rows // 2 - 3
    scr.clear(F.BG); F.strip(scr, r0, r0 + 4); scr.text(2, r0 + 1.5, text[:scr.cols - 4], F.WHITE); scr.flush()

def progress(scr, title, rows, spin=0, **o):
    """a page without buttons: work under way"""
    if not isinstance(scr, Plain): S.draw(scr, title, rows, spin=spin, **o)

class Plain:   # no framebuffer (or VM_PLAIN=1): the same choices as numbered text
    cols, rows = 60, 24
    def close(self, keep=False): pass

def goodbye(scr, dropped):
    """left on the screen at Exit, while back_to_menu() presses the key the MiSTer waits for"""
    S.draw(scr, "Goodbye", ["Back to the Scripts menu..."] + ([{"gap": .5}, ("Changes were not installed", S.WARN), "- open the script again and press Install to use them"] if dropped else []), logo=True)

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
        os.setsid(); signal.signal(signal.SIGHUP, signal.SIG_IGN)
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

def page(scr, title, rows, buttons, sel=0, **o):
    """a page that waits for one of its buttons: its number, or None for B"""
    working(False)      # the work before it is saved (the ticks after an Install): a second copy may end this one now
    if not isinstance(scr, Plain): return S.ask(scr, title, rows, buttons, sel, **o)
    print(f"\n== {title} ==\n{S.as_text(rows)}")
    if len(buttons) == 1: input(f"[{buttons[0]}] "); return 0
    a = input(" / ".join(f"{i + 1}={b}" for i, b in enumerate(buttons)) + ": ").strip()
    return int(a) - 1 if a.isdecimal() and 0 < int(a) <= len(buttons) else None

def ask(scr, title, body, buttons, sel=0):
    """a page of plain text; a line starting with \\x01 is green, \\x02 yellow, \\x03 red"""
    return page(scr, title, [{"gap": .5} if not l else (l[1:], HELPCOL[l[0]]) if l[0] in HELPCOL else l for l in body.split("\n")], buttons, sel)

def trouble(scr, title, what, changed, todo, buttons=("OK",)):
    """every error: what happened, what changed, what to do"""
    return page(scr, title, [(what[0], S.BAD), *what[1:], {"gap": .5}, {"h": "WHAT CHANGED"}, *changed, {"gap": .5}, {"h": "WHAT TO DO"}, *todo], buttons,
                right="Problem", rcol=0xFFB0A0, back=buttons[-1].lower() if len(buttons) > 1 else "back")

def open_screen(rot):
    if os.environ.get("VM_PLAIN") or not os.path.exists("/dev/fb0"): return Plain()
    try:
        import fbart, fbmenu
        fbmenu.use_style(fbart.STYLES[pick_style("")])
        fs = os.environ.get("VM_FBSIZE")         # lag tests: draw into a file this size (e.g. 640x240, the 15 kHz page) instead of /dev/fb0
        if fs: return fbmenu.FBScreen(rot, fbpath="/tmp/vm_fbtest.raw", size=tuple(int(x) for x in fs.split("x")))
        return fbmenu.FBScreen(rot, lent=A.on_screen)
    except Exception: return Plain()

# ---------------------------------------------------------------- actions
def author_rows(checks):
    """the questions before an Install: the core authors it adds to update_all"""
    st = V.authors_state(); new = [a[1] for a in V.authors() if a[0] in checks["authors"] and not st[a[0]]]
    return [{"gap": .5}, {"h": "ADDED TO UPDATE_ALL"}, *(["- " + n for n in new] if len(new) < 4 else [f"- {len(new)} core authors"])] if new else []

def counted_all(scr, st, checks):
    """the numbers of these ticks, for a question that names them: the helper may still be at it"""
    both = [tally_key(x) for x in (checks, dict(checks, **st["base"]))]
    if all(("tally",) + k in _cache for k in both): return
    busy(scr, "Counting the games...")
    if _ahead["on"]:
        help_ahead(checks, _ahead["last"])
        if _helper: _helper.tell((dict(checks), [("tally", dict(checks)), ("tally", dict(checks, **st["base"]))]))
    while _helper and _helper.pid and not all(("tally",) + k in _cache for k in both): time.sleep(0.05)
    for x in (checks, dict(checks, **st["base"])): tally(x)

def ask_install(scr, st, checks):
    """the question before every Install: what it makes, and what differs from now. The cursor is on Install: keys still held from the page before don't count"""
    counted_all(scr, st, checks)
    mode = mode_of(checks); only = mode == "only"; was = [m for m in ("cw", "ccw") if st["state"]["menus"][m]["installed"]]
    if only and not st["state"].get("arcade_only") and was: return ask_only(scr, st, checks)
    menus = [arcade_menu(st, checks)] if only else [m for m in ("cw", "ccw") if checks[m]]; g = give(st, checks); word = "list" if only else "folder"
    both = lambda ms: " and ".join(m.upper() for m in ms) or "none"
    rows = [{"k": "Mode", "v": MODES[mode]}, {"k": "Screen", "v": ROT_NAME.get(st["rot"], "Normal")}] + [{"k": f"{m.upper()} {word}", "v": f"{g[m][0]:,} games" if g.get(m) else "-"} for m in menus]
    if was and was != menus: rows += [{"gap": .5}, (f"! Now {both(was)}, changes to {both(menus)}", S.WARN)]
    return page(scr, "Install now?", rows + author_rows(checks) + [{"gap": .5}, "- it takes a few minutes", "- don't turn off the MiSTer"], ["Install", "Back"], fresh=True) == 0

def undoable():
    """what was installed before the last Install, as settings.json keeps it (see before_install), or None"""
    u = V.settings().get("undo"); return u if isinstance(u, dict) and isinstance(u.get("ticks"), dict) else None

def undo_name(u):
    """what Undo last install goes back to, in a few words"""
    if not u or not u["ticks"]: return "nothing installed"
    t = u["ticks"]; menus = " + ".join(m.upper() for m in ("cw", "ccw") if t.get(m))
    return f"{MODES[mode_of(t)]}, {u.get('menu_rot', 'cw').upper() if mode_of(t) == 'only' else menus}"

def before_install(st):
    """what is installed now, for Undo last install: the settings the setup installed it with. "open" until the Install that follows
    has finished, so the tries after one that stopped partway keep what was there before the first. None when settings.json doesn't know"""
    s = V.settings(); sm = st["state"]["menus"]; old = undoable()
    if old and old.get("open"): return old
    u = {"open": True, "ticks": {}, "authors": sorted(k for k, v in V.authors_state().items() if v == "ours"), "authors_offered": s.get("authors_offered", [])}
    if any(sm[m]["installed"] for m in sm):
        if not s["ticks"]: return None
        u.update({k: s[k] for k in ("ticks", "organize", "names", "before_only") if k in s})
        u["menu_rot"] = st["state"].get("arcade_menu") or next(m for m in (s.get("rot_at_install"), s["menu_rot"], "cw", "ccw") if m in sm and sm[m]["installed"])
    return u

def keep_undo(scr, u):
    s = V.settings(); s.pop("undo", None)
    if u: s["undo"] = u
    save_settings(scr, s)

def undo_install(scr, st, checks):
    """Options, Undo last install: an Install with the settings of the one before; nothing was there before: everything it made goes.
    True once done"""
    u = undoable(); t = {k: u[k] for k in ("organize", "names", "authors", "authors_offered") if k in u}
    t["ticks"] = u["ticks"] or dict.fromkeys(("cw", "ccw", "arcade", "arcade_only", "sam", "scaler"), False)
    if u.get("menu_rot") and V.settings()["menu_rot"] in V.DIRS: t["menu_rot"] = u["menu_rot"]
    def lost(c): return sum(c[m]["changed"] for m in c if m in V.DIRS and st["state"]["menus"][m]["installed"] and not t["ticks"].get(m))
    busy(scr, "Reading..."); n = lost(json.loads(vm("cfgcheck")))
    gone = [{"gap": .5}, {"h": "CHANGED SETTINGS"}, {"k": "Deleted", "v": f"{n:,}"}, "- a backup is kept"] * bool(n)
    rows = [{"h": "GOES BACK TO"}, "- " + undo_name(u), *gone, {"gap": .5}, {"h": "STAYS"}, "- original games and ROMs", {"gap": .5}, "- it takes a few minutes", "- don't turn off the MiSTer"]
    if page(scr, "Undo last install?", rows, ["Undo", "Back"], sel=1, fresh=True) != 0: return None
    while True:
        c = json.loads(vm("cfgcheck")); sm = st["state"]["menus"]
        opts = ["--delete-cfg"] * bool(lost(c)) + (["--cfg-back"] if any(c[m]["back"] for m in sm if t["ticks"].get(m)) else [])
        was_on = A.running(); out = vm_live(scr, "Undoing", "apply", *opts, ticks=t); ok = _last_rc[0] == 0 and bool((result_of(out) or {}).get("ok"))
        version, report = marked(out, V.NEWDATA); report = marked(report, V.RESULT)[1]; recount(); forget_help()
        if ok:
            s = V.settings(); s.update(t); s["ticks"] = u["ticks"]
            for k in ("undo", "before_only", "tally_at_install"): s.pop(k, None)
            if "before_only" in u: s["before_only"] = u["before_only"]
            s["rot_at_install"] = s["menu_rot"]
            save_settings(scr, s); _cache.pop("at_install", None); load_state(st)
            if st["rot"] != s["menu_rot"]:
                st["rot"] = s["menu_rot"]
                if hasattr(scr, "turn"): scr.turn(st["rot"])
            checks.clear(); checks.update(init_checks(st)); on = bool(V.record("arcade").get("on")); done = [("\u221a Last install undone", S.OK), {"gap": .5}, {"h": "INSTALLED NOW"}, "- " + undo_name(u), *gone]
            if not on and not was_on: page(scr, "Undo finished", done, ["OK"])
            elif on and by_hand(): page(scr, "Undo finished", done + after_undo(True), ["OK"])
            elif page(scr, "Undo finished", done + after_undo(on, mode_of(checks) == "only"), ["Open now" if opens() else "Restart now", "Later"], back="later") == 0: finish(scr)
        again = not ok and install_failed(scr, report, ["Try again", "Back"]) == 0
        if version is not None: restart(scr)        # this menu still holds the old groups and fixes
        if ok: return True
        load_state(st)
        if not again: return None

def same_again(st, checks):
    """an Install that changes no choice: nothing in its question is new to somebody who has just picked Install now"""
    return not pending(st, checks) and not author_rows(checks)

def do_install(scr, checks, st, asked=False):
    """True once installed (False: nothing to do, cancelled or failed). asked: Install now was picked on the page after an update"""
    if asked and same_again(st, checks): counted_all(scr, st, checks)
    elif not ask_install(scr, st, checks): return False
    before = json.loads(st["saved"]) if any(m["installed"] for m in st["state"]["menus"].values()) else None
    while True:
        sm = st["state"]["menus"]
        t = ticks_of(checks)
        gone = [m for m in ("cw", "ccw") if sm[m]["installed"] and not checks[m]]; new = [m for m in ("cw", "ccw") if checks[m]]
        busy(scr, "Reading...")             # at once (reading the settings files takes a moment): a second press waits for the question
        opts = []; undo = undoable(); undo_new = before_install(st)
        for q, menus in ((ask_settings, gone), (ask_back, new)):
            o = q(scr, menus) if menus else []
            if o is None: return False
            opts += o
        keep_undo(scr, undo_new)
        def count(out):       # Install may have taken in new games update_all brought (learned.csv): counted again; not with newer game data, which this menu doesn't know
            if marked(out, V.NEWDATA)[0] is None: recount(); shown_games(checks)
        out = vm_live(scr, "Installing", "apply", *opts, ticks=t, after=count)      # the new ticks go in only once Install has run (a crash leaves them pending)
        ok = _last_rc[0] == 0 and bool((result_of(out) or {}).get("ok"))
        version, report = marked(out, V.NEWDATA); report = marked(report, V.RESULT)[1]
        now_on = bool(ok and V.record("arcade").get("on")); again_on = now_on or bool(ok and st["state"].get("arcade") and A.running())
        newdata = version is not None      # data_first: this menu still holds the old groups and fixes
        same = not ok and NOTHING in report
        if same: keep_undo(scr, undo)
        elif not ok or newdata: recount()
        if ok:
            s = V.settings(); s.update(ticks_of(checks)); s.pop("before_only", None); s["rot_at_install"] = st["rot"]
            if "before_only" in st: s["before_only"] = st["before_only"]
            if not newdata: s["tally_at_install"] = {"key": COUNT_VER + repr(shown_key(checks)), "at": V.record("installed_at"), **shown_games(checks)}
            else: s.pop("tally_at_install", None)
            if undo_new: s["undo"] = {k: v for k, v in undo_new.items() if k != "open"}
            save_settings(scr, s); _cache.pop("at_install", None)
            held = st["arcade_auto"] and not checks["arcade"] and not st["cant"]
            hand = now_on and by_hand(); arcade = arcade_rows(now_on, mode_of(checks) == "only") if again_on else None
            rows = install_rows(checks, report, kept_report("Install", report), held, arcade, settings_changed(before, checks) if before else ()); st["arcade_auto"] = False
            if hand or not again_on: install_page(scr, rows, ["OK"])
            elif install_page(scr, rows, ["Open now" if opens() else "Restart", "Later"], back="later") == 0: finish(scr)
        again = not ok and install_failed(scr, report, ["OK"] if newdata else ["Try again", "Back"]) == 0
        if newdata:     # counted again with the new game data, as after Check for updates
            if not ok: os.environ["VM_KEEP_CHECKS"] = json.dumps([checks, st.get("before_only")])      # a failed Install: the choices not installed yet stay
            restart(scr)
        if ok: return True
        if not same: forget_help()
        load_state(st)      # what it did get to shows; the ticks stay "not installed yet"
        if not again: return False

def other_tool_page(scr, o):
    """another TATE tool is on this MiSTer (vm.other_tool)"""
    n = len(o["games"]); listed = n and V.other_list(o)
    page(scr, "Warning", [("Another TATE tool was found", S.WARN), "(mister-tate-tools)", {"gap": .5}, {"h": "WHAT IT DOES"}, "- it flips the original games"] + [f"- {n} TATE game{'s' * (n > 1)} can show upside down"] * bool(n)
         + [{"gap": .5}, {"h": "WHAT TO DO"}, "- run its restore script"] + ["- names: Scripts/vertical_menus/ " + os.path.basename(V.OTHER_LIST)] * bool(listed), ["OK"])

def ask_only(scr, st, checks):
    """before the menu folders go: what goes, what stays, how to get them back"""
    sm = st["state"]["menus"]; keep = arcade_menu(st, checks)
    goes = [f"- the {m.upper()} folder in MiSTer" for m in ("cw", "ccw") if sm[m]["installed"]] + ["- the TATE games in SAM"] * bool(st["state"].get("sam"))
    stays = [f"- every {keep.upper()} game, in the list"] + ["- alternates: Games to show"] * (not checks["arcade_all"] and not checks["noalt"]) + ["- high scores and saves", "- changed settings", "- button maps"]
    return page(scr, "TATE Arcade only", [{"h": "GOES"}, *goes, {"gap": .5}, {"h": "STAYS"}, *stays, *author_rows(checks), {"gap": .5}, {"h": "TO GO BACK"}, "- pick another Mode", "- press Install"], ["Install", "Back"], sel=1, fresh=True) == 0

def save_settings(scr, s):
    """settings.json written; on full, read-only or failing storage a note instead of a crash. True once saved"""
    try: V.save_settings(s); return True
    except OSError as e:
        why, todo = storage_error(str(e)) or ([str(e.strerror or e)], ["- try again"])
        trouble(scr, "Settings", ["The settings could not be saved.", *why], ["- the change counts until Exit", "- the saved settings stay as they were"], todo)
        return False

def flush_keys():
    try:
        import fbmenu as F; F.flush_keys()
    except Exception: pass

def ask_settings(scr, menus):
    """our .CFG and .nvm files that changed since Install, when these menus go: always deleted too, with a backup the next Install
    can put back (the Done window says how many). The unchanged ones hold only our flip"""
    c = json.loads(vm("cfgcheck")); n = sum(c[m]["changed"] for m in menus)
    return ["--delete-cfg"] if n else []

def ask_back(scr, menus):
    """changed settings deleted by an earlier Remove: ["--cfg-back"] = put them back, [] = start fresh, None = back"""
    c = json.loads(vm("cfgcheck")); n = sum(c[m]["back"] for m in menus)
    if not n: return []
    flush_keys()        # a key pressed while it read never answers this unseen
    r = ask(scr, "Changed settings", f"An earlier Remove deleted {n} changed settings file{'s' if n > 1 else ''} (.CFG). The backup is still here."
            "\n\nFresh: start with the normal settings.\n\nPut back: use the changed settings again.", ["Fresh", "Put back"], sel=1)
    return None if r is None else ["--cfg-back"] if r == 1 else []

# Show status: one read-only page of versions and counts; A saves it, the settings and the Install log to a file
OKC, WARNC, BADC = "ok", "warn", "bad"      # green / yellow / red

def status_rows(st, checks):
    """[(label, value, colour)] with ("#", heading, None) rows: what is installed now"""
    s = st["state"]; sm = s["menus"]; v = V.versions(); m = V.load_manifest()     # what is installed (state)
    when = m.get("installed_at") or ""
    if not when:
        try: when = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(V.ULOG)))
        except OSError: when = ""
    inst = [x for x in ("cw", "ccw") if sm[x]["installed"]]
    rows = [("Script", v.get("script") or "?", None), ("Game data", v.get("data") or "?", None),
            ("Mode", {"only": "Arcade only", "plus": "Arcade + menus", "menus": "Menus only"}["only" if s.get("arcade_only") else "plus" if s.get("arcade") else "menus"] if inst else "-", None),
            ("Last Install", when[5:] or "never", None if when else WARNC)]      # MM-DD HH:MM: fits the 29-column line
    if inst:
        only = s.get("arcade_only"); rows.append(("#", "LIST" if only else "FOLDERS", None))
        for x in inst: rows += [(f"{x.upper()} games", str(sm[x]["games"]), None)] + [((f"{x.upper()} in Other" if len(inst) == 2 else "In Other"), str(sm[x]["other"] if "other" in sm[x] else tally(checks)[x]["other"]), None)] * (not only)
        if checks.get("newdir"):
            new = new_games(); rows.append(("New since last", " / ".join(f"{len(new.get(x, []))}" for x in inst), None))
    rows.append(("#", "MODIFIED CORES & FIXES", None))
    rows.append(("Modified cores", str(s.get("modcores_added", 0)), None))
    rows.append(("Game fixes", str(s.get("gamefixes_used", 0)) if inst else "-", None))
    sc = [sm[x]["scaler"] for x in inst]
    rows.append(("Scaler games", " / ".join(map(str, sc)) or "-", None))
    if any(sc): rows.append(("MiSTer.ini block", "OK" if ini_block_ok() else "check", OKC if ini_block_ok() else BADC))
    on = bool(s.get("arcade")); rows += [("#", "TATE ARCADE", None), ("Frontend", "on" if on else "off", OKC if on else None)]
    if on:
        new = A.newer_mister(); why = V.arcade_cant(); rows.append(("Screen type", screen_type(s.get("arcade_hdmi"), V.arcade_auto()), None))
        rows.append(("Main program", "older" if new else "OK", WARNC if new else OKC))
        if new: rows += [("- MiSTer is now", new[0], None), ("- TATE Arcade runs", new[1], None)]
        if why: rows.append(("- " + why, "", BADC))
        have, want = A.pictures_count() if V.arcade_pics_on() else (0, 0)
        rows.append(("Preview pictures", f"{have} of {want}" if want else "none", WARNC if have < want else OKC if want else None))
    rows.append(("#", "OTHER", None))
    if V.more_on(): rows.append(("More vertical games", "{} of {}".format(*V.more_count()), None))
    rows.append(("Screen", {"cw": "CW", "ccw": "CCW"}.get(st["rot"], "Normal"), None))
    sv = sam_ver()
    if not s.get("arcade_only") and (sv != "none" or checks["sam"]): rows.append(("Super Attract", "Missing" if sv == "none" else "Found", OKC if sv == "new" else WARNC if sv == "none" else BADC))
    if not s.get("arcade_only") and sv != "none": rows.append(("SAM build", sam_date() or "?", None))
    ms = scanned(checks)
    rows.append(("Missing ROMs", " / ".join(str(len(ms[x])) for x in inst or counted(checks)) if ms is not None else "not scanned",
                 (WARNC if any(ms[x] for x in inst or counted(checks)) else OKC) if ms is not None else WARNC))
    return rows

def ini_block_ok():
    """MiSTer.ini holds our block once, both markers"""
    try: text = open(V.INI, encoding="utf-8", errors="replace").read()
    except (OSError, AttributeError): return False
    return text.count(V.MARK_A) == 1 and text.count(V.MARK_B) == 1 and text.index(V.MARK_A) < text.index(V.MARK_B)

def status_text(rows, w):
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
    try: restarts = open(V.RESTARTS, encoding="utf-8", errors="replace").read()
    except OSError: restarts = "(none)\n"
    with open(p, "w", encoding="utf-8") as f:
        f.write(status_text(rows, 60) + "\n\nSETTINGS\n" + json.dumps(V.settings(), indent=1, sort_keys=True) + "\n\nPICTURE FAULTS AND RESTARTS\n" + restarts + "\n\nINSTALL LOG\n" + log)
    return p

def show_status(scr, st, checks):
    busy(scr, "Reading the status...")
    rows = status_rows(st, checks); col = {"ok": S.OK, "warn": S.WARN, "bad": S.BAD}; shown = []
    for k, v, c in rows: shown += ([{"gap": .5}, {"h": v}] if k == "#" else [{"k": k, "v": v, "c": col.get(c)}])
    while page(scr, "Status", shown, ["Back", "Save report"]) == 1:
        try:
            busy(scr, "Saving the report...")
            p = save_report(st, checks, rows)
            page(scr, "Report saved", [("\u221a Report saved", S.OK), {"gap": .5}, {"h": "FILE"}, "Scripts/vertical_menus/", os.path.basename(p), {"gap": .5}, {"h": "WHAT'S IN IT"},
                                       "- this page and the settings", "- the Install log", "- picture faults, restarts", {"gap": .5}, {"h": "REPORT A PROBLEM"}, ISSUES], ["OK"])
        except OSError as e:
            why, todo = storage_error(str(e)) or ([str(e)], ["- try again"])
            trouble(scr, "Report", ["The report could not be saved.", *why], ["- nothing"], todo)

def vline(v=None):
    v = v or V.versions()
    return f"Script {v.get('script') or '?'} / Games {v.get('data') or '?'} / Cores {v.get('cores') or 'none yet'}"

# ---------------------------------------------------------------- updates
PARTS = {"script": "Script", "data": "Game data", "cores": "Modified cores"}
_notes = [None]         # the published script's version and notes, from the last check
_arcade_new = [False]   # TATE Arcade is on and a newer one is out, from the last check: only Install gets it

def vm_start(*a): return subprocess.Popen(VM + list(a), cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
def vm_wait(tick, *a, p=None):
    """vm.py's answer (a dict, {} for none); tick(n) draws the waiting page meanwhile. p: vm_start's, already running"""
    p = p or vm_start(*a); n = 0
    while True:
        try: out = p.communicate(timeout=0.3)[0]; break
        except subprocess.TimeoutExpired: n += 1; tick(n)
    try: r = json.loads(out)
    except ValueError: return {}
    if r.get("ok") and "latest" in r: _notes[0] = r["latest"]["script"]; _arcade_new[0] = bool(r.get("arcade"))
    return r

def ver_rows(have, lt):
    """each part: what is installed and, when it is newer, the published version"""
    rows = []
    for k, name in PARTS.items():
        h, l = have.get(k) or "", (lt.get(k) or {}).get("version") or ""
        if h == l or k == "cores": rows += [{"k": name, "v": "none yet" if not h else "up to date" if h == l else "at Install", "c": None if not h else S.OK if h == l else S.WARN}, (f"  {h or 'Install gets them'}", S.SOFT)]
        else:
            rows += [{"k": name, "v": "new", "c": S.WARN}, f"  {h or 'none'} \u25ba {l}"]
            n = [f"{lt[k][x]} {w}" for x, w in (("new_games", "new"), ("changed_games", "changed"), ("removed_games", "gone")) if lt[k].get(x)]
            if n: rows.append(("  " + ", ".join(n), S.SOFT))
    return rows

def check_updates(scr):
    """Check for updates. The parts that were updated"""
    while True:
        have = V.versions(); inst = [{"k": n, "v": have.get(k) or "none yet"} for k, n in PARTS.items()]
        tick = lambda n: progress(scr, "Updates", [{"chk": "run", "t": "Asking GitHub"}, {"gap": .5}, {"h": "INSTALLED"}] + inst, n)
        if isinstance(scr, Plain): print("Checking for updates...", flush=True)
        tick(0); r = vm_wait(tick, "checkupdate"); flush_keys()
        if r.get("why") == "norelease":
            trouble(scr, "Updates", ["No update is published yet."], ["- nothing"], ["- try again later"]); return []
        if r.get("ok"): break
        if trouble(scr, "Updates", ["GitHub didn't answer.", "The MiSTer may be offline."], ["- nothing", "- installed games keep working"],
                   ["- check the network cable or Wi-Fi", "- then try again"], ["Try again", "Skip"]) != 0: return []
    have, lt = r["have"], r["latest"]; parts = [p for p in ("script", "data") if r[p]]; notes = lt["script"].get("notes") if r["script"] else ""
    wait = ([("- game data " + lt["data"]["version"] + " needs script " + str(lt["data"]["min_script"]), S.WARN)] if r.get("data_blocked") else []) \
        + (["- Install gets the newer cores when a game needs them"] if r.get("cores") and have.get("cores") else [])
    if not parts:
        page(scr, "Updates", [("\u221a Everything is up to date", S.OK), {"gap": .5}, {"h": "INSTALLED"}] + ver_rows(have, lt) + wait, ["OK"]); return []
    size = sum(lt[p].get("size") or 0 for p in parts); rows = [("An update is available", S.WARN), {"gap": .5}, {"h": "INSTALLED \u25ba LATEST"}] + ver_rows(have, lt) + wait
    if size: rows += [{"gap": .5}, f"- download {size / 1048576:.2f} MB"]
    buttons = ["Download"] + (["Notes"] if notes else []) + ["Later"]
    while True:
        b = page(scr, "Updates", rows, buttons, back="later")
        if b is None or buttons[b] == "Later": return []
        if buttons[b] == "Notes": page(scr, "What's new", [{"h": "SCRIPT " + lt["script"]["version"]}, notes], ["Back"]); continue
        return download_parts(scr, parts, lt)

def updating(scr, parts, lt, i):
    """the progress page while part i comes in, for vm_live: one page and one bar for all parts, each as long as its download"""
    names = [f"{PARTS[p]} {lt[p]['version']}" if p == "script" else PARTS[p] for p in parts]
    size = [lt[p].get("size") or 1 for p in parts]; whole, before = sum(size), sum(size[:i])
    def draw(st):
        if isinstance(scr, Plain): return plain_step(st)
        key = st["items"][st["cur"]][0] if st["items"] and 0 <= st["cur"] < len(st["items"]) else ""
        what = "done" if st["done"] else {"dl": "downloading", "sha": "checking", "unpack": "unpacking"}.get(key, "starting"); mb = re.search(r"([\d.]+) of [\d.]+ MB", st["step"] or "")
        S.draw(scr, "Updating", [{"chk": "done" if j < i or st["done"] and j == i else "run" if j == i else "todo", "t": n, "v": "done" if j < i else what if j == i else "waiting"} for j, n in enumerate(names)]
               + [{"gap": .5}, {"h": what.upper()}, {"bar": (before + size[i] * st["f"]) / whole}, f"{before / 1048576 + float(mb[1]):.2f} of {whole / 1048576:.2f} MB" if mb else {"gap": 1}, {"gap": .5}, ("Don't turn off the MiSTer", S.WARN)], spin=st["spin"])
    return draw

def note_update(u, was):
    """what this update brought, for the page the restarted menu shows (the script's own part: vm.py's rollback marker)"""
    try: rec = json.loads(os.environ.get("VM_UPDATED") or "{}")
    except ValueError: rec = {}
    if u["part"] == "data": rec.update(data=[was, u["version"]], pictures=u.get("pictures"), backup=u.get("backup"), counts=[u.get(k) or 0 for k in ("new_games", "changed_games", "removed_games")], official=u.get("to_official") or [])
    os.environ["VM_UPDATED"] = json.dumps(rec)

def updated_all():
    """everything the check found is in: the restarted menu takes its answer over and doesn't ask again"""
    rec = json.loads(os.environ["VM_UPDATED"]); rec["check"] = [_notes[0], _arcade_new[0]]; os.environ["VM_UPDATED"] = json.dumps(rec)

def checked_before():
    """the update before this start left nothing to check: its answer is taken over"""
    try: _notes[0], _arcade_new[0] = json.loads(os.environ["VM_UPDATED"])["check"]
    except (KeyError, ValueError, TypeError): return False
    return True

def pictures_only(done):
    """these updates brought new pictures and nothing else, and the list has them: this menu goes on as it is"""
    return done == ["data"] and json.loads(os.environ["VM_UPDATED"]).get("pictures") is not None

def download_parts(scr, parts, lt):
    """download and put in place these parts, the script first. A failed one can be tried again. The parts that are in"""
    done = []; had = V.versions()
    for i, part in enumerate(parts):
        while True:
            was = V.versions().get(part) or ""
            out = vm_live(scr, "Updating", "update", part, draw=updating(scr, parts, lt, i)); u = result_of(out) or {"error": out[-300:]}
            if u.get("ok"): note_update(u, was); done.append(part); break
            if update_failed(scr, part, str(u.get("error") or ""), done, lt) != 0: return done
    updated_all()
    if pictures_only(done): count_stays(had)
    return done

def update_failed(scr, part, err, done, lt):
    """why a download failed, which parts are in, what to do. 0 = try again"""
    import glob
    try: got = max(os.path.getsize(p) for p in glob.glob(glob.escape(os.path.join(HERE, f".{part}.zip")) + ".*.part"))
    except (ValueError, OSError): got = None
    full = storage_error(err)
    if full: why, todo = full[0] + [f"The {PARTS[part].lower()} update isn't in."], full[1] + ["- then try again"]
    elif "damaged" in err: why, todo = ["The download is damaged.", "Its checksum is wrong."], ["- try again: it starts over"]
    elif got is not None:
        size = lt[part].get("size") or 0; why = ["The download stopped."] + ([f"{got / 1048576:.2f} of {size / 1048576:.2f} MB came in."] if size else [])
        todo = ["- check the network", "- try again: it goes on from there"]
    elif re.match(r"https?:", err): why, todo = ["GitHub doesn't have the file."], ["- try again later"]
    else: why, todo = ["The download failed."] + ([err] if err else []), ["- check the network", "- then try again"]
    return trouble(scr, "Updates", why, [f"- {PARTS[p].lower()}: " + (f"now {lt[p]['version']}" if p in done else "not changed") for p in ("script", "data")], todo, ["Try again", "Skip"])

class Check:
    """the update check, in a thread: a second Python needs longer to start than the check takes"""
    def __init__(self):
        self.out = ""; self.thread = threading.Thread(target=self.run, daemon=True); self.thread.start()
    def run(self):
        try: self.out = json.dumps(V.autoupdate(only_check=True))
        except Exception: pass      # no answer: as offline
    def communicate(self, timeout):
        self.thread.join(timeout)
        if self.thread.is_alive(): raise subprocess.TimeoutExpired("update check", timeout)
        return self.out, None

def start_check():
    """the update check of the start, beside what else it does"""
    return Check() if V.settings().get("auto_update", True) and not checked_before() else None

def auto_update(scr, tick, p):
    """at start: a short check (a few seconds at most); what it finds is downloaded on one progress page (a time limit at start:
    Check for updates has none), then the menu starts again once, so every count uses it; new pictures alone need no new start.
    The word for the start page, and its colour"""
    if checked_before(): return "updated", None
    if not p: return "off", None
    r = vm_wait(tick, p=p)
    if not r.get("ok"): return ("none published", None) if r.get("why") == "norelease" else ("offline", S.WARN)
    parts = [x for x in ("script", "data") if r.get(x)]; lt = r["latest"]; done = []; had = V.versions()
    if not parts: return "up to date", None
    here = ["script"] if "script" not in parts and os.path.exists(MARK) else []      # the script came just before this start: still on the page, as done
    for i, part in enumerate(parts, len(here)):
        was = V.versions().get(part) or ""; u = result_of(vm_live(scr, "Updating", "update", part, "--start", draw=updating(scr, here + parts, lt, i))) or {}
        if not u.get("ok"): break
        note_update(u, was); done.append(part)
    working(False)      # nothing is asked when the download fails: a second copy must not be told that an Install runs
    if not done: return "failed", S.WARN          # offline or too slow: starts as before (Check for updates tries again)
    if done == parts: updated_all()
    if pictures_only(done): count_stays(had); return "updated", None
    restart(scr, lt["script"]["version"] if "script" in done else None)

# games.csv columns that decide how a game is turned: a game is "changed" when one of them is (as the release notes count)
FIXCOLS = ("kind", "cw", "fix", "osd_bits", "cfg_suffix", "dip_default", "scaler_bits", "ccw", "modcore", "rbf", "fallback")
def changed_games(was, backup):
    """the new, changed and removed games of a game data update, by name: the game list against the one it replaced. The backup
    holds only files the update changed: without a game list in it, the list stayed as it was. None: nothing to compare with.
    More vertical games are left out while they are off. A game whose MRA got another place is a changed one"""
    import csv; more = V.more_on()
    def read(d):
        with open(os.path.join(d, "games.csv"), encoding="utf-8", newline="") as f: return {r["mra"]: r for r in csv.DictReader(f) if r.get("mra") and (more or not V.is_more(r["mra"]) or r["mra"] in V.more_everyone()) and r.get("fix") != "parked"}
    if not was or not backup: return None
    before = os.path.join(backup, "vertical_menus")
    if not os.path.exists(os.path.join(before, "games.csv")): return [], [], []
    try: old, now = read(before), read(HERE)
    except (OSError, KeyError, UnicodeDecodeError, csv.Error): return None
    names = lambda ms: sorted(os.path.basename(m)[:-4] for m in ms)
    game = lambda r: (r.get("name"), r.get("setname")); before, after = {game(r) for r in old.values()}, {game(r) for r in now.values()}
    return (names(m for m in now if m not in old and game(now[m]) not in before),
            names(m for m in now if (game(now[m]) in before if m not in old else any(now[m].get(c) != old[m].get(c) for c in FIXCOLS))),
            names(m for m in old if m not in now and game(old[m]) not in after))

def update_record():
    """what the update before this start brought: {} after an ordinary start"""
    try: rec = json.loads(os.environ.pop("VM_UPDATED", None) or "{}")
    except ValueError: rec = {}
    try:
        with open(V.UPDATED) as f: u = json.load(f)
        rec["script"] = [u.get("from") or "?", u.get("to") or "?"]
    except (OSError, ValueError): pass
    return rec

def updated_page(scr, rec, st):
    """after an update: the versions, the games it added, changed and removed, the notes. True = Install now, which is only
    there when Install has something to do: new game data, a newer TATE Arcade, or menus written by a script whose entries differ.
    Before the first Install the Setup page comes first: its choices aren't made yet"""
    v = V.versions(); lists = changed_games(rec["data"][0], rec.get("backup")) if rec.get("data") else None
    counts = [len(x) for x in lists] if lists else rec.get("counts") or [0, 0, 0]; news = _notes[0] or {}; notes = []
    if rec.get("script") and news.get("version") == v.get("script") and news.get("notes"): notes += [{"h": "SCRIPT " + v["script"]}, news["notes"], {"gap": .5}]
    for name, x in zip(("NEW", "CHANGED", "REMOVED"), lists or ()):
        if x: notes += [{"h": f"{name} GAMES ({len(x)})"}] + ["- " + n for n in x] + [{"gap": .5}]
    rows = [("\u221a Update finished", S.OK), {"gap": .5}] + [{"k": PARTS[p], "v": v.get(p) or "?", "c": S.OK if rec.get(p) else None} for p in ("script", "data")]
    if rec.get("pictures") is not None:
        rows += [{"gap": .5}, {"h": "GAME PICTURES"}, {"k": "New", "v": f"+{rec['pictures']}", "c": S.OK}, "- downloading in background"] if rec["pictures"] else [{"gap": .5}, {"h": "GAME PICTURES"}, "- new ones, for games not in this list"]
    elif rec.get("data"):
        rows += [{"gap": .5}, {"h": "GAMES IN THE LIST"}, {"k": "New", "v": f"+{counts[0]}", "c": S.OK}, {"k": "Changed", "v": counts[1]}, {"k": "Removed", "v": f"-{counts[2]}" if counts[2] else "0", "c": S.BAD if counts[2] else None}]
        moved = rec.get("official") or []
        if moved: rows += [{"gap": .5}, {"h": "NOW ON THE AUTHOR'S CORE"}] + [f"- {t}" + f", {n} versions" * (n > 1) for t, n in moved[:4]] + [f"- and {len(moved) - 4} more"] * (len(moved) > 4)
    inst = any(m["installed"] for m in st["state"]["menus"].values()); menus = bool(rec.get("data")) and rec.get("pictures") is None or st["state"]["old_data"] or st["state"]["old_menus"]; install = inst and (menus or bool(rec.get("arcade")) or _arcade_new[0]); close = "Later" if install else "OK"
    rows += [{"gap": .5}, "- the Setup page comes next" if not inst else f"- Install builds the {'list' if st['state'].get('arcade_only') else 'folders'} again" + " with the new game data" * bool(rec.get("data") or st["state"]["old_data"]) if menus else "- Install gets the new TATE Arcade" if install else "- it works at once: no Install needed"]
    rows += ["- it takes a few minutes", "- don't turn off the MiSTer"] * install
    buttons = ["Install now"] * install + ["Notes"] * bool(notes) + [close]
    while True:
        b = page(scr, "Updated", rows, buttons, back="later" if install else "back")
        if b is None or buttons[b] == close: return False
        if buttons[b] == "Install now": return True
        page(scr, "What's new", notes, ["Back"])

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
            try: c = json.loads(vm("check", behind=True))
            except ValueError: return
            if st.get("state") is s:
                s["changes"] = c
                try:
                    import fbmenu as F; F.wake()       # the main page shows "update_all changed ..." now, not at the next key
                except Exception: pass
        threading.Thread(target=run, daemon=True).start()

def installed_now(st, checks):
    """after an Install: the ticks are what is installed"""
    forget_help(); keep_count(checks)      # the next start shows it at once
    load_state(st); st["saved"] = json.dumps(ticks_of(checks), sort_keys=True); st["base"] = {k: checks[k] for k in COUNTED}

# ---------------------------------------------------------------- list screens (framebuffer)
def list_screen(scr, st, checks, cnt, items, buttons, title, act, xl=None, xd=None, warn=None, win=None, focus0=0, jump=False):
    """a list like the main menu; act(item, button) returns None to stay, anything else to leave with it.
    win: show that many lines, the list scrolls (^ / v on the first / last line when there is more above / below)
    jump: Left / Right go a screenful up / down (a long list)"""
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
        raw = next_key(scr, wake=True)      # keys already waiting are handled first, the picture follows once none is (no lag behind the keys)
        if raw == F.WAKE: continue          # a count came in: drawn again
        if raw in F.KEY_UP: focus = (focus - 1) % (n + 1); DESC["pg"] = 0; continue
        if raw in F.KEY_DOWN + (b"\t",): focus = (focus + 1) % (n + 1); DESC["pg"] = 0; continue
        if jump and focus < n and raw in F.KEY_LEFT + F.KEY_PGUP: focus = max(0, focus - win); continue
        if jump and focus < n and raw in F.KEY_RIGHT + F.KEY_PGDN: focus = min(n - 1, focus + win); continue
        if raw in F.KEY_LEFT and focus == n: btn = (btn - 1) % len(buttons); continue
        if raw in F.KEY_RIGHT and focus == n: btn = (btn + 1) % len(buttons); continue
        if raw in F.KEY_BACK: return None
        if focus < n and raw in F.KEY_LEFT and DESC["n"] == 1: return None      # Left goes back where it has no help page to turn
        if focus < n and raw in F.KEY_RIGHT and items[focus] in OPENS: raw = b"\r"  # Right opens, like A
        if page_key(raw, focus < n): continue
        if raw not in F.KEY_OK: continue
        r = act(items[focus] if focus < n else None, None if focus < n else buttons[btn])
        if r is not None: return r

def options_screen(scr, st, checks, cnt):
    """Options: the groups, and the lines that need none"""
    list_screen(scr, st, checks, cnt, option_items(checks), ["Back"], "Options", lambda it, b: True if b else options_act(scr, st, checks, cnt, it), group_text(checks))

def options_act(scr, st, checks, cnt, it):
    if it in GROUPS: (plain_group if isinstance(scr, Plain) else group_screen)(scr, st, checks, cnt, it)
    elif it == "both": set_both(scr, st, checks)
    elif it == "undo": return undo_install(scr, st, checks)
    else: group_act(scr, st, checks, cnt, it)

PICK_HELP = {      # each layout, theme and stick repeat: its short line, then the help below it
    "list": ("The picture and the names", "- the default\n- a tab for each category"),
    "showcase": ("The picture in the middle", "- full names\n- one game at a time"),
    "letters": ("All letters on top", "- left, right: the letter\n- up, down: the game"),
    "numbers": ("A numbered list", "- like an x-in-1 board\n- longer names, no pictures"),
    "marquee": ("One name on a lit sign", "- no pictures\n- slow in a long list"),
    "closeup": ("The picture fills the screen", "- full names below\n- pictures at twice the size"),
    "normal": ("9 games a second", "- the default\n- starts after half a second"), "slow": ("5 games a second", "- for a sensitive stick"),
    "fast": ("16 games a second", "- easy to overshoot"), "off": ("One step for each push", "- holding the stick does\n  nothing more"),
    "neon": ("Violet, cyan and pink", "- the default"), "sunset": ("Purple sky, striped sun", ""), "playtime": ("Bright, for children", "- sky, a cloud and hills"),
    "seventies": ("Brown with three stripes", ""), "cellophane": ("White, red and green", "- like early space shooters"), "maze": ("Black with blue walls", "")}
NEED_PICTURES = ("showcase", "closeup")

def pick_screen(scr, st, checks, cnt, key):
    """TATE Arcade's layout, theme or stick repeat"""
    names = A.PICKS[key]
    xl = {k: (lambda k=k: ("(*) " if checks[key] == k else "( ) ") + names[k]) for k in names}
    xl.update(_back="Back to TATE Arcade", _stat=lambda: f"Now: {names[checks[key]]}")
    xd = {k: PICK_HELP[k][1] + ("\n\x02Needs Preview pictures" if k in NEED_PICTURES and not checks["arcade_pics"] else "") for k in names}
    def act(it, b):
        if not b: checks[key] = it
        return True
    XS.update({k: PICK_HELP[k][0] for k in names})
    try: list_screen(scr, st, checks, cnt, list(names), ["Back"], NAMES[key], act, xl, xd, focus0=list(names).index(checks[key]))
    finally:
        for k in names: XS.pop(k, None)

def group_text(checks):
    """the group lines that say more than their name"""
    return {"name_cw": lambda: f"CW: {checks['names']['cw']}", "name_ccw": lambda: f"CCW: {checks['names']['ccw']}",
            "both": lambda: ("[X] " if checks["cw"] and checks["ccw"] else "[ ] ") + NAMES["both"],
            "noorg": lambda: ("[ ] " if checks["organize"] else "[X] ") + NAMES["noorg"],
            "autoupd": lambda: ("[X] " if V.settings().get("auto_update", True) else "[ ] ") + NAMES["autoupd"]}

def group_note(group, st, checks):
    """what Install still has to do for this group"""
    s = st["state"]
    if not any(m["installed"] for m in s["menus"].values()): return ""      # nothing to compare with
    if group == "o_games":
        return ("Install applies Hide adult" if checks["noadult"] != s.get("noadult", False) else "Install applies Hide 50 Hz" if checks["no50"] != s.get("no50", True)
                else "Install applies alternates" if checks["noalt"] != s.get("noalt", False) else "")
    if group in ("o_arcade", "o_attract"): return "Install applies TATE Arcade" if arcade_pending(st, checks) else ""
    return ("" if group != "o_folders" else "Run Install to rename folders" if rename_pending(st, checks) else "Install applies organized" if bool(checks["organize"]) != bool(s.get("organize"))
            else "Install applies New folder" if checks["newdir"] != s.get("newdir", True) else "")

def group_act(scr, st, checks, cnt, it):
    """A on a line of a group"""
    if it == "romscan": scan_roms(scr, checks, fresh=True); scan_done(scr, checks)
    elif it == "romlist": missing_screen(scr, st, checks, cnt)
    elif it in ("name_cw", "name_ccw"): name_screen(scr, st, checks, cnt, it[5:])
    elif it == "names_reset": checks["names"] = dict(V.DIRS)
    elif it == "noorg": checks["organize"] = not checks["organize"]
    elif it == "autoupd": s = V.settings(); s["auto_update"] = not s.get("auto_update", True); save_settings(scr, s)      # saved at once, not at Install
    elif it == "authors":
        if not V.authors(): page(scr, "Extra core authors", [("! The list isn't here", S.WARN), {"gap": .5}, {"h": "WHAT TO DO"}, "- Check for updates gets it"], ["OK"])
        elif isinstance(scr, Plain): plain_authors(checks)
        else: authors_screen(scr, st, checks, cnt)
    elif it == "checkupd":
        done = check_updates(scr)
        if done and not pictures_only(done): restart(scr, V.versions().get("script"))
        if done and updated_page(scr, update_record(), st) and do_install(scr, checks, st, asked=True): installed_now(st, checks)
    elif it == "status": show_status(scr, st, checks)
    elif it == "rescan": rescan(scr, checks)
    elif it in A.PICKS: pick_screen(scr, st, checks, cnt, it)
    elif it in GROUPS: options_act(scr, st, checks, cnt, it)
    elif it in TIMERS: values = A.ATTRACT[it][1]; checks[it] = values[(values.index(checks[it]) + 1) % len(values)]
    elif not greyed(it, "", st, checks):
        if it == "arcade_hdmi": next_type(checks)
        else: checks[it] = not checks[it]
        if it == "scaler" and not checks["hand_type"] and not st["state"].get("arcade"): checks["arcade_hdmi"] = auto_hdmi(checks)
        if it in ("arcade_hdmi", "scaler"):
            screen_facts(st, checks)
            if st["arcade_auto"]: default_mode(checks, arcade_default(st))
        if it == "romcheck" and checks[it] and scanned(checks) is None: scan_roms(scr, checks)

def group_screen(scr, st, checks, cnt, group):
    xl = dict(group_text(checks), _back="Back to TATE Arcade" if group == "o_attract" else "Back to Options")
    xd = {"name_cw": lambda: name_help(st, "cw"), "name_ccw": lambda: name_help(st, "ccw"),
          "names_reset": f"- CW {V.DIRS['cw']}\n- CCW {V.DIRS['ccw']}",
          "autoupd": lambda: "- on: a newer version goes in\n  when the script starts\n- off: only Check for updates\n- saved at once\f" + vline().replace(" / ", "\n"),
          "noadult": lambda: (f"- {number(checks, {m: n['adult'] for m, n in tally(dict(checks, noadult=False)).items()})}\n"
                              "- from catver.ini, the MRAs\n- and Arcade Organizer data"),
          "no50": lambda: hz50_help(checks),
          "noalt": lambda: noalt_help(checks),
          "noorg": lambda: noorg_help(checks),
          "newdir": lambda: newdir_help(checks, new_games())}
    if group == "o_updates": xd["Back"] = lambda: ""      # nothing there waits for Install
    if group == "o_arcade": xl["_stat"] = lambda: "Frontend: " + ("on" if st["state"].get("arcade") else "on after Install")
    if group == "o_attract": xl["_stat"] = lambda: f"Starts after {minutes(checks['arcade_attract_start'])}" if checks["arcade_attract"] else f"Starts after {minutes(checks['arcade_attract_start'])} once on"
    list_screen(scr, st, checks, cnt, GROUPS[group], ["Back"], NAMES[group], lambda it, b: True if b else group_act(scr, st, checks, cnt, it), xl, xd,
                lambda: group_note(group, st, checks))

def name_help(st, menu):
    inst = st["state"]["menus"][menu]["installed"]
    return (f"- default {V.DIRS[menu]}"
            + (f"\n- installed as {st['state']['names'][menu]}" if inst else ""))

def set_name(scr, checks, menu, raw):
    n = raw.strip().rstrip(". ")
    if not n.startswith("_"): n = "_" + n
    other = checks["names"]["ccw" if menu == "cw" else "cw"]
    bad = "Type a name first." if len(n) < 2 else V.name_problem(menu, n, other)
    ours = {x.lower() for x in (V.DIRS[menu], checks["names"][menu], V.record("dirs").get(menu)) if x}
    if not bad and os.path.isdir(os.path.join(V.ROOT, n)) and n.lower() not in ours:     # the card ignores capitals: "_[ Tate CW ]" is this menu's own folder
        bad = f"{n} is already a folder on this MiSTer. Pick another name."
    if bad: trouble(scr, "Folder name", [bad], ["- nothing", "- the old name stays"], ["- pick another name"]); return False
    checks["names"][menu] = n; return True

NEW_DIR = "_New since last Install"     # inside each TATE menu folder
def new_games():
    """{menu: [game names]} an Install now would add to the menus since the last Install's list (vm keeps it in the manifest), {} if none"""
    return V.new_since_install()

def newdir_help(checks, new):
    """New games folder: what it is, how many are in it now, then their names"""
    out = f"- {NEW_DIR[:4]} in each TATE folder\n- {number(checks, {m: len(new.get(m, [])) for m in ('cw', 'ccw')}, 'new games')} now\n- refilled at each Install"
    for menu in counted(checks):
        if new.get(menu): out += f"\f{heads(checks)[menu]}new games:\n" + "\n".join(n[:28] for n in new[menu])
    return out

def noorg_help(checks):
    """Hide organized folders: unselected builds each menu's _Organized folder"""
    pages = organize_help(checks).split("\f")
    out = "- no _Organized folder\n- by year, maker, system...\n- no games are removed\n- Other: at the top level"
    return out + "".join("\f" + p for p in pages[1:])

def noalt_help(checks):
    """Hide alternate versions: where they are then. A warning when it does nothing: with folders, the organized ones are the one place left for them"""
    only = mode_of(checks) == "only"
    out = "- off: Games to show can add\n  them to the list\n- on: never in the list\n- original games stay" if only else "- hide _Alternatives\n- no games are removed\n- find them in _Organized"
    if not only and not checks["organize"]: out += "\n\x02Needs _Organized shown"
    return out

def hz50_help(checks):
    """Hide 50 Hz games: the counts, then the games by name from page 2 (the help box pages them)"""
    c = tally(dict(checks, no50=False)); out = f"- {number(checks, {m: c[m]['hz50'] for m in c})}\n- for 60 Hz-only TVs\n- off: they're listed too"
    for menu in counted(checks):
        ns = sorted(set(c[menu]["hz50names"]))
        if ns: out += f"\f{heads(checks)[menu]}50 Hz games:\n" + "\n".join(n[:28] for n in ns)
    return out

def authors_pending(checks): return sorted(checks["authors"]) != sorted(k for k, v in V.authors_state().items() if v == "ours")

def authors_note(checks):
    """what Install still has to do for the Extra core authors screen"""
    if checks["more"] != bool(V.settings()["ticks"].get("more")): return "Install applies More games"
    return "Install applies the authors" if authors_pending(checks) else ""

def more_help(checks):
    """More vertical games: what the tick brings, and how many of its games have their files here"""
    have, all_ = V.more_count(checks)
    ncores = len({g["core"] for g in V.more_games(checks)})
    return (f"- {all_} games, {ncores} cores\n- not in update_all\n- Install downloads them\n- you add their ROMs" + "\n- off: Install takes them out" * bool(have)
            + (f"\n\x01{have} of {all_} are here" if checks["more"] and have else "")
            + "\fInstall gets each file from its author's page and checks it. One that doesn't come is tried again at the next Install.")

def authors_screen(scr, st, checks, cnt):
    """More vertical games, and the Extra core authors: a downloader .ini per selected author, written at Install (selections wait for it, like every line).
    Authors already set up in another downloader .ini show as (*) and are left alone"""
    A = V.authors(); where = V.authors_where(); yours = set(where)
    every = main_authors(); free = [a for a in every if a[0] not in yours]; on = set(checks["authors"]) - yours
    items = ["more"] * bool(V.more_games(checks)) + ["auth_all"] + [f"auth{i}" for i in range(len(A))]
    def line(nm, n): return f"{nm} {'.' * max(1, 20 - len(nm) - len(n))} {n}"
    def adds(who): return number(checks, {"cw": sum(a[3] for a in who), "ccw": sum(a[4] for a in who)})
    ms = counted(checks)
    def file(a): return os.path.basename(V.auth_file(a))
    xl = {"_stat": lambda: "Added: " + adds([a for a in A if a[0] in on]),
          "_back": "Back to Options", "auth_all": lambda: ("[#] " if not free else "[X] " if all(a[0] in on for a in free) else "[-] " if any(a[0] in on for a in free) else "[ ] ") + "All authors"}
    xd = {"more": lambda: more_help(checks), "auth_all": (f"- {len(every)} authors\n- {adds(every)}\n- adds an .ini per author\n- in /media/fat/downloader\n- update_all gets the cores\f"
                       "Install writes one .ini\nfile per selected author\ninto the downloader folder\n(made if it isn't there).\nThen run update_all, and\nInstall again.\f"
                       "Authors already set up\n(in downloader.ini or any\nother downloader .ini) are\nleft as they are.")}
    for i, a in enumerate(A):
        xl[f"auth{i}"] = lambda a=a: ("[#] " if a[0] in yours else "[X] " if a[0] in on else "[ ] ") + line(a[1], "/".join(str(a[3 + (m == "ccw")]) for m in ms))
        xd[f"auth{i}"] = (("\x01Detected as installed\n" if a[0] in yours else "")
                          + f"- {adds([a])}\n- {a[5]} core{'s' * (a[5] != 1)} by {a[2]}\n"
                          + ("- known faults: no sound,\n  or unfinished games\f- taken off: Install removes\n  these games again\n" if a[0] == V.ISSUES else "")
                          + (f"- db {a[0]}" if a[0] in yours else f"- adds downloader/\n  {file(a)}\f- db {a[0]}"))
        XS[f"auth{i}"] = "Already installed" if a[0] in yours else (f"{a[1]} by " + a[2].split(" (")[0])[:26]
    XS["auth_all"] = "Already installed" if not free else ""
    if not free: xd["auth_all"] = "\x01All detected as installed\f" + xd["auth_all"].split("\f", 1)[1]
    def act(it, b):
        if b == "Back": return True
        if it == "more": checks["more"] = not checks["more"]; return None
        if it == "auth_all" and not free:      # every author is in the user's own downloader .inis: say so, not a box that doesn't tick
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
    warn = lambda: authors_note(checks)
    try: list_screen(scr, st, checks, cnt, items, ["Back"], "Extra core authors", act, xl, xd, warn, win=7)
    finally:
        for k in items: XS.pop(k, None)

def name_screen(scr, st, checks, cnt, menu):
    ps = PRESETS[menu]; items = [f"p{i}" for i in range(len(ps))] + ["custom"]
    xl = {"_back": "Keep the current name", "custom": lambda: "( ) Custom" if checks["names"][menu] in ps else f"(*) {checks['names'][menu]}"}
    xd = {"custom": f"- _ first, {V.NAME_MAX} chars at most", "Back": lambda: ""}
    for i, p in enumerate(ps):
        xl[f"p{i}"] = (lambda p=p: ("(*) " if checks["names"][menu] == p else "( ) ") + p)
        xd[f"p{i}"] = "- the default" if not i else (lambda: "")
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

# Remove: a list of parts with ON / OFF buttons, "Everything" on top, in red. The menus take their scaler lines,
# modified cores and SAM list with them (a menu without them would show games that don't start); changed settings and
# saves go only with the menus (they are the menus' copies); the script itself goes last and takes everything with it.
def in_red(scr, fn):
    """fn() with the pages in Remove's red"""
    if isinstance(scr, Plain): return fn()
    import fbmenu as F
    style = F.STYLE; F.use_style(S.red(style))
    try: return fn()
    finally: F.use_style(style)

def remove_screen(scr, st, checks):
    """"gone" once the script itself was removed, "done" after a Remove, None when cancelled"""
    return in_red(scr, lambda: remove_parts(scr, st, checks))

def remove_parts(scr, st, checks):
    while True:
        s = st["state"]; sm = s["menus"]; inst = [m for m in ("cw", "ccw") if sm[m]["installed"]]
        busy(scr, "Reading...")             # at once: keys pressed while it reads are dropped, not taken by the window below
        only = bool(s.get("arcade_only"))       # TATE Arcade's list is the menu: one part
        c = json.loads(vm("cfgcheck")); ncfg = sum(c[m]["changed"] for m in c)      # also those an earlier Remove kept: removable later
        flush_keys()
        nauth = sum(1 for v in V.authors_state().values() if v == "ours")
        arc = s.get("arcade") or os.path.isdir(A.DIR); paused = A.PAUSED in (V.startup_read() or "")
        parts = [k for k, on in (("rm_arcade", arc), ("rm_menus", inst and not only), ("rm_cfg", ncfg), ("rm_auth", nauth), ("rm_script", True)) if on]
        sel = {"rm_arcade": bool(arc), "rm_menus": bool(inst) and not arc and not only, "rm_cfg": False, "rm_auth": False, "rm_script": False}
        names = {"rm_all": "Everything", "rm_arcade": "TATE Arcade", "rm_menus": "TATE folders (" + " + ".join(m.upper() for m in inst) + ")", "rm_cfg": "Settings and saves",
                 "rm_auth": f"Core author files ({nauth})", "rm_script": "The script"}
        def flip(k):
            if k == "rm_all":
                full = all(sel[p] for p in parts)
                for p in parts: sel[p] = not full
                return
            sel[k] = not sel[k]
            if k == "rm_script" and sel[k]:
                for p in parts: sel[p] = True        # no script left to remove the rest later
            if k == "rm_cfg" and sel[k]: sel["rm_menus"] = bool(inst) and not only; sel["rm_arcade"] = sel["rm_arcade"] or only       # the saves are the menus' own copies
            if k == "rm_menus" and not sel[k] or k == "rm_arcade" and not sel[k]: sel["rm_cfg"] = sel["rm_menus"] = False
            if sel["rm_menus"]: sel["rm_arcade"] = bool(arc)        # its list is the menus' games
            if not sel[k]: sel["rm_script"] = False
        mods = [f"{s['modcores_added']} modified core{'s' * (s['modcores_added'] > 1)}"] if s.get("modcores_added") else []
        mods += [f"{s['more']} More vertical games file{'s' * (s['more'] > 1)}"] if s.get("more") else []
        def goes():
            return (["TATE Arcade, its pictures"] + [f"its {m.upper()} list, {sm[m]['games']} games" for m in inst if only] + mods * only if sel["rm_arcade"] else []) + ([f"{m.upper()} folder, {sm[m]['games']} games" for m in inst] + mods
                    + (["the SAM game list"] if s.get("sam") else []) if sel["rm_menus"] else []) + ([f"{ncfg} changed settings, saves"] if sel["rm_cfg"] else []) \
                + ([f"{nauth} core author file{'s' * (nauth > 1)}"] if sel["rm_auth"] else []) + (["the script itself"] if sel["rm_script"] else [])
        def stays():
            return (["MiSTer's menu, back on"] + ["SAM, on again as before"] * paused if sel["rm_arcade"] else []) \
                + ["original games and ROMs"] + ([] if sel["rm_arcade"] and not sel["rm_menus"] and not only else ["official cores"]) + (["TATE Arcade"] if arc and not sel["rm_arcade"] else []) + (["the TATE folders"] if inst and not only and not sel["rm_menus"] else []) \
                + ([("a backup of the settings" if sel["rm_cfg"] else f"{ncfg} changed settings, saves")] if ncfg else []) \
                + (["core author files"] if nauth and not sel["rm_auth"] else []) + ([] if sel["rm_script"] else ["the script"])
        if not (remove_plain if isinstance(scr, Plain) else remove_pick)(scr, parts, names, sel, flip, goes, stays, only): return None
        g, k = goes(), stays()
        args = (["arcade"] if sel["rm_arcade"] else []) + (["menus"] if sel["rm_menus"] or sel["rm_cfg"] else []) + (["--delete-cfg"] if sel["rm_cfg"] else []) + (["authors"] if sel["rm_auth"] else []) + (["script"] if sel["rm_script"] else [])
        out = vm_live(scr, "Removing", "uninstall", *args); there = os.path.isfile(os.path.join(HERE, "vm.py"))
        if there: keep_undo(scr, None); load_state(st); checks.clear(); checks.update(init_checks(st)); forget_help()
        lines = [l.strip() for l in out.splitlines() if l.strip()]
        if _last_rc[0]:
            why, todo = storage_error(out) or (report_errors(lines) or lines[-3:] or [f"Exit code {_last_rc[0]}"], [])
            again = trouble(scr, "Remove", why + ["Remove stopped partway."], ["- some of what Install added may be gone", "- original games are untouched"],
                            todo + (["- then Remove again"] if there else []) + (kept_report("Remove", out) if there else []) + ([] if todo else ["- report it at " + ISSUES]),
                            ["Try again", "Back"] if there else ["OK"])
            if there and again == 0: continue
            return "done" if there else "gone"
        rows = removed_rows(lines, g, k, sel["rm_cfg"], sel["rm_script"], sel["rm_menus"])
        if sel["rm_arcade"] and A.running():
            if page(scr, "Removed", rows[:1] + [{"gap": .5}, {"h": "NEXT"}, "- " + menu_back(), "- restart to finish"] + later_rows() + rows[1:], ["Restart now", "Later"], back="later") == 0: reboot(scr)
        else: page(scr, "Removed", rows, ["OK"])
        return "done" if there else "gone"

ROUTINE = re.compile(r"(_.+: removed \d+ files$|\d+ settings and save files changed|Remove took |downloader: removed|Scripts: removed|Save backups kept|_Arcade/cores: removed"
                     r"|MiSTer SAM: |TATE Arcade: |MiSTer\.ini: this script's|linux/user-startup\.sh)")
def removed_rows(lines, gone, kept, cfg, script, menus):
    """Remove finished: what went, what stayed, where the backup is; what vm.py said beyond that comes first"""
    more = [l for l in lines if not ROUTINE.match(l)]
    return ([("! Removed, see NOTES", S.WARN) if more else ("\u221a Removed, no errors", S.OK)] + ([{"k": "Time", "v": took(lines)}] if took(lines) else [])
            + ([{"gap": .5}, {"h": "NOTES"}] + [("- " + l, S.WARN) for l in more] if more else [])
            + [{"gap": .5}, {"h": "REMOVED"}] + ["- " + l for l in gone] + [{"gap": .5}, {"h": "KEPT"}] + [("+ " + l, S.OK) for l in kept]
            + ([{"gap": .5}, {"h": "BACKUP"}, "- config/vertical_menus-backups" if script else "- Scripts/vertical_menus/backups", "- the next Install can put it back"] if cfg else [])
            + ([{"gap": .5}, {"h": "TO GET IT BACK"}, "- github.com/rtype-cpu/MiSTer-TATE"] if script else []))

def remove_ask(scr, gone, script, menus, only=False):
    """the last question, starting on No"""
    return page(scr, "Remove everything?" if script else "Remove?", [("This removes:", S.WARN)] + [("- " + l, S.BAD) for l in gone]
                + [{"gap": .5}, "The script closes after this." if script else "Install makes the list again." if only else "Install makes the folders again." if menus else "The TATE folders stay."], ["Yes, remove", "No"], sel=1, back="no") == 0

def remove_plain(scr, parts, names, sel, flip, goes, stays, only=False):
    print("\n== Remove ==\n" + "\n".join(f" {i + 1}  {names[p]}" for i, p in enumerate(parts)) + "\n a  Everything")
    k = input("Remove which (numbers, a = all, Enter = cancel): ").strip().lower()
    if not k: return False
    for p in parts: sel[p] = False
    for p in (parts if k == "a" else [parts[int(x) - 1] for x in k.replace(",", " ").split() if x.isdecimal() and 0 < int(x) <= len(parts)]):
        if not sel[p]: flip(p)
    return bool(goes()) and remove_ask(scr, goes(), sel["rm_script"], sel["rm_menus"], only)

def remove_pick(scr, parts, names, sel, flip, goes, stays, only=False):
    """the parts with ON / OFF buttons; under them what goes and what stays, live. True = Remove them"""
    import fbmenu as F
    items = ["rm_all"] + parts; n = len(items); focus, btn = 1, 0      # on the first part, not on Everything
    W, R = scr.cols, scr.rows; tall = R > 20; by = R - 2.25 if tall else R - 2
    def line(i):
        k = items[i]; y = (1.5 if tall else 1.25) + i; on = i == focus; face = F.STYLE["face"]
        some = k == "rm_all" and any(sel[p] for p in parts); full = all(sel[p] for p in parts) if k == "rm_all" else sel[k]
        word, colour = ("ON", face["on"]) if full else ("SOME", 0xA86400) if some else ("OFF", face["off"])
        if on: scr.box(0, y, W, y + 1, F.shaded(F.SEL, PULSE[_pulse["n"] % len(PULSE)]) if _pulse["on"] else F.SEL)
        scr.text(2, y, names[k], F.SELFG if on else F.FG); F.face(scr, W - 1, y, f" {word} ", face["lit"] if on else colour, 0x000000 if on else 0xFFFFFF)
    def split(ls, mark): return [("  " if j else mark) + part for l in ls for j, part in enumerate(F.wrap(l, W - 4))]
    def listed(y, both):
        """what goes and what stays: a line for each thing, or running text where they don't all fit"""
        each = tall and y + sum(1.4 + len(split(ls, mark)) for _, ls, mark, _ in both) - .3 <= by
        for head, ls, mark, c in both:
            if each: F.head(scr, y, head); y += 1.1
            for l in split(ls, mark) if each else F.wrap(head + ": " + "; ".join(ls), W - 2): scr.text(1, y, l, c); y += 1
            y += .3
    while True:
        if not F.pending():
            F.panel(scr, "Remove", "Select what goes", F.WHITE)
            for i in range(n): line(i)
            g = goes(); listed((1.9 if tall else 1.65) + n, [("GOES", g or ["nothing selected"], "- ", S.BAD if g else S.SOFT), ("STAYS", stays(), "+ ", S.OK)])
            F.draw_buttons(scr, by, ["Remove", "Cancel"], btn, active=focus == n)
            F.hint_bar(scr, [("A", "on/off" if focus < n else "press"), ("B", "cancel")] + ([("<>", "choose")] if focus == n else [])); scr.flush()
            _pulse["draw"] = (lambda: line(focus)) if focus < n else lambda: None
        raw = next_key(scr)
        if raw in F.KEY_UP: focus = (focus - 1) % (n + 1)
        elif raw in F.KEY_DOWN + (b"\t",): focus = (focus + 1) % (n + 1)
        elif raw in F.KEY_LEFT + F.KEY_RIGHT and focus == n: btn = 1 - btn
        elif raw in F.KEY_BACK: return False
        elif raw not in F.KEY_OK: continue
        elif focus < n: flip(items[focus])
        elif btn: return False
        elif not goes(): page(scr, "Remove", [("Nothing is selected.", S.WARN), {"gap": .5}, "- turn on what should go"], ["OK"])
        elif remove_ask(scr, goes(), sel["rm_script"], sel["rm_menus"], only): return True

def reboot(scr):
    """the MiSTer starts again. Its page stays while the storage is written, a second at least. The system then ends every program:
    this one goes without a word, its screen is put back already"""
    busy(scr, "Restarting the MiSTer"); t = time.monotonic(); os.system("sync"); time.sleep(max(0, 1 - (time.monotonic() - t))); scr.close()
    for sg in (signal.SIGTERM, signal.SIGHUP): signal.signal(sg, lambda *_: os._exit(0))
    safe_restart.hold(); os.system("reboot"); time.sleep(60); sys.exit(0)

def restart(scr, version=None):
    if version: busy(scr, f"Restarting with {version}")
    stop_helper(); scr.close(); os.execv(sys.executable, [sys.executable, os.path.join(HERE, "ui.py")] + sys.argv[1:])

# ---------------------------------------------------------------- plain text (no framebuffer)
def plain_list(title, items, checks, st, extra):
    xl = group_text(checks); print(f"\n== {title} ==")
    for i, it in enumerate(items): print(f" {i}  {xl[it]() if it in xl else label(it, checks, st)}" + (f": {line_value(it, st, checks, None)}" if it in ("o_attract", "arcade_all", *TIMERS, *A.PICKS) else ""))
    print(extra)
    return input("Choice: ").strip().lower()

def plain_options(scr, st, checks, cnt):
    while True:
        items = option_items(checks)
        k = plain_list("Options", items, checks, st, " (Install applies the changes)\n b  Back")
        if k in ("b", "x", ""): return
        if k.isdecimal() and int(k) < len(items): plain_act(scr, st, checks, cnt, items[int(k)])

def plain_act(scr, st, checks, cnt, it):
    """a line picked in the text menu; one that can't be changed says why, as on the screen"""
    if greyed(it, "", st, checks): print(why_not(it, st, checks))
    else: options_act(scr, st, checks, cnt, it)

def plain_group(scr, st, checks, cnt, group):
    items = GROUPS[group]
    while True:
        if group == "o_games": print("\n" + scan_line(checks))
        if group_note(group, st, checks): print("\n" + group_note(group, st, checks))
        k = plain_list(NAMES[group], items, checks, st, " (Install applies the changes)\n b  Back")
        if k in ("b", "x", ""): return
        if not k.isdecimal() or int(k) >= len(items): continue
        it = items[int(k)]
        if it in ("name_cw", "name_ccw"): set_name(scr, checks, it[5:], input(f"New {it[5:].upper()} folder name ({NAME_RULES}): "))
        elif it in A.PICKS: plain_pick(checks, it)
        else: plain_act(scr, st, checks, cnt, it)

def plain_pick(checks, key):
    """TATE Arcade's layout or theme in the text menu, by number"""
    names = A.PICKS[key]; print(f"\n== {NAMES[key]} ==")
    for i, k in enumerate(names): print(f" {i + 1}  {'(*)' if checks[key] == k else '( )'} {names[k]}: {PICK_HELP[k][0]}")
    n = input("Choice: ").strip()
    if n.isdecimal() and 0 < int(n) <= len(names): checks[key] = list(names)[int(n) - 1]

def plain_mode(scr, st, checks, cnt):
    """Install mode in the text menu, by number"""
    print(f"\n== {NAMES['mode']} ==")
    for i, k in enumerate(MODES):
        help_ = "\n      ".join(l.lstrip("\x02") for l in help_lines(mode_help(k, st, checks), 99))
        print(f" {i + 1}  {'(*)' if k == mode_of(checks) else '( )'} {MODES[k]}: {st['cant'] if greyed(k, '', st, checks) else MODE_SHORT[k]}\n      {help_}")
    n = input("Choice: ").strip()
    if n.isdecimal() and 0 < int(n) <= len(MODES) and not greyed(list(MODES)[int(n) - 1], "", st, checks): set_mode(st, checks, list(MODES)[int(n) - 1])

def plain_authors(checks):
    """Extra core authors in the text menu: as authors_screen, by number"""
    A = V.authors(); yours = set(V.authors_where())
    while True:
        on = set(checks["authors"]) - yours
        print("\n== Extra core authors ==")
        if V.more_games(checks): print(f"  m  {'[X]' if checks['more'] else '[ ]'} More vertical games: {len(V.more_games(checks))}, their cores aren't in update_all")
        for i, a in enumerate(A):
            print(f" {i + 1:2}  {'[#]' if a[0] in yours else '[X]' if a[0] in on else '[ ]'} {a[1]} by {a[2]}: {number(checks, {'cw': a[3], 'ccw': a[4]})}")
        print(" [#] already installed\n (Install applies the authors)\n b  Back")
        k = input("Choice: ").strip().lower()
        if k.isdecimal() and 0 < int(k) <= len(A):
            a = A[int(k) - 1]
            if a[0] in yours: print(f"{a[1]} was detected as already installed."); continue
            (on.discard if a[0] in on else on.add)(a[0]); checks["authors"] = sorted(on)
        elif k == "m" and V.more_games(checks): checks["more"] = not checks["more"]
        elif k in ("b", "x", ""): return

# ---------------------------------------------------------------- main
_WORK = [None]
def working(on):
    """held from the start of an Install, Remove or update until the next question, so its results (the ticks) are saved
    before a second copy may end this one"""
    try:
        import fcntl
        if on and not _WORK[0]:
            f = open(os.path.join(HERE, ".ui.busy"), "a"); fcntl.flock(f, fcntl.LOCK_EX); _WORK[0] = f
        elif not on and _WORK[0]: _WORK[0].close(); _WORK[0] = None
    except (ImportError, OSError): pass

def pick_style(last):
    """this run's art style, at random but not the last run's; kept through a restart"""
    import fbart
    name = os.environ.get("VM_STYLE")
    if name not in fbart.STYLES: name = os.environ["VM_STYLE"] = random.choice([k for k in fbart.STYLES if k != last])
    return name

def one_copy():
    """an older copy of this menu still running (a core was loaded while it was open, then the Scripts menu started it again):
    it is ended, so two copies never share the keys and the screen. While it installs, removes or updates, this copy
    leaves at once instead: ending it then would lose what it saves at its end"""
    try: pid, last = (open(PIDF).read().split() + ["", ""])[:2]; pid = int(pid)
    except (OSError, ValueError): pid, last = 0, ""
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
        mark_aside()      # here too: the other copy may not have its handler yet
        for sg, wait in ((signal.SIGTERM, 50), (signal.SIGKILL, 20)):
            try: os.kill(pid, sg)
            except OSError: break
            for _ in range(wait):
                if not alive(pid): break
                time.sleep(0.1)
            if not alive(pid): break
    try: V.put_atomic(PIDF, f"{os.getpid()} {pick_style(last)}")
    except OSError: pass

def loading(scr, found, names, n):
    """the start page: the logo, what has been read so far (each line is work the start does anyway) and the versions"""
    k = len(found)
    if isinstance(scr, Plain):
        if not n and k < len(names): print(f"  [{25 * k:>3}%] {names[k]}", flush=True)
        return
    v = V.versions()
    S.draw(scr, "Starting", [{"chk": "skip" if c else "done", "t": t, "v": w, "c": c} for t, w, c in found] + [{"chk": "run" if i == k else "todo", "t": t} for i, t in enumerate(names) if i >= k]
           + [{"gap": .5}, {"h": "VERSIONS"}] + [{"k": t, "v": v.get(p) or "none yet"} for p, t in PARTS.items()], logo=True, spin=n)

def main():
    one_copy()
    stopped = []
    def stop(sig, frame): stopped.append(sig); mark_aside(); raise SystemExit(128 + sig)     # ended from outside: the screen and console are put back
    for sg in (signal.SIGTERM, signal.SIGHUP): signal.signal(sg, stop)
    s = V.settings(); scr = open_screen(s["menu_rot"]); dropped = False
    V.look_once(not isinstance(scr, Plain) and not os.environ.get("VM_NOWARM"))      # the helper asks for what this takes for granted
    try:
        found = [("Settings", ROT_NAME.get(s["menu_rot"], "CW"), None)]
        steps = "Settings", "Installed", "Update check", "Game count"      # an update comes before the games are counted: once, with what it brought
        tick = lambda n=0: loading(scr, found, steps, n)
        try: os.replace(MARK + ".stopped", MARK)
        except OSError: pass
        tick(); check = start_check()
        st = {"rot": s["menu_rot"]}; load_state(st, start=True)
        checks = init_checks(st); st["checks"] = checks
        if checks["romcheck"] and not os.path.exists(V.ROMCACHE): scan_roms(scr, checks)      # the first look takes a while: with its bar
        if st["arcade_auto"]: default_mode(checks, arcade_default(st))
        kept = os.environ.get("VM_KEEP_CHECKS")      # restarted after a failed Install that updated the game data
        if kept:
            try:
                kept, old = json.loads(kept); checks.update({k: v for k, v in kept.items() if k in checks}); screen_facts(st, checks)
                if old: st["before_only"] = old
            except ValueError: pass
        found.append(("Installed", " + ".join(m.upper() for m in ("cw", "ccw") if st["state"]["menus"][m]["installed"]) or "none yet", None)); tick()
        found.append(("Update check", *auto_update(scr, tick, check))); tick()      # restarts the menu when it updated more than pictures
        last = not isinstance(scr, Plain) and last_count(checks); _ahead.update(on=not isinstance(scr, Plain) and not os.environ.get("VM_NOWARM"), last=last)
        if _ahead["on"]: help_ahead(checks, last)      # no last count: the menu comes up, its numbers follow
        else: tally(checks)
        found.append(("Game count", "done", None)); tick()
        os.environ.pop("VM_KEEP_CHECKS", None); rec = update_record()
        cnt = lambda: tally(checks)
        at, btn = "rotate", 0     # the line with the cursor, None on the buttons. The Screen line starts highlighted
        V.started()       # the menu came up: a script update needs no rollback
        warm = [not isinstance(scr, Plain)]
        if not warm[0]: check_later(st)
        flush_keys()
        if rec and updated_page(scr, rec, st) and do_install(scr, checks, st, asked=True): installed_now(st, checks)
        o = st["state"].get("other_tool")
        if o:      # another TATE tool flips the original games: say so once at the start (Install's list repeats it)
            other_tool_page(scr, o)
        turned = False
        while True:
            items = main_items(st, checks); n = len(items); focus = items.index(at) if at in items else n
            if isinstance(scr, Plain):
                print("\n" + status_line(st, checks))
                if waiting(st, checks): print(waiting(st, checks))
                print("Installed" if any(st["state"]["menus"][m]["installed"] for m in ("cw", "ccw")) else "Not installed")
                k = plain_list("Setup", items, checks, st, " i  Install   r  Remove   x  Exit")
                if k.isdecimal() and int(k) < n: at = items[int(k)]
                elif k in ("i", "r", "x"): at, btn = None, "irx".index(k)
                else: continue
            else:
                import fbmenu as F
                if turned or not F.pending(): draw_main(scr, st, checks, focus, btn, cnt)
                if turned: turned = False; flush_keys()       # pressed before the turned page was there: not meant for it
                if warm[0]: warm[0] = False; check_later(st)
                raw = next_key(scr, wake=True)
                if raw == F.WAKE: continue          # update_all's changes came in: drawn again
                if raw in F.KEY_RIGHT and at in OPENS: raw = b"\r"     # Right opens a screen, like A
                elif page_key(raw, focus < n): continue
                if raw in F.KEY_UP + F.KEY_DOWN + (b"\t",): at = (items + [None])[(focus + (-1 if raw in F.KEY_UP else 1)) % (n + 1)]; DESC["pg"] = 0; continue
                if raw in F.KEY_LEFT and focus == n: btn = (btn - 1) % len(BUTTONS); continue
                if raw in F.KEY_RIGHT and focus == n: btn = (btn + 1) % len(BUTTONS); continue
                if raw in (b"r", b"R"): at = "rotate"; raw = b"\r"
                if raw in F.KEY_BACK: dropped = pending(st, checks); break      # leaves at once, never installs: ticks not installed are dropped
                if raw not in F.KEY_OK: continue
            if at == "rotate":
                s = V.settings(); s["menu_rot"] = st["rot"] = ROT_NEXT.get(st["rot"], "cw"); save_settings(scr, s)
                if not st["hand_menus"]: checks.update(follow(st["rot"]))      # the menu for this turn, not the other (Both CW and CCW: they stay)
                if st["arcade_auto"]: default_mode(checks, arcade_default(st))
                turned = True
                if hasattr(scr, "turn"): scr.turn(st["rot"])       # the same screen turned (HDMI: the page size stays as it is)
                else: scr.close(); scr = open_screen(st["rot"])
            elif at == "arcade_hdmi": (plain_act if isinstance(scr, Plain) else options_act)(scr, st, checks, cnt, at)
            elif at == "mode": (plain_mode if isinstance(scr, Plain) else mode_screen)(scr, st, checks, cnt)
            elif at == "options": (plain_options if isinstance(scr, Plain) else options_screen)(scr, st, checks, cnt)
            elif BUTTONS[btn] == "Exit": dropped = pending(st, checks); break
            elif BUTTONS[btn] == "Install":
                if do_install(scr, checks, st):
                    installed_now(st, checks)
            elif BUTTONS[btn] == "Remove":
                if remove_screen(scr, st, checks) == "gone": break      # the script removed itself: nothing left to run
    except (KeyboardInterrupt, EOFError): pass       # text menu: Ctrl-C or the end of the input
    finally:
        stop_helper(); w = None if isinstance(scr, Plain) or stopped else launcher()
        if w: goodbye(scr, dropped)
        scr.close(keep=bool(w))
        A.list_renew()
        if w: back_to_menu(w)

if __name__ == "__main__":
    main()
