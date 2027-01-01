"""Draw the menu straight onto the MiSTer framebuffer, rotated for a sideways CRT.

The Linux console on MiSTer can't rotate (the kernel has no FRAMEBUFFER_CONSOLE_ROTATION),
so this draws its own text with a small bitmap font: a black page with a title bar, a
cursor bar, buttons and a line of key hints, in the colours and with the art of a style (fbart.py):
  rot "cw"  for a monitor turned clockwise (checked with the webcam on a CW cabinet)
  rot "ccw" for a monitor turned anticlockwise
  rot "0"   normal, unrotated
The page is drawn upright into a buffer in character cells, then turned in one go.
Keys: Up/Down/Left/Right (the joystick sends arrow keys), Enter/A, Esc/Backspace.
"""
import glob, math, os, re, select, struct, sys, threading, time
from array import array
try: import fcntl, termios, tty
except ImportError: fcntl = termios = tty = None   # not on Windows (offline tests only)
from fbfont import W as GW, H as GH, GLYPHS
try: from fbfont import EXTRA
except ImportError: EXTRA = {}

FB = "/dev/fb0"
CONSOLE = "/dev/tty0"      # the console the MiSTer shows, whichever it is
SYS = "/sys/class/graphics/fb0"
FBMODE, CMD = "/sys/module/MiSTer_fb/parameters/mode", "/dev/MiSTer_cmd"
SMALL = (320, 240)      # the page on a big (HDMI) framebuffer: the MiSTer scales it up, like the 15 kHz screen

def fb_small():
    """On HDMI the framebuffer is the TV's size (1920x1080 = 8 MB a page: ~0.2-0.5 s a key press in Python). Ask the MiSTer for a
    320x240 page it scales up: the same layout as the 15 kHz CRT, a quarter of its pixels. Returns the command that puts it back"""
    try:
        f = open(FBMODE).read().split()
        fmt, rb, w, h = f[0], f[1], int(f[2]), int(f[3])
        big = not (w <= 640 and h <= 480)                   # a 15 kHz or small mode keeps its size
        if not big and fmt == "8888": return None
        nw, nh = SMALL if big else (w, h)                   # 32-bit pixels too: another script may have left 16-bit (rgb16)
        open(CMD, "w").write(f"fb_cmd1 8888 {rb} {nw} {nh}\n")
        import time
        for _ in range(40):         # the MiSTer applies it in its main loop
            time.sleep(0.05)
            if open(SYS + "/virtual_size").read().strip() == f"{nw},{nh}" and open(SYS + "/bits_per_pixel").read().strip() == "32":
                return f"fb_cmd1 {fmt} {rb} {w} {h}\n"
        open(CMD, "w").write(f"fb_cmd1 {fmt} {rb} {w} {h}\n")      # not taken: back as it was
    except (OSError, ValueError, IndexError): pass
    return None

# the page's colours (a style changes some of them, see use_style)
BG, FG, WHITE, YEL = 0x000000, 0xFFFFFF, 0xFFFFFF, 0xFFFF55
SEL, SELFG = 0x55FFFF, 0x000000                            # the line the cursor is on
HEAD, RULE, HELP, DIM, DOTS, GREYED = 0x55FFFF, 0x0090A8, 0xC8C8C8, 0xA8A8A8, 0x606060, 0x808080
TICK = 0x00A800                                            # the box of a list to pick one from: picked
SUM, KEYS, HINT = 0x55FFFF, 0x55FFFF, 0xC8C8C8              # the help's first line; the bottom line's buttons and what they do
INST, BTN = 0x55FF55, None                                 # "Installed"; the button row, None = a colour per button (BUTTON)
STYLE = {}                                                 # the style in use (fbart.STYLES)

_PLAIN = {k: v for k, v in list(globals().items()) if k in ("FG", "WHITE", "YEL", "SEL", "HEAD", "RULE", "HELP", "DIM", "DOTS", "TICK", "SUM", "KEYS", "HINT", "INST", "BTN")}
def use_style(style):
    """draw with this fbart style from now on"""
    g = globals(); c = style["colours"]; g.update(_PLAIN); g.update({"SUM": c["HEAD"], "KEYS": c["HEAD"]}); g.update(c)
    g["STYLE"] = style; g["METER"] = c.get("KEYS", c["SEL"]); _DECO.clear()

