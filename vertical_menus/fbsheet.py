"""One page layout for every message, result, question and progress screen, in the running art style. A page is a list of rows:
  "text" or ("text", colour)        wrapped; a line starting with "- " keeps its indent
  {"h": "HEAD"}                     a section heading
  {"k": name, "v": value, "c": colour}                    name ..... value
  {"chk": "done|run|todo|fail|skip", "t": text, "v": value, "c": colour}      a checklist line
  {"bar": 0..1}                     a progress bar with its percentage
  {"gap": rows}                     empty space
Longer than the screen: Up/Down read on."""
import math
import fbmenu as F
from fbart import ramp

OK, WARN, BAD, SOFT = 0x55FF55, 0xFFFF55, 0xFF6060, 0x909090
MARKS = {"done": ("\u221a", OK), "todo": (".", SOFT), "fail": ("x", BAD), "skip": ("-", WARN)}      # "run" turns
RED_EDGE = ((0xFF6040, 0xA01010, 0x400000), (0xC02020, 0x700000, 0x300000))

def band(cols):
    """a heading on a strip that fades out to the right"""
    def draw(scr, y, W, text):
        for k in range(W - 2): scr.box(1 + k, y + .08, 2 + k, y + .92, ramp(cols, k / (W - 2)))
        scr.text(2, y, text, 0xFFFFFF)
    return draw
RED_HEAD, GREEN_HEAD = band((0xB01818, 0x901010, 0x700808, 0x500000, 0x300000)), band((0x186018, 0x104810, 0x083008, 0x042004))

def red(style):
    """an art style in the colours of Remove"""
    head = lambda scr, y, W, text: (GREEN_HEAD if text in ("KEPT", "STAYS") else RED_HEAD)(scr, y, W, text)
    return dict(style, strip=(0x280000, 0x480000, 0x680000, 0x880808, 0xA81010, 0xC01818, 0xD82020, 0xC01818), rim=0xFF6040, edge=RED_EDGE, head=head,
                face=dict(style["face"], on=0xB01818, off=0x505050, lit=0xFFD040), red=True,
                colours=dict(SEL=0xFF5038, HEAD=0xFF8060, SUM=0xFF8060, RULE=0x803020, KEYS=0xFF8060, HELP=0xE0D0D0, HINT=0xE0D0D0, DOTS=0x704038))

def lines_of(rows, W):
    """the rows as lines of the screen: text wrapped, each with its height n"""
    out = []
    for r in rows:
        if isinstance(r, dict): out.append(dict(r, n=r.get("gap", 1))); continue
        t, c = (r, None) if isinstance(r, str) else r
        out += [{"x": l, "c": c, "n": 1} for l in F.wrap(t, W - 2)]
    return out

def draw(scr, title, rows, buttons=(), sel=0, top=0, right="", rcol=None, logo=False, spin=0, back="back", lines=None):
    """one page. top: the first line shown; lines: the rows as lines_of gives them, when that is known. Returns (first line, line after the last one, number of lines)"""
    W, R = scr.cols, scr.rows; tall = R > 20; y = 1.5 if tall else 1.25
    if logo:
        F.page(scr, 5.25 if tall else 1); F.logo(scr, 0); y = 5.4 if tall else 4.4
        if tall: scr.text(1, 4.1, title, F.HEAD); scr.text(W - 1 - len(right), 4.1, right, F.WHITE if rcol is None else rcol)
    else: F.panel(scr, title, right, F.WHITE if rcol is None else rcol)
    by = R - 2.25 if tall else R - 2; bot = by - .25 if buttons else R - 1.1
    lines = lines or lines_of(rows, W); n = len(lines); more = sum(l["n"] for l in lines) > bot - y + .01; end = bot - 1 if more else bot
    def fits(a):
        h = 0
        while a < n and h + lines[a]["n"] <= end - y + .01: h += lines[a]["n"]; a += 1
        return a
    top = min(top, max(0, n - 1))
    while top and fits(top - 1) >= n: top -= 1       # the last page is full
    last = fits(top)
    for l in lines[top:last]:
        if "h" in l: F.head(scr, y, l["h"])
        elif "k" in l:
            v = str(l["v"]); scr.text(1, y, l["k"], F.FG); c = len(l["k"]) + 2; scr.text(c, y, "." * (W - 2 - len(v) - c), F.DOTS)
            scr.text(W - 1 - len(v), y, v, l.get("c") or F.HEAD)
        elif "chk" in l:
            todo = l["chk"] == "todo"; m, mc = MARKS.get(l["chk"]) or ("|/-\\"[spin % 4], F.HEAD); v = l.get("v") or ""
            scr.text(1, y, m, mc); scr.text(3, y, l["t"], SOFT if todo else F.FG); scr.text(W - 1 - len(v), y, v, l.get("c") or (SOFT if todo else F.HEAD))
        elif "bar" in l:
            f = max(0.0, min(1.0, l["bar"])); scr.box(1, y + .1, W - 6, y + .9, 0x303030)
            if f: scr.box(1, y + .1, 1 + (W - 7) * f, y + .9, 0x00A800 if f >= 1 else F.METER)
            scr.text(W - 5, y, f"{math.floor(100 * f + 1e-6):>3}%", F.FG)
        elif l.get("x"): scr.text(1, y, l["x"], l["c"] or F.HELP)
        y += l["n"]
    if more: t = "more v" if last < n else "^ top"; scr.text(W - 1 - len(t), bot - 1, t, F.YEL)
    elif bot - y >= 3.9 and (tall or not logo) and not F.STYLE.get("red"): F.foot(scr, bot - 3.6)
    if buttons:
        F.draw_buttons(scr, by, buttons, sel)
        F.hint_bar(scr, [("A", "press"), ("B", back)] + ([("<>", "choose")] if len(buttons) > 1 else []) + ([("^v", "read")] if more else []))
    scr.flush()
    return top, last, n

def ask(scr, title, rows, buttons, sel=0, fresh=False, **o):
    """the page with its buttons: the number of the one pressed, or None for B. fresh: what was pressed before the page was there doesn't count"""
    top = 0; r = None; lines = lines_of(rows, scr.cols)      # once: a long list stays quick to scroll
    while True:
        if r is None or not F.pending(): r = draw(scr, title, rows, buttons, sel, top, lines=lines, **o); top = r[0]
        if fresh: fresh = False; F.flush_keys()
        k = F.read_key(); first, last, n = r
        if k in F.KEY_DOWN + F.KEY_PGDN: top = max(top + 1, last - 1) if last < n else top; r = None
        elif k in F.KEY_UP + F.KEY_PGUP: top = max(0, top - max(1, last - first - 1)); r = None
        elif k in F.KEY_LEFT: sel = (sel - 1) % len(buttons)
        elif k in F.KEY_RIGHT + (b"\t",): sel = (sel + 1) % len(buttons)
        elif k in F.KEY_OK: return sel
        elif k in F.KEY_BACK: return None

def as_text(rows, W=60):
    """the page for the text menu"""
    out = []
    for r in rows:
        if isinstance(r, str): out.append(r)
        elif isinstance(r, tuple): out.append(r[0])
        elif "h" in r: out.append("\n" + r["h"])
        elif "k" in r: v = str(r["v"]); out.append(r["k"] + " " + "." * max(1, W - 2 - len(r["k"]) - len(v)) + " " + v)
        elif "chk" in r: out.append(r["t"] + (": " + r["v"] if r.get("v") else ""))
    return "\n".join(out)
