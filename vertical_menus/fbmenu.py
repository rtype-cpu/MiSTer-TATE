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
import os, sys, select
from array import array
try: import termios, tty
except ImportError: termios = tty = None   # not on Windows (offline tests only)
from fbfont import W as GW, H as GH, GLYPHS

FB = "/dev/fb0"
SYS = "/sys/class/graphics/fb0"

# the "Night" colours (tried out in script/prototype): black page, cyan cursor bar and headings
BG, FG, WHITE, YEL = 0x000000, 0xFFFFFF, 0xFFFFFF, 0xFFFF55
BAR, SEL, SELFG = 0x0000A8, 0x55FFFF, 0x000000             # title bar; the line the cursor is on
HEAD, RULE, HELP, DIM, DOTS, GREYED = 0x55FFFF, 0x0090A8, 0xC8C8C8, 0xA8A8A8, 0x606060, 0x808080
TICK, PART = 0x00A800, 0xC87800                            # tick boxes: on, only some on

class FBScreen:
    def __init__(self, rot="cw", scale=None, fbpath=FB, size=None):
        self.rot = rot
        if size: self.w, self.h, self.bpp = size[0], size[1], 4; self.stride = self.w * 4
        else:
            self.w, self.h = map(int, open(SYS + "/virtual_size").read().split(","))
            self.bpp = int(open(SYS + "/bits_per_pixel").read()) // 8
            self.stride = int(open(SYS + "/stride").read())
        self.lw, self.lh = (self.h, self.w) if rot in ("cw", "ccw") else (self.w, self.h)
        # the tube is 4:3 whatever the mode (640x240 at 15 kHz has pixels twice as wide as tall),
        # so scale x and y apart to keep the letters square as seen on the screen
        vw, vh = (3, 4) if rot in ("cw", "ccw") else (4, 3)
        r = (vw / self.lw) / (vh / self.lh)          # width/height of one pixel as seen
        if scale: self.sx = self.sy = scale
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
        self.fd = os.open(fbpath, os.O_RDWR | (os.O_CREAT if size else 0))
        if not size: sys.stdout.write("\033[?25l\033[2J"); sys.stdout.flush()   # hide the console cursor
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
            os.close(self.fd)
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
        sx, sy = self.sx, self.sy
        for i, chx in enumerate(s):
            if c + i >= self.cols: break
            x0, y0 = self.cell(c + i, r)
            if bg is not None: self.fill(x0, y0, x0 + self.cw, y0 + self.ch, bg)
            o = ord(chx); g = GLYPHS[o - 32] if 32 <= o < 127 else GLYPHS[0]
            for gy, bits in enumerate(g):
                if not bits: continue
                yy = y0 + gy * sy + (sy if self.ch >= (GH + 2) * sy else 0)
                for gx in range(GW):
                    if bits >> (GW - 1 - gx) & 1:
                        xx = x0 + sx + gx * sx
                        if sx == 1:
                            for dy in range(sy): self.px[(yy + dy) * self.lw + xx] = fg
                        else: self.fill(xx, yy, xx + sx, yy + sy, fg)

    # ---- turn the page and write it to the framebuffer ----
    def flush(self):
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

def read_key():
    fd = sys.stdin.fileno(); old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd); k = os.read(fd, 1)
        if k == b"\x1b":
            while select.select([fd], [], [], 0.05)[0]:
                k += os.read(fd, 8)
                if len(k) >= 3: break
        return k
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)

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

def panel(scr, title, right=""):
    """a fresh page: title bar on top, right: a short notice at its right end"""
    W = scr.cols
    scr.clear(BG); scr.box(0, 0, W, 1, BAR); scr.text(1, 0, title.strip(), WHITE)
    if right: scr.text(W - 1 - len(right), 0, right, YEL)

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
    """a drawn box: X = green with a tick, - = orange with a bar (only some are on), * = green with a dot (one of a list), space = empty"""
    x0, y0 = scr.cell(c, r); u, v = scr.sx, scr.sy
    def f(x, y, w, h, colour): scr.fill(x0 + x * u, y0 + y * v, x0 + (x + w) * u, y0 + (y + h) * v, colour)
    f(0, 1, 12, 10, SELFG if on else FG)
    if state == " ": f(1, 2, 10, 8, SEL if on else BG); return
    f(1, 2, 10, 8, PART if state == "-" else TICK)
    if state == "-": f(3, 5, 6, 2, WHITE)
    elif state == "*": f(4, 4, 4, 4, WHITE)
    else:
        for y, row in enumerate(CHECK):
            for x, ch in enumerate(row):
                if ch == "#": f(2 + x, 3 + y, 1, 1, WHITE)

def rule(scr, r, c0=1):
    """a thin line at row r (may be a fraction) from column c0 to the right edge"""
    x0, y0 = scr.cell(c0, r); x1, _ = scr.cell(scr.cols - 1, r); scr.fill(x0, y0, x1, y0 + scr.sy, RULE)

def dialog(scr, title, body, buttons=("OK",), sel=0, key=None):
    """message box: wrapped text and a button row. Returns the button index, or None.
    key: a function returning the next key (tests); default reads the terminal."""
    key = key or read_key; top = 0
    while True:
        W = scr.cols; lines = wrap(body, W - 4); page = max(1, scr.rows - 5)
        panel(scr, title)
        for i, l in enumerate(lines[top:top + page]): scr.text(2, 1 + i, l, FG)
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