def console_cursor(show):
    """the text cursor of the MiSTer's own console, which blinks over the page. Over SSH that console isn't this terminal"""
    try:
        with open(CONSOLE, "w") as f: f.write("\033[?25h" if show else "\033[?25l")
    except OSError: pass

def picture(path):
    """what the screen shows: its lines only, the frame buffer's memory can be far larger"""
    try:
        size = int(open(SYS + "/stride").read()) * int(open(SYS + "/virtual_size").read().split(",")[1])
        with open(path, "rb") as f: return f.read(size)
    except (OSError, ValueError, IndexError): return None

class FBScreen:
    def __init__(self, rot="cw", scale=None, fbpath=FB, size=None, lent=None):
        """lent(): true while the screen is another program's, which draws only what changes: its picture is put back at the end"""
        self.rot = rot; self.scale = scale; self.fbpath = fbpath
        self.restore = self.page = None; self.lent = lent
        self.under = picture(fbpath) if lent and lent() else None
        if size: self.w, self.h, self.bpp = size[0], size[1], 4; self.stride = self.w * 4
        else:
            self.restore = fb_small()
            self.w, self.h = map(int, open(SYS + "/virtual_size").read().split(","))
            self.bpp = int(open(SYS + "/bits_per_pixel").read()) // 8
            self.stride = int(open(SYS + "/stride").read())
        self.fd = os.open(fbpath, os.O_RDWR | (os.O_CREAT if size else 0))
        self.console = not size
        if self.console: console_cursor(False); sys.stdout.write("\033[?25l\033[2J"); sys.stdout.flush(); raw_on()   # no cursor on this terminal either; keys unbuffered, no echo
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
        if rot in ("cw", "ccw"): self.rows -= 2      # a turned tube hides more at its top and bottom as seen
        # centre the character grid in the safe area
        self.ox = (self.lw - self.cols * self.cw) // 2; self.oy = (self.lh - self.rows * self.ch) // 2
        self.clear(BG)

    def close(self, keep=False):
        """keep: the page stays on the screen. The MiSTer then prints its own "Press any key to continue" on the
        Linux console, which can't turn: the cursor goes to the console's last line but one, so that line stays small
        at the edge (on the last line its newline would scroll the whole screen up)"""
        if self.fd < 0: return
        back = not keep and self.under is not None and self.lent()
        try:
            if back and not self.restore: self.put_back()
            elif not keep: self.clear(BG); self.flush()
        finally:
            os.close(self.fd); self.fd = -1; raw_off()
            if self.console: console_cursor(True)
            if self.restore:      # back to the full-size page, and wait until the MiSTer has applied it
                try:
                    open(CMD, "w").write(self.restore)
                    import time
                    want = ",".join(self.restore.split()[3:5])
                    for _ in range(40):
                        if open(SYS + "/virtual_size").read().strip() == want: break
                        time.sleep(0.05)
                    if back:
                        with open(self.fbpath, "r+b") as f: f.write(self.under)
                except OSError: pass
            sys.stdout.write("\033[?25h" + ("\033[999;1H\033[A" if keep else "\033[2J\033[H")); sys.stdout.flush()

    def put_back(self):
        """the other program's picture again. A line that isn't this page's any more was drawn by that program since: it stays"""
        n = self.stride; now = os.pread(self.fd, n * self.h, 0)
        for o in range(0, n * self.h, n):
            if self.page is None or now[o:o + n] == self.page[o:o + n]: os.pwrite(self.fd, self.under[o:o + n], o)

    # ---- drawing in logical (upright) pixels ----
    def clear(self, colour):
        self.px = array("I", [colour]) * (self.lw * self.lh)

    def fill(self, x0, y0, x1, y1, colour):
        x0, x1 = max(0, x0), min(self.lw, x1)
        if x1 <= x0: return
        row = array("I", [colour]) * (x1 - x0); rec = getattr(self, "_frec", None)
        for y in range(max(0, y0), min(self.lh, y1)):
            o = y * self.lw; self.px[o + x0:o + x1] = row
            if rec is not None: rec.append((o + x0, row))

    def deco(self, key, draw, gap=0):
        """a decoration made of many fills and letters (strips, the shaded edge, the art): drawn once, then put back as a few long pixel
        runs, so it costs a redraw almost nothing. gap: runs this many pixels apart become one, with the empty page between them"""
        k = (key, self.lw, self.lh, self.cw, self.ch, self.ox, self.oy)
        runs = _DECO.get(k)
        if runs is None:
            self._frec = rec = []; draw(); self._frec = None
            spans = []          # the pixels the fills covered, joined where they touch or overlap; their final colours read back
            for a, b in sorted((off, off + len(seg)) for off, seg in rec):
                if spans and a <= spans[-1][1] + gap: spans[-1][1] = max(spans[-1][1], b)
                else: spans.append([a, b])
            runs = [(a, self.px[a:b]) for a, b in spans]
            if len(_DECO) > 200: _DECO.clear()
            _DECO[k] = runs
        px = self.px
        for off, seg in runs: px[off:off + len(seg)] = seg

    # ---- drawing in character cells ----
    def cell(self, c, r):
        """top left pixel of a cell; c and r may be fractions (r is rounded to a whole font pixel)"""
        return self.ox + int(c * self.cw + 0.5), self.oy + int(r * self.ch / self.sy + 0.5) * self.sy

    def box(self, c0, r0, c1, r1, colour):
        """fill cells c0..c1-1, r0..r1-1"""
        x0, y0 = self.cell(c0, r0); x1, y1 = self.cell(c1, r1); self.fill(x0, y0, x1, y1, colour)

    def text(self, c, r, s, fg, bg=None):
        """draw s from cell (c, r). Each glyph is a list of runs of lit pixels (made once), written as array slices: drawing pixel by
        pixel took ~0.2 s a screen on the MiSTer's ARM, so key presses would queue up behind the redraws"""
        s = s[:max(0, self.cols - c)]
        if not s: return
        px = self.px; lk = (c, r, s, fg, bg, self.lw, self.cw, self.ch, self.ox, self.oy)
        hit = _LINE.get(lk)
        if hit is not None:       # the same text at the same place as a screen ago (most of a redraw): its pixel slices, made once
            for off, seg in hit: px[off:off + len(seg)] = seg
        else:
            hit = self._rec = []; self._text(c, r, s, fg, bg); self._rec = None
            if len(_LINE) > 4000: _LINE.clear()
            _LINE[lk] = hit
        if getattr(self, "_frec", None) is not None: self._frec.extend(hit)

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
                                 for gy, gx, n in _runs(o) for dy in range(sy)]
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
        if self.bpp == 2:       # a 16-bit page the MiSTer wouldn't switch (fb_small): RGB565, slower but readable
            pad = bytes(self.stride - self.w * 2); c = _RGB565
            data = b"".join(array("H", [c(v) for v in r]).tobytes() + pad for r in rows)
        else:
            pad = bytes(self.stride - self.w * 4)
            data = b"".join(r.tobytes() + pad for r in rows)
        os.lseek(self.fd, 0, 0); os.write(self.fd, data); self.page = data
        if KEYLOG: _klog("f")

