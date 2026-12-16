"""Draw the menu straight onto the MiSTer framebuffer, rotated for a sideways CRT.

The Linux console on MiSTer can't rotate (the kernel has no FRAMEBUFFER_CONSOLE_ROTATION),
so this draws its own text with a small bitmap font: a black page with a title bar, a cyan
cursor bar, drawn tick boxes, a button row and a line of key hints:
  rot "cw"  for a monitor turned clockwise (checked with the webcam on a CW cabinet)
  rot "ccw" for a monitor turned anticlockwise
  rot "0"   normal, unrotated
The page is drawn upright into a buffer in character cells, then turned in one go.
Keys: Up/Down/Left/Right (the joystick sends arrow keys), Enter/A, Esc/Backspace.
"""
import os, sys, select, time
from array import array
try: import termios, tty
except ImportError: termios = tty = None   # not on Windows (offline tests only)
from fbfont import W as GW, H as GH, GLYPHS

FB = "/dev/fb0"
SYS = "/sys/class/graphics/fb0"
FBMODE, CMD = "/sys/module/MiSTer_fb/parameters/mode", "/dev/MiSTer_cmd"
SMALL = (320, 240)      # the page on a big (HDMI) framebuffer: the MiSTer scales it up, like the 15 kHz screen

def fb_small():
    """On HDMI the framebuffer is the TV's size (1920x1080 = 8 MB a page: ~0.2-0.5 s a key press in Python). Ask the MiSTer for a
    320x240 page it scales up: the same layout as the 15 kHz CRT, a quarter of its pixels. Returns the command that puts it back"""
    try:
        f = open(FBMODE).read().split()
        fmt, rb, w, h = f[0], f[1], int(f[2]), int(f[3])
        if w <= 640 and h <= 480: return None              # a 15 kHz or small mode: leave it
        open(CMD, "w").write(f"fb_cmd1 {fmt} {rb} {SMALL[0]} {SMALL[1]}\n")
        import time
        for _ in range(40):         # the MiSTer applies it in its main loop
            time.sleep(0.05)
            if open(SYS + "/virtual_size").read().strip() == f"{SMALL[0]},{SMALL[1]}": return f"fb_cmd1 {fmt} {rb} {w} {h}\n"
        open(CMD, "w").write(f"fb_cmd1 {fmt} {rb} {w} {h}\n")      # not taken: back as it was
    except (OSError, ValueError, IndexError): pass
    return None

# the "Night" colours (tried out in script/prototype): black page, cyan cursor bar and headings
BG, FG, WHITE, YEL = 0x000000, 0xFFFFFF, 0xFFFFFF, 0xFFFF55
BAR, SEL, SELFG = 0x0000A8, 0x55FFFF, 0x000000             # title bar; the line the cursor is on
HEAD, RULE, HELP, DIM, DOTS, GREYED = 0x55FFFF, 0x0090A8, 0xC8C8C8, 0xA8A8A8, 0x606060, 0x808080
TICK, PART = 0x00A800, 0xC87800                            # tick boxes: on, only some on

