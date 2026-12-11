"""Draw the menu straight onto the MiSTer framebuffer, rotated for a sideways CRT.

The Linux console on MiSTer can't rotate (the kernel has no FRAMEBUFFER_CONSOLE_ROTATION),
so this draws its own text with a small bitmap font, in the look of update_all's dialog
menus (blue screen, grey box, blue selection bar, button row):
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

# dialog colours (as update_all's whiptail/dialog screens)
BLUE, GREY, WHITE, BLACK = 0x0000A8, 0xC0C0C0, 0xFFFFFF, 0x000000
DARK, RED, YEL, CYAN = 0x404040, 0xA80000, 0xFFFF55, 0x00A8A8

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
        self.fd = os.open(fbpath, os.O_RDWR | (os.O_CREAT if size else 0))
        if not size: sys.stdout.write("\033[?25l\033[2J"); sys.stdout.flush()   # hide the console cursor
        self.clear(BLACK)

    def close(self):
        try: self.clear(BLACK); self.flush()
        finally:
            os.close(self.fd); sys.stdout.write("\033[?25h\033[2J\033[H"); sys.stdout.flush()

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
    def cell(self, c, r): return self.ox + c * self.cw, self.oy + r * self.ch

    def box(self, c0, r0, c1, r1, colour):
        """fill cells c0..c1-1, r0..r1-1"""
        x0, y0 = self.cell(c0, r0); x1, y1 = self.cell(c1, r1); self.fill(x0, y0, x1, y1, colour)

    def frame(self, c0, r0, c1, r1, light=WHITE, dark=BLACK):
        """a thin 3-D line inside the cell rectangle, like dialog's box border"""
        x0, y0 = self.cell(c0, r0); x1, y1 = self.cell(c1, r1)
        x0 += self.cw // 2; x1 -= self.cw // 2; y0 += self.ch // 2; y1 -= self.ch // 2
        t, u = self.sy, self.sx
        self.fill(x0, y0, x1, y0 + t, light); self.fill(x0, y0, x0 + u, y1, light)
        self.fill(x0, y1 - t, x1, y1, dark); self.fill(x1 - u, y0, x1, y1, dark)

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

def panel(scr, title):
    """the grey box over the whole screen (no screen title line above it), its title in the top edge"""
    W, R = scr.cols, scr.rows
    scr.clear(BLUE); scr.box(0, 0, W, R, GREY); scr.frame(0, 0, W, R)
    scr.text(max(1, (W - len(title)) // 2), 0, title, BLUE, GREY)

def draw_buttons(scr, row, buttons, sel, active=True):
    labels = [f"<{b}>" for b in buttons]
    gap = 1; total = sum(len(l) for l in labels) + gap * (len(labels) - 1)
    c = max(2, (scr.cols - total) // 2)
    for i, l in enumerate(labels):
        on = active and i == sel
        scr.text(c, row, l, WHITE if on else BLACK, BLUE if on else GREY)
        if on: scr.text(c + 1, row, l[1], YEL, BLUE)     # hot letter, as dialog shows it
        c += len(l) + gap

def dialog(scr, title, body, buttons=("OK",), sel=0, key=None):
    """update_all style message box: wrapped text and a button row. Returns the button index, or None.
    key: a function returning the next key (tests); default reads the terminal."""
    key = key or read_key; top = 0
    while True:
        W = scr.cols; lines = wrap(body, W - 4); page = max(1, scr.rows - 5)
        panel(scr, " " + title + " ")
        for i, l in enumerate(lines[top:top + page]): scr.text(2, 1 + i, l, BLACK)
        if top + page < len(lines): scr.text(W - 8, 1 + page, "more v", RED)
        draw_buttons(scr, scr.rows - 2, buttons, sel)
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