_565 = {}
def _RGB565(v):
    if v not in _565: _565[v] = ((v >> 8) & 0xF800) | ((v >> 5) & 0x07E0) | ((v >> 3) & 0x001F)
    return _565[v]

_RUNS, _SEGS, _GLYPH, _LINE, _DECO = {}, {}, {}, {}, {}
def _runs(i):
    """the glyph of code point i as (row, first column, length) runs of lit pixels: ASCII, the box and block glyphs in
    fbfont.EXTRA (meters, the Install screen), else a blank"""
    if i not in _RUNS:
        out = []
        for gy, bits in enumerate(GLYPHS[i - 32] if 32 <= i < 127 else EXTRA.get(i, GLYPHS[0])):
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
    """True when a key is already waiting: draw only when none is, so a quickly pressed key never lags behind the picture"""
    if threading.get_ident() != _reader[0]: return bool(_got or _buf) or _waits(sys.stdin.fileno())       # the start-up thread only looks
    _take(); keep = bytearray()
    while _buf:
        k = _key()
        if k is None: break
        if not PUSHES.sent(k): keep += k
    _buf[:0] = keep
    return bool(_buf or _got)

def flush_keys():
    """drop every key pressed so far: after Install, Remove or an update, keys pressed while it ran must not act on the next screen.
    A stick still held counts again once it is let go and pushed"""
    del _buf[:]
    try:
        fd = sys.stdin.fileno()
        if termios is not None:
            try: termios.tcflush(fd, termios.TCIFLUSH)
            except Exception: pass
        while _waits(fd):
            if not os.read(fd, 4096): break
    except (OSError, ValueError): pass
    PUSHES.read(); PUSHES.clear(); del _got[:]