class FBScreen:
    def __init__(self, rot="cw", scale=None, fbpath=FB, size=None):
        self.rot = rot; self.scale = scale
        self.restore = None
        if size: self.w, self.h, self.bpp = size[0], size[1], 4; self.stride = self.w * 4
        else:
            self.restore = fb_small()
            self.w, self.h = map(int, open(SYS + "/virtual_size").read().split(","))
            self.bpp = int(open(SYS + "/bits_per_pixel").read()) // 8
            self.stride = int(open(SYS + "/stride").read())
        self.fd = os.open(fbpath, os.O_RDWR | (os.O_CREAT if size else 0))
        if not size: sys.stdout.write("\033[?25l\033[2J"); sys.stdout.flush(); raw_on()   # hide the console cursor; keys unbuffered, no echo
        self.turn(rot)

    def turn(self, rot):
        """lay the page out for this rotation. Rotate this menu turns the same screen: closing and opening it again also switched an
        HDMI page back to full size and down again, and a page drawn before the MiSTer had applied that came out garbled"""
        self.rot = rot
        self.lw, self.lh = (self.h, self.w) if rot in ("cw", "ccw") else (self.w, self.h)
        # the tube is 4:3 whatever the mode (640x240 at 15 kHz has pixels twice as wide as tall),
        # so scale x and y apart to keep the letters square as seen on the screen
        vw, vh = (3, 4) if rot in ("cw", "ccw") else (4, 3)
        r = (vw / self.lw) / (vh / self.lh)          # width/height of one pixel as seen
        if self.scale: self.sx = self.sy = self.scale
        elif r >= 1.5: self.sx, self.sy = 1, 2
        elif r <= 0.75: self.sx, self.sy = 2, 1
        else: self.sx = self.sy = 2 if self.lw >= 400 else 1
        # CRTs hide the edges (overscan): keep everything inside a safe area
        self.mx, self.my = self.lw * 4 // 100, self.lh * 3 // 100
        self.cw, self.ch = (GW + 1) * self.sx, (GH + 1) * self.sy
        self.cols = (self.lw - 2 * self.mx) // self.cw; self.rows = (self.lh - 2 * self.my) // self.ch
        # centre the character grid in the safe area
        self.ox = (self.lw - self.cols * self.cw) // 2; self.oy = (self.lh - self.rows * self.ch) // 2
        # a turned tube hides more at the bottom as seen (checked on the cabinet CRT 2026-12-15: the button row sat on the
        # edge and the key hints under it were cut off): leave the last 2 rows empty
        if rot in ("cw", "ccw"): self.rows -= 2
        self.clear(BG)

    def close(self, goodbye=None):
        """goodbye: a last message left on the screen. The MiSTer then prints its own "Press any key to continue" on the
        Linux console, which can't turn: the cursor goes to the console's last line but one, so that line stays small
        at the edge (on the last line its newline would scroll the whole screen up)"""
        try:
            self.clear(BG)
            if goodbye:
                lines = wrap(goodbye, self.cols - 4); r0 = (self.rows - len(lines)) // 2
                for i, l in enumerate(lines): self.text(max(1, (self.cols - len(l)) // 2), r0 + i, l, FG)
            self.flush()
        finally:
            os.close(self.fd); raw_off()
            if self.restore:      # back to the full-size page, and wait until the MiSTer has applied it
                try:
                    open(CMD, "w").write(self.restore)
                    import time
                    want = ",".join(self.restore.split()[3:5])
                    for _ in range(40):
                        if open(SYS + "/virtual_size").read().strip() == want: break
                        time.sleep(0.05)
                except OSError: pass
            sys.stdout.write("\033[?25h" + ("\033[999;1H\033[A" if goodbye else "\033[2J\033[H")); sys.stdout.flush()

    # ---- drawing in logical (upright) pixels ----
    def clear(self, colour):
        self.px = array("I", [colour]) * (self.lw * self.lh)

    def fill(self, x0, y0, x1, y1, colour):
        x0, x1 = max(0, x0), min(self.lw, x1)
        if x1 <= x0: return
        row = array("I", [colour]) * (x1 - x0)
        for y in range(max(0, y0), min(self.lh, y1)):
            o = y * self.lw; self.px[o + x0:o + x1] = row

    # ---- drawing in character cells ----
    def cell(self, c, r):
        """top left pixel of a cell; r may be a fraction of a row (rounded to a whole font pixel)"""
        return self.ox + c * self.cw, self.oy + int(r * self.ch / self.sy + 0.5) * self.sy

    def box(self, c0, r0, c1, r1, colour):
        """fill cells c0..c1-1, r0..r1-1"""
        x0, y0 = self.cell(c0, r0); x1, y1 = self.cell(c1, r1); self.fill(x0, y0, x1, y1, colour)

    def text(self, c, r, s, fg, bg=None):
        """draw s from cell (c, r). Each glyph is a list of runs of lit pixels (made once), written as array slices: drawing pixel by
        pixel took ~0.2 s a screen on the MiSTer's ARM, so key presses queued up behind the redraws (cabinet CRT 2026-12-15)"""
        s = s[:max(0, self.cols - c)]
        if not s: return
        px = self.px; lk = (c, r, s, fg, bg, self.lw, self.cw, self.ch, self.ox, self.oy)
        hit = _LINE.get(lk)
        if hit is not None:       # the same text at the same place as a screen ago (most of a redraw): its pixel slices, made once
            for off, seg in hit: px[off:off + len(seg)] = seg
            return
        mark = []; self._rec = mark; self._text(c, r, s, fg, bg); self._rec = None
        if len(_LINE) > 4000: _LINE.clear()
        _LINE[lk] = mark

    def _text(self, c, r, s, fg, bg):
        sx, sy, lw, px = self.sx, self.sy, self.lw, self.px; top = sy if self.ch >= (GH + 2) * sy else 0; rec = self._rec
        for i, chx in enumerate(s):
            if c + i >= self.cols: break
            x0, y0 = self.cell(c + i, r)
            if bg is not None:
                self.fill(x0, y0, x0 + self.cw, y0 + self.ch, bg)
                row = array("I", [bg]) * self.cw
                for y in range(max(0, y0), min(self.lh, y0 + self.ch)): rec.append((y * lw + x0, row))
            o = ord(chx); k = (o, fg, sx, sy, top, lw)
            g = _GLYPH.get(k)
            if g is None:        # (offset from the cell's top left pixel, run of fg pixels) for each lit run on each pixel row
                g = _GLYPH[k] = [((gy * sy + top + dy) * lw + sx + gx * sx, _seg(fg, n * sx))
                                 for gy, gx, n in _runs(o - 32 if 32 <= o < 127 else 0) for dy in range(sy)]
            base = y0 * lw + x0
            for off, seg in g: px[base + off:base + off + len(seg)] = seg; rec.append((base + off, seg))

    # ---- turn the page and write it to the framebuffer ----
    def flush(self):
        """write the whole page: one write() is faster than many small ones (tried changed-rows-only: slower in Python)"""
        lw, px = self.lw, self.px
        if self.rot == "cw":      # monitor turned clockwise: its left edge is the top as seen
            rows = [px[(lw - 1 - fy)::lw] for fy in range(self.h)]       # fb row fy = logical column lw-1-fy
        elif self.rot == "ccw":   # monitor turned anticlockwise
            rows = []
            for fy in range(self.h):
                col = px[fy::lw]; col.reverse(); rows.append(col)
        else:
            rows = [px[y * lw:(y + 1) * lw] for y in range(self.h)]
        pad = bytes(self.stride - self.w * 4)
        data = b"".join(r.tobytes() + pad for r in rows)
        os.lseek(self.fd, 0, 0); os.write(self.fd, data)
        if KEYLOG: _klog("f")

_RUNS, _SEGS, _GLYPH, _LINE = {}, {}, {}, {}
def _runs(i):
    """glyph i as (row, first column, length) runs of lit pixels"""
    if i not in _RUNS:
        out = []
        for gy, bits in enumerate(GLYPHS[i]):
            gx = 0
            while gx < GW:
                if bits >> (GW - 1 - gx) & 1:
                    n = 1
                    while gx + n < GW and bits >> (GW - 1 - gx - n) & 1: n += 1
                    out.append((gy, gx, n)); gx += n
                else: gx += 1
        _RUNS[i] = out
    return _RUNS[i]

def _seg(colour, n):
    k = (colour, n)
    if k not in _SEGS: _SEGS[k] = array("I", [colour]) * n
    return _SEGS[k]

# keys: the terminal stays raw (no echo, no line buffer) while the menu is up; bytes read ahead wait in _buf, one key at a time comes out
_raw, _buf = None, bytearray()
def raw_on():
    global _raw
    if termios is None or _raw is not None: return
    try: fd = sys.stdin.fileno(); _raw = termios.tcgetattr(fd); tty.setraw(fd)
    except Exception: _raw = None
def raw_off():
    global _raw
    if _raw is None: return
    try: termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, _raw)
    finally: _raw = None

def pending():
    """True when a key is already waiting: draw only when none is, so a held or quickly pressed key never lags behind the picture"""
    return bool(_buf) or bool(select.select([sys.stdin.fileno()], [], [], 0)[0])

def _key():
    """one key from _buf: a byte, or a whole ESC [ ... sequence (arrows, PgUp/PgDn); a lone ESC is Esc"""
    if _buf[0] != 0x1b or len(_buf) == 1: k = bytes(_buf[:1]); del _buf[:1]; return k
    if _buf[1] not in (0x5b, 0x4f): k = bytes(_buf[:1]); del _buf[:1]; return k        # ESC then another key: Esc first
    for j in range(2, len(_buf)):
        if 0x40 <= _buf[j] <= 0x7e: k = bytes(_buf[:j + 1]); del _buf[:j + 1]; return k
    return None                                                                    # sequence not complete yet

last_key = [0.0]       # when the last key came (ui.warm_up waits while keys are coming)
KEYLOG = os.environ.get("VM_KEYLOG")       # a file: "k <time>" per key read, "f <time>" per screen written (lag tests, tools/test_lag.py)
def _klog(tag):
    with open(KEYLOG, "a") as f: f.write(f"{tag} {time.time():.4f}\n")
def read_key():
    fd = sys.stdin.fileno(); own = _raw is None
    if own: old = termios.tcgetattr(fd); tty.setraw(fd)
    try:
        while True:
            if _buf:
                k = _key()
                if k is not None and not (k == b"\x1b" and len(_buf) == 0 and select.select([fd], [], [], 0.05)[0]): return k
                if k == b"\x1b": _buf[:0] = k                                       # more of the sequence came: read it first
                elif k is not None: return k
            if not select.select([fd], [], [], 0.05 if _buf else None)[0]:
                if _buf: k = bytes(_buf); _buf.clear(); return k                      # an unfinished sequence: give it as it is
                continue
            _buf.extend(os.read(fd, 64))
    finally:
        last_key[0] = time.time()
        if KEYLOG: _klog("k")
        if own: termios.tcsetattr(fd, termios.TCSADRAIN, old)

def wrap(text, width):
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            if len(line) + len(word) + (1 if line else 0) > width:
                out.append(line); line = word[:width]
            else: line = (line + " " + word) if line else word
        out.append(line)
    return out

KEY_UP, KEY_DOWN = (b"\x1b[A", b"k", b"w"), (b"\x1b[B", b"j", b"s")
KEY_LEFT, KEY_RIGHT = (b"\x1b[D", b"h", b"a"), (b"\x1b[C", b"l", b"d")
KEY_OK, KEY_BACK = (b"\r", b"\n", b" "), (b"\x1b", b"\x7f", b"\x08", b"q")
KEY_PGUP, KEY_PGDN = (b"\x1b[5~",), (b"\x1b[6~",)

def panel(scr, title, right="", colour=None):
    """a fresh page: title bar on top, right: a short notice at its right end (yellow, or this colour)"""
    W = scr.cols
    scr.clear(BG); scr.box(0, 0, W, 1, BAR); scr.text(1, 0, title.strip(), WHITE)
    if right: scr.text(W - 1 - len(right), 0, right, YEL if colour is None else colour)

BUTTON = {"Install": 0x006800, "Yes": 0x006800, "OK": 0x006800, "Remove": 0x900000}      # the others dark grey
def draw_buttons(scr, row, buttons, sel, active=True):
    c = max(1, (scr.cols - sum(len(b) + 2 for b in buttons) - len(buttons) + 1) // 2)
    for i, b in enumerate(buttons):
        on = active and i == sel; n = len(b) + 2
        scr.box(c, row, c + n, row + 1, SEL if on else BUTTON.get(b, 0x484848))
        scr.text(c, row, f">{b}<" if on else f" {b} ", SELFG if on else WHITE)
        c += n + 1

def hint_bar(scr, hints):
    """bottom line: what the buttons do here, [(key, word)]; what doesn't fit is left out"""
    W, R = scr.cols, scr.rows; wide = W > 40; c = 1
    scr.box(0, R - 1, W, R, BG)
    for k, word in hints:
        if wide: k = {"A": "A/Enter", "B": "B/Esc"}.get(k, k)
        if c + len(k) + 1 + len(word) > W: break
        scr.text(c, R - 1, k, HEAD); scr.text(c + len(k) + 1, R - 1, word, HELP); c += len(k) + len(word) + (4 if wide else 3)

CHECK = ("......##", ".....##.", "#...##..", "##.##...", ".###....", "..#.....")
def tick_box(scr, c, r, state, on):
    """a drawn box: X = green with a tick, # = grey with a tick (on, set elsewhere: can't change here), - = orange with a bar
    (only some are on), * = green with a dot (one of a list), space = empty"""
    x0, y0 = scr.cell(c, r); u, v = scr.sx, scr.sy
    def f(x, y, w, h, colour): scr.fill(x0 + x * u, y0 + y * v, x0 + (x + w) * u, y0 + (y + h) * v, colour)
    f(0, 1, 12, 10, SELFG if on else FG)
    if state == " ": f(1, 2, 10, 8, SEL if on else BG); return
    f(1, 2, 10, 8, PART if state == "-" else GREYED if state == "#" else TICK)
    if state == "-": f(3, 5, 6, 2, WHITE)
    elif state == "*": f(4, 4, 4, 4, WHITE)
    else:
        for y, row in enumerate(CHECK):
            for x, ch in enumerate(row):
                if ch == "#": f(2 + x, 3 + y, 1, 1, WHITE)

def rule(scr, r, c0=1):
    """a thin line at row r (may be a fraction) from column c0 to the right edge"""
    x0, y0 = scr.cell(c0, r); x1, _ = scr.cell(scr.cols - 1, r); scr.fill(x0, y0, x1, y0 + scr.sy, RULE)

TEXTCOL = {"\x01": 0x55FF55, "\x02": 0xFFFF55}

def dialog(scr, title, body, buttons=("OK",), sel=0, key=None):
    """message box: wrapped text and a button row. Returns the button index, or None.
    key: a function returning the next key (tests); default reads the terminal."""
    key = key or read_key; top = 0
    while True:
        W = scr.cols; lines = wrap(body, W - 4); page = max(1, scr.rows - 5)
        panel(scr, title)
        for i, l in enumerate(lines[top:top + page]):
            if l[:1] in TEXTCOL: scr.text(2, 1 + i, l[1:], TEXTCOL[l[0]])     # a coloured line (\x01 green, \x02 yellow)
            else: scr.text(2, 1 + i, l, FG)
        if top + page < len(lines): scr.text(W - 8, 1 + page, "more v", YEL)
        draw_buttons(scr, scr.rows - 2, buttons, sel)
        hint_bar(scr, [("A", "press"), ("B", "back")] + ([("<>", "choose")] if len(buttons) > 1 else []) + ([("^v", "scroll")] if len(lines) > page else []))
        scr.flush()
        k = key()
        if k is None: return sel
        if k in KEY_DOWN + KEY_PGDN and top + page < len(lines): top += page
        elif k in KEY_UP + KEY_PGUP and top: top -= page
        elif k in KEY_LEFT: sel = (sel - 1) % len(buttons)
        elif k in KEY_RIGHT + (b"\t",): sel = (sel + 1) % len(buttons)
        elif k in KEY_OK: return sel
        elif k in KEY_BACK: return None
        elif len(buttons) == 2 and k in (b"y", b"Y"): return 0
        elif len(buttons) == 2 and k in (b"n", b"N"): return 1