_got = []               # the keys PUSHES gave that weren't asked for yet
_reader = [threading.get_ident()]
def _waits(fd): return bool(select.select([fd], [], [], 0)[0])
def _take():
    """read what is there, without waiting. The terminal first: whatever it has, PUSHES has too"""
    fd = sys.stdin.fileno()
    if _waits(fd): _buf.extend(os.read(fd, 64))
    _got.extend(PUSHES.read())

# The terminal gives a held stick as 20 presses a second and doesn't say when it is let go. On the MiSTer's own console the stick, A
# and B come from the input devices instead, and the terminal's copy of them is dropped. The rules are those of TATE Arcade's list
# with "Stick repeat" on Normal (tate_arcade/controls.py): a push is one step, and one still held repeats
STEP, SIDE = (0.45, 0.11), (0.55, 0.3)      # seconds until a held direction counts again, then between repeats: up and down, left and right
BOUNCE = 0.03           # seconds: a switch that closes again this soon after it opened was never let go
TURN = 0.12             # seconds: a second direction counts once it is held this long after the first was let go
EVENT = struct.Struct("llHHi")
EVIOCGKEY, EVIOCGBIT_KEY = 0x80604518, 0x80604521       # the keys that are down, the keys it has: 96 bytes, a bit for each
ARROWS = {103: b"\x1b[A", 108: b"\x1b[B", 105: b"\x1b[D", 106: b"\x1b[C"}
SENDS = {**ARROWS, 28: b"\r", 1: b"\x1b"}

def on_console():
    try: return bool(re.match(r"/dev/tty\d+$", os.ttyname(sys.stdin.fileno())))
    except (OSError, ValueError, AttributeError): return False

def key_bits(fd, what):
    bits = fcntl.ioctl(fd, what, bytes(96)); return {k for k in range(256) if bits[k >> 3] >> (k & 7) & 1}

class Pushes:
    """the arrow keys, Enter and Esc of every input device that has them (MiSTer sends the stick, A and B as such a device)"""
    def __init__(self):
        self.fds = {}; self.scan_at = 0; self.on = None
        self.copies = []        # (key, when) for each one the terminal gets too
        self.let_go = {}        # (device, key): when
        self.clear()

    def clear(self): self.held = []; self.way = None; self.next = math.inf

    def scan(self):
        self.scan_at = time.monotonic() + 2
        if self.on is None: self.on = fcntl is not None and on_console()
        for path in glob.glob("/dev/input/event*") if self.on else ():
            if path in self.fds: continue
            try: fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError: continue
            try: ok = ARROWS.keys() <= key_bits(fd, EVIOCGBIT_KEY)
            except OSError: ok = False
            if ok: self.fds[path] = fd
            else: os.close(fd)

    def read(self):
        """the keys pressed since the last time, in order"""
        if time.monotonic() >= self.scan_at: self.scan()
        out = []
        for path, fd in list(self.fds.items()):
            while True:
                try: data = os.read(fd, EVENT.size * 64)
                except BlockingIOError: break
                except OSError: self.drop(path); break       # unplugged
                if not data: break
                for sec, usec, kind, code, value in EVENT.iter_unpack(data):
                    if kind == 1 and code in SENDS and self.change((path, code), value, sec + usec / 1e6): out.append(SENDS[code])
        return out

    def change(self, key, value, when):
        """value: 1 pressed, 0 let go, 2 repeated by the device. True when it counts"""
        if value: self.copies.append((SENDS[key[1]], time.monotonic()))
        if value == 2: return False
        if not value:
            self.let_go[key] = when
            if key in self.held: self.held.remove(key); self.released()
            return False
        new = not 0 <= when - self.let_go.get(key, -math.inf) < BOUNCE
        if key[1] not in ARROWS: return new
        if key not in self.held: self.held.append(key)
        if self.way: return False
        self.way = key[1]; self.next = time.monotonic() + self.wait(0)
        return new

    def wait(self, again): return (SIDE if self.way in (105, 106) else STEP)[again]

    def released(self):
        if self.way not in [k for _, k in self.held]:
            self.way = None; self.next = time.monotonic() + TURN if self.held else math.inf

    def drop(self, path):
        os.close(self.fds.pop(path)); self.held = [k for k in self.held if k[0] != path]; self.released()

    def due(self):
        """the key of the direction that counts again now, or None"""
        if time.monotonic() < self.next: return None
        for k in list(self.held):       # its "let go" can be lost when nothing was read for long
            try: down = k[1] in key_bits(self.fds[k[0]], EVIOCGKEY)
            except (OSError, KeyError): down = True
            if not down: self.held.remove(k)
        self.released()
        if not self.held: return None
        again = self.way is not None; self.way = self.way or self.held[-1][1]
        self.next = time.monotonic() + self.wait(again)
        return ARROWS[self.way]

    def sent(self, k):
        """this key from the terminal is the copy of one read here"""
        now = time.monotonic(); self.copies = [c for c in self.copies if now - c[1] < 1]
        for i, c in enumerate(self.copies):
            if c[0] == k: del self.copies[i]; return True
        return False

PUSHES = Pushes()

def _key():
    """one key from _buf: a byte, or a whole ESC [ ... sequence (arrows, PgUp/PgDn); a lone ESC is Esc"""
    if _buf[0] != 0x1b or len(_buf) == 1: k = bytes(_buf[:1]); del _buf[:1]; return k
    if _buf[1] not in (0x5b, 0x4f): k = bytes(_buf[:1]); del _buf[:1]; return k        # ESC then another key: Esc first
    for j in range(2, len(_buf)):
        if 0x40 <= _buf[j] <= 0x7e: k = bytes(_buf[:j + 1]); del _buf[:j + 1]; return k
    return None                                                                    # sequence not complete yet

last_key = [0.0]       # when the last key came (ui.warm_up waits while keys are coming)
KEYLOG = os.environ.get("VM_KEYLOG")       # a file: "k <time>" per key read, "f <time>" per screen written (lag tests)
def _klog(tag):
    with open(KEYLOG, "a") as f: f.write(f"{tag} {time.time():.4f}\n")
WAKE = b"\x00wake"          # read_key(wake=True) gives this when another thread called wake(): redraw, something changed
_wake = []
def wake():
    if not _wake: return
    try: os.write(_wake[1], b"x")
    except OSError: pass
def _wake_fd():
    if not _wake: _wake.extend(os.pipe())
    return _wake[0]

def read_key(wake=False, timeout=None):
    """the next key; WAKE when another thread asks for a redraw (wake=True); None when none came in timeout seconds"""
    fd = sys.stdin.fileno(); own = _raw is None
    wfd = _wake_fd() if wake else None
    if own: old = termios.tcgetattr(fd); tty.setraw(fd)
    came = True; woken = False; _reader[0] = threading.get_ident(); end = math.inf if timeout is None else time.monotonic() + timeout
    try:
        while True:
            _take()
            if _buf:
                k = _key()
                if k is not None and PUSHES.sent(k): continue
                if k is not None and not (k == b"\x1b" and len(_buf) == 0 and select.select([fd], [], [], 0.05)[0]): return k
                if k is not None: _buf[:0] = k                                      # more of the sequence came: read it first
            elif _got: return _got.pop(0)
            elif woken: return WAKE
            else:
                k = PUSHES.due()
                if k: return k
            now = time.monotonic(); evs = list(PUSHES.fds.values())
            nap = 0.05 if _buf else max(0, min(end, PUSHES.next, PUSHES.scan_at if PUSHES.on else math.inf) - now)
            ready = select.select([fd, *evs] + ([wfd] if wfd is not None else []), [], [], None if nap == math.inf else nap)[0]
            if wfd is not None and wfd in ready:
                os.read(wfd, 64); woken = True
            if not ready:
                if _buf: k = bytes(_buf); _buf.clear(); return k                      # an unfinished sequence: give it as it is
                if time.monotonic() >= end: came = False; return None
    finally:
        if came:
            last_key[0] = time.time()
            if KEYLOG: _klog("k")
        if own: termios.tcsetattr(fd, termios.TCSADRAIN, old)

COLOURS = "\x01\x02\x03"
def _cut(word, room):
    """how much of a long word goes on a line with room characters: up to the last / that fits, else the last _ - . :, else room"""
    if len(word) <= room: return len(word)
    ks = [i + 1 for i, c in enumerate(word[:room]) if c in "/_-.:" and i + 1 >= room // 3]; ks = [k for k in ks if word[k - 1] == "/"] or ks
    good = [k for k in ks if len(word) - k >= 5]        # no short tail on the next line (".rbf")
    return (good or ks or [room])[-1]

def wrap(text, width):
    """lines of at most width characters; a coloured paragraph (\x01-\x03 first) keeps its colour on every line, one that starts
    with "- " or spaces its indent, and a word longer than a line is split over lines, never cut"""
    out = []
    for para in text.split("\n"):
        col = para[0] if para[:1] and para[0] in COLOURS else ""
        if col: para = para[1:]
        ind = 2 if para.startswith("- ") else len(para) - len(para.lstrip(" ")); w = width - ind
        lines, line = [], ""
        for word in para[ind:].split(" "):
            if len(word) > w:               # a long name or path: goes on after what the line has, split after / _ - . :
                while word:
                    room = w - (len(line) + 1 if line else 0)
                    if room < 4: lines.append(line); line = ""; continue
                    n = _cut(word, room); piece, word = word[:n], word[n:]
                    line = (line + " " + piece) if line else piece
                    if word: lines.append(line); line = ""
                continue
            if len(line) + len(word) + (1 if line else 0) > w:
                lines.append(line); line = word
            else: line = (line + " " + word) if line else word
        lines.append(line)
        out += [col + (" " * ind if i else para[:ind]) + l if l else l for i, l in enumerate(lines)]
    return out

# arrows only: letters do nothing (a pad's A selects, so the letter A must not go back)
KEY_UP, KEY_DOWN = (b"\x1b[A",), (b"\x1b[B",)
KEY_LEFT, KEY_RIGHT = (b"\x1b[D",), (b"\x1b[C",)
KEY_OK, KEY_BACK = (b"\r", b"\n", b" "), (b"\x1b", b"\x7f", b"\x08")
KEY_PGUP, KEY_PGDN = (b"\x1b[5~",), (b"\x1b[6~",)

METER = 0x40A0FF
def strip(scr, r0, r1):
    """a title bar across the page over rows r0..r1: dark at both ends, bright in the middle, a light rim below"""
    def draw():
        x0, y0 = scr.cell(0, r0); x1, y1 = scr.cell(scr.cols, r1); n = 16; S = STYLE["strip"]
        for k in range(n): scr.fill(x0 + (x1 - x0) * k // n, y0, x0 + (x1 - x0) * (k + 1) // n, y1, S[k if k < n // 2 else n - 1 - k])
        scr.fill(x0, y1 - scr.sy, x1, y1, STYLE["rim"])
    scr.deco(("strip", r0, r1), draw)

def border(scr, r0):
    """three shades down the left edge from row r0, inside the first column (a right one would cover the counts)"""
    if not STYLE["edge"]: return
    def draw():
        R = scr.rows; w = max(1, scr.cw // 3)
        for r in range(int(r0), R - 1):
            x, y = scr.cell(0, r)
            for k, c in enumerate(STYLE["edge"][(r - r0) / max(1, R - 1 - r0) >= .5]): scr.fill(x + k * w, y, x + (k + 1) * w, y + scr.ch, c)
    scr.deco(("border", r0), draw)

def head(scr, y, text): scr.deco(("head", y, text), lambda: STYLE["head"](scr, y, scr.cols, text), gap=24)
def logo(scr, r0): scr.deco(("logo", r0), lambda: STYLE["logo"](scr, r0, scr.cols), gap=24)       # 4 rows
def foot(scr, r0): scr.deco(("foot", r0), lambda: STYLE["foot"](scr, r0, scr.cols), gap=24)       # 3.5 rows

FACE_GREY = 0x303030
def face(scr, c, r, word, colour, fg):
    """the button at the end of a line, ending at column c: raised, with a light top and left edge and a dark bottom and right one"""
    c0 = c - len(word); x0, y0 = scr.cell(c0, r); x1, y1 = scr.cell(c, r + 1); u, v = scr.sx, scr.sy; grey = colour == FACE_GREY
    hi, lo = (0x484848, 0x181818) if grey else (0xFFFFFF, 0x202020)
    scr.fill(x0, y0, x1, y1, colour); scr.fill(x0, y0, x1, y0 + v, hi); scr.fill(x0, y0, x0 + u, y1, hi)
    scr.fill(x0, y1 - v, x1, y1, lo); scr.fill(x1 - u, y0, x1, y1, lo); scr.text(c0, r, word, fg)

def shaded(colour, f): return sum(int((colour >> b & 255) * f + .5) << b for b in (16, 8, 0))

def page(scr, top=1):
    """an empty page with the shaded left edge from row top"""
    scr.clear(BG); border(scr, top)

def panel(scr, title, right="", colour=None):
    """a fresh page with a title bar; right: a short notice at its right end (yellow, or this colour)"""
    W = scr.cols
    page(scr); strip(scr, 0, 1); scr.text(1, 0, title.strip(), WHITE)
    if right: scr.text(W - 1 - len(right), 0, right, YEL if colour is None else colour)

BUTTON = {**dict.fromkeys(("Install", "Install now", "Download", "Try again", "OK"), 0x006800), "Remove": 0x900000, "Yes, remove": 0x900000}      # the others dark grey
def draw_buttons(scr, row, buttons, sel, active=True):
    c = max(1, (scr.cols - sum(len(b) + 2 for b in buttons) - len(buttons) + 1) // 2)
    for i, b in enumerate(buttons):
        on = active and i == sel; n = len(b) + 2
        scr.box(c, row, c + n, row + 1, SEL if on else BTN or BUTTON.get(b, 0x484848))
        scr.text(c, row, f">{b}<" if on else f" {b} ", SELFG if on else 0xFFFFFF)
        c += n + 1

def hint_bar(scr, hints):
    """bottom line: what the buttons do here, [(key, word)]; what doesn't fit is left out"""
    W, R = scr.cols, scr.rows; wide = W > 40; c = 1
    scr.box(0, R - 1, W, R, BG)
    for k, word in hints:
        if wide: k = {"A": "A/Enter", "B": "B/Esc"}.get(k, k)
        if c + len(k) + 1 + len(word) > W: break
        scr.text(c, R - 1, k, KEYS); scr.text(c + len(k) + 1, R - 1, word, HINT); c += len(k) + len(word) + (4 if wide else 3)

def pick_box(scr, c, r, picked, on):
    """the box of a list to pick one from: green with a dot when picked, else empty; on = the cursor is on its line"""
    x0, y0 = scr.cell(c, r); u, v = scr.sx, scr.sy
    def f(x, y, w, h, colour): scr.fill(x0 + x * u, y0 + y * v, x0 + (x + w) * u, y0 + (y + h) * v, colour)
    f(0, 1, 12, 10, SELFG if on else FG); f(1, 2, 10, 8, TICK if picked else SEL if on else BG)
    if picked: f(4, 4, 4, 4, 0xFFFFFF)

def rule(scr, r, c0=1):
    """a thin line at row r (may be a fraction) from column c0 to the right edge"""
    x0, y0 = scr.cell(c0, r); x1, _ = scr.cell(scr.cols - 1, r); scr.fill(x0, y0, x1, y0 + scr.sy, RULE)
