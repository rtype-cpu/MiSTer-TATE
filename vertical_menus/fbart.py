"""The menu's eight ANSI art styles: colours, the TATE logo, the section heads and the picture at the bottom. ui.py picks one per run.
Original art, drawn with filled cells, half cells (two to a line of text) and single pixels; every function gets the screen, the row
it starts at and the page's width in characters, and draws through scr.deco (fbmenu), so a redraw only puts the pixels back.

A style: colours (laid over fbmenu's own, see fbmenu.use_style), face (the buttons at the end of each line: go = opens or runs
something, on, off, lit = the line the cursor is on), strip (a title bar's shades from its ends to its middle), rim (the light line
under it), edge (the shades of the left border at the top and the bottom, or None), logo, head and foot."""
import math

LOGO = {"T": ("#####", "#####", "..#..", "..#..", "..#..", "..#.."), "A": (".###.", "##.##", "##.##", "#####", "##.##", "##.##"),
        "E": ("#####", "##...", "####.", "##...", "##...", "#####")}

def rnd(i):
    """a number from 0 to 1 that is always the same for the same i"""
    v = math.sin(i * 12.9898 + 4.1) * 43758.5453; return v - math.floor(v)

def ramp(cols, f): return cols[min(len(cols) - 1, int(f * len(cols)))]
def mid(W): return (W - 23) // 2         # the first column of a centred logo

def half(scr, r0, x, hy, col, w=1):
    """a half cell: hy counts half lines from row r0"""
    scr.box(x, r0 + hy / 2, x + w, r0 + (hy + 1) / 2, col)

def bitmap(scr, r0, x, hy, rows, pal):
    for j, line in enumerate(rows):
        for i, ch in enumerate(line):
            if ch in pal: half(scr, r0, x + i, hy + j, pal[ch])

def letters(slant=0.0):
    """the half cells of the word TATE, six to a letter's height; slant leans them to the right"""
    return [(n * 6 + x + int((5 - y) * slant), y) for n, ch in enumerate("TATE") for y, row in enumerate(LOGO[ch]) for x, b in enumerate(row) if b == "#"]

def outlined(scr, r0, c0, hy, cells, line, colour):
    for x, y in cells: half(scr, r0, c0 + x - 1, hy + y - 1, line, 3); half(scr, r0, c0 + x - 1, hy + y, line, 3); half(scr, r0, c0 + x - 1, hy + y + 1, line, 3)
    for x, y in cells: half(scr, r0, c0 + x, hy + y, colour(x, y))

def shade(scr, c0, r0, c1, r1, col, d):
    """a shade block: d of every 4 pixels set"""
    x0, y0 = scr.cell(c0, r0); x1, y1 = scr.cell(c1, r1); u, v = scr.sx, scr.sy
    if d >= 4: scr.fill(x0, y0, x1, y1, col); return
    for j, y in enumerate(range(y0, y1, v)):
        for i, x in enumerate(range(x0, x1, u)):
            if ((0, 2), (3, 1))[j % 2][i % 2] < d: scr.fill(x, y, x + u, y + v, col)

def stars(scr, r0, W, halves, seed, n):
    for i in range(n):
        x, y = scr.cell(rnd(seed + i) * (W - 1) + .3, r0 + rnd(seed + 99 + i) * (halves / 2 - .1))
        scr.fill(x, y, x + scr.sx, y + scr.sy, (0xFFFFFF, 0x8090B0, 0x506080)[i % 3])

def rain(scr, r0, W, rows, seed):
    """falling code, each column fading upwards"""
    for x in range(W):
        tip = int(rnd(seed + x * 3) * (rows + 3))
        for r in range(rows):
            if 0 <= tip - r < 4: scr.text(x, r0 + r, "0123456789ABCDEF<>*+=:"[int(rnd(seed + x * 17 + r * 5) * 22)], (0xA0FFB0, 0x28B040, 0x187028, 0x0C4018)[tip - r])

# ---- Slime: toxic green letters dripping down the page
def slime_logo(scr, r0, W):
    c0 = mid(W); G = (0xF0FFB0, 0xB0FF50, 0x70F030, 0x40D020, 0x28A818, 0x187810)
    outlined(scr, r0, c0, 0, letters(), 0x083808, lambda x, y: G[y])
    for x, n in ((2, 2), (7, 1), (10, 2), (14, 1), (18, 2), (21, 1)):
        for k in range(n): half(scr, r0, c0 + x, 6 + k, 0x90FF40 if k == n - 1 else 0x28A818)
def slime_head(scr, y, W, text):
    for k in range(W - 2): scr.box(1 + k, y + .08, 2 + k, y + .92, ramp((0x28A028, 0x208020, 0x186018, 0x104010, 0x082808), k / (W - 2)))
    scr.text(2, y, text, 0xFFFFFF)
    for k in range(4): x = W - 3 - k * 4; scr.box(x, y + .9, x + .5, y + 1.15 + .15 * (k % 2), 0x104010)
def slime_foot(scr, r0, W):
    for x in range(W):
        h = int(2.4 + 1.6 * math.sin(x * .55) + rnd(x) * 1.2 + .5)
        for k in range(h): half(scr, r0, x, 6 - k, 0x70F030 if k == h - 1 else 0x30A820 if k == h - 2 else 0x146010)
    for x, y in ((4, 0), (12, 1), (20, 0), (27, 1)): half(scr, r0, x, y, 0x90FF40)

# ---- Graffiti: slanted spray-can letters, spray cans and a paint line
def graffiti_logo(scr, r0, W):
    c0 = mid(W) - 1; C = (0xFF50D0, 0xFF60A0, 0xFF7070, 0xFF9040, 0xFFB830, 0xFFE850); L = letters(.5)
    for i in range(26): half(scr, r0, int(rnd(i + 5) * W), int(rnd(i + 60) * 8), (0x00A8A8, 0x6030A0, 0x205080)[i % 3])
    for x, y in L: half(scr, r0, c0 + x + 2, y + 2, 0x00C8C8)
    outlined(scr, r0, c0, 1, L, 0x300050, lambda x, y: C[y])
    for x, y in L:
        if y == 0 and x % 3 == 0: scr.box(c0 + x + .2, r0 + .55, c0 + x + .8, r0 + .75, 0xFFFFFF)
def graffiti_head(scr, y, W, text):
    n = len(text) + 3
    for k in range(4): scr.box(1 + k * .25, y + k * .25, 1 + n + k * .25, y + (k + 1) * .25, 0xC83080)
    scr.text(2, y, text, 0xFFFFFF)
    for i in range(14):
        x = n + 2.5 + rnd(i + len(text)) * (W - n - 4); f = rnd(i + 40) * .7
        scr.box(x, y + f, x + .4, y + f + .2, (0xFF60C0, 0xFFB020, 0x00C0C0)[i % 3])
def graffiti_foot(scr, r0, W):
    for x in range(7, W - 1):
        for k in range(3):
            if rnd(x * 3 + k) < .75: half(scr, r0, x, 2 + k, (0xFF60C0, 0xFF9040, 0xFFE040)[k])
    for i in range(6):
        x = 9 + int(rnd(i + 7) * (W - 12)); half(scr, r0, x, 5, 0xFFE040)
        if i % 2: half(scr, r0, x, 6, 0xFFB020)
    bitmap(scr, r0, 2, 0, (".gg.", ".ww.", "rrrr", "rwwr", "rwwr", "rrrr", "gggg"), {"r": 0xE03050, "w": 0xE8E8E8, "g": 0x909090})

# ---- Chrome: a chrome logo on a sunset, a sun over a neon grid
def chrome_logo(scr, r0, W):
    c0 = mid(W)
    for k, c in enumerate((0x100028, 0x200038, 0x380048, 0x580858, 0x801860, 0xB03058, 0xE05848, 0xFF9040)): half(scr, r0, 0, k, c, W)
    stars(scr, r0, W, 4, 3, 16)
    outlined(scr, r0, c0, 1, letters(), 0x000018, lambda x, y: (0x2858B0, 0x70B8FF, 0xF8FFFF, 0x603010, 0xD08820, 0xFFF0A0)[y])
    for x in (c0 + 4, c0 + 22): half(scr, r0, x, 1, 0xFFFFFF); scr.box(x + .4, r0, x + .6, r0 + 1.5, 0xFFFFFF)
def chrome_head(scr, y, W, text):
    scr.text(1, y, text, 0x60E0FF)
    for k, c in enumerate((0x60E0FF, 0xA080FF, 0xFF50D0, 0xFF9040)): scr.box(len(text) + 2, y + .2 + k * .18, W - 1, y + .28 + k * .18, c)
def chrome_foot(scr, r0, W):
    x0, y0 = scr.cell(0, r0 + 1.5); x1, y1 = scr.cell(W, r0 + 3.5); cx = (x0 + x1) // 2; H = y1 - y0; u, v = scr.sx, scr.sy
    for k, w in enumerate((2, 3.4, 4.2, 4.7, 4.9, 5)):
        a = r0 + k * .25; h = int(w * scr.cw + .5)
        scr.fill(cx - h, scr.cell(0, a)[1], cx + h, scr.cell(0, a + (.17 if k > 2 else .25))[1], (0xFFE860, 0xFFB040, 0xFF7060)[k >> 1])
    scr.fill(x0, y0, x1, y1, 0x180030)
    for y in range(0, H, v):
        for g in range(-14, 15):
            x = int(cx + g * scr.cw * 4.2 * (.15 + y / H) + .5)
            if x0 <= x < x1: scr.fill(x, y0 + y, x + u, y0 + y + v, 0xC030B0)
    for f in (0, .1, .24, .44, .7, .98): y = y0 + int(f * H / v + .5) * v; scr.fill(x0, y, x1, y + v, 0xFF60E0)

# ---- Skyline: a moon and stars, a city with lit windows
def skyline_logo(scr, r0, W):
    for k, c in enumerate((0x040818, 0x060C20, 0x081028, 0x0A1430, 0x0E1A3C, 0x122048, 0x182858, 0x203468)): half(scr, r0, 0, k, c, W)
    stars(scr, r0, W, 8, 21, 40); bitmap(scr, r0, W - 5, 0, (".yy.", "yy..", "yy..", ".yy."), {"y": 0xFFF0B0})
    outlined(scr, r0, mid(W) - 2, 1, letters(), 0x040818, lambda x, y: (0xFFFFFF, 0xD8E8FF, 0xA0C0F8, 0x7098E0, 0x4870C0, 0x305098)[y])
def skyline_head(scr, y, W, text):
    scr.box(1, y + .08, W - 1, y + .92, 0x182858); scr.text(2, y, text, 0xFFFFFF)
    for c in range(len(text) + 4, W - 2):
        for k in (0, 1): scr.box(c + .25, y + .25 + k * .33, c + .65, y + .42 + k * .33, 0xFFD860 if rnd(c * 2 + k + len(text)) < .5 else 0x0C1838)
def skyline_foot(scr, r0, W):
    stars(scr, r0, W, 4, 70, 20); x = i = 0
    while x < W:
        w = min(W - x, 3 + int(rnd(i + 11) * 3)); h = 2 + int(rnd(i + 31) * 5)
        scr.box(x, r0 + (7 - h) / 2, x + w, r0 + 3.5, (0x182858, 0x203468, 0x142048)[i % 3])
        if h > 5: scr.box(x + w / 2 - .1, r0, x + w / 2 + .1, r0 + (7 - h) / 2, 0xFF5050)
        for a in range(w):
            for b in range(h):
                if rnd(i * 50 + a * 9 + b) < .55:
                    t = r0 + (7 - h + b) / 2; scr.box(x + a + .3, t + .15, x + a + .7, t + .33, 0xFFD860 if rnd(a + b * 7 + i) < .8 else 0x90C8FF)
        x += w; i += 1

# ---- Shooter: a starfield, a ship and two enemies, laser-beam heads
def shooter_logo(scr, r0, W):
    stars(scr, r0, W, 8, 40, 45)
    outlined(scr, r0, mid(W), 1, letters(), 0x300000, lambda x, y: (0xFFFFE0, 0xFFE860, 0xFFB030, 0xFF7020, 0xE03810, 0xA01008)[y])
    half(scr, r0, 0, 3, 0x60D0FF, mid(W) - 2); half(scr, r0, W - mid(W) + 2, 4, 0x60D0FF, mid(W) - 2)
def shooter_head(scr, y, W, text):
    a = len(text) + 2; scr.text(1, y, text, 0xFFFFFF)
    scr.box(a, y + .3, W - 3, y + .7, 0x103880); scr.box(a, y + .4, W - 2, y + .6, 0x60D0FF); scr.box(W - 3, y + .25, W - 1.5, y + .75, 0xFFFFFF)
def shooter_foot(scr, r0, W):
    P = {"w": 0xD8E0E8, "c": 0x60D0FF, "b": 0x3070D0, "r": 0xE03810, "o": 0xFFC040, "m": 0xC040D0, "y": 0xFFFF60}; c = W // 2 - 3
    foe = ("m.m.m", "mmymm", ".mmm.", "..m.."); stars(scr, r0, W, 7, 7, 40)
    bitmap(scr, r0, c, 1, ("...w...", "..wcw..", "..wbw..", ".wwbww.", "wwrwrww", "w..o..w"), P); half(scr, r0, c + 3, 0, 0x60FFFF)
    bitmap(scr, r0, 2, 0, foe, P); bitmap(scr, r0, W - 7, 0, foe, P); half(scr, r0, 1, 6, P["o"]); half(scr, r0, 4, 5, 0xFF6060); half(scr, r0, W - 5, 5, 0xFF6060)

# ---- ASCII: a logo of keyboard characters
def ascii_logo(scr, r0, W):
    for k, (line, col) in enumerate(((" _____   ____   _____   _____", 0xFFFFFF), ("/_   _\\ / _  \\ /_   _\\ /  __/", 0xB8D8FF), ("  | |  / /_\\  \\  | |  /  __/", 0x60A8F0), ("  |_|  \\_/ \\__/  |_|  \\____/", 0x2878D0))):
        scr.text((W - 29) // 2, r0 + k, line, col)
def ascii_head(scr, y, W, text):
    scr.text(1, y, "--[ ", 0x4090E0); scr.text(5, y, text, 0xFFFFFF); scr.text(5 + len(text), y, " ]" + "-" * (W - 8 - len(text)), 0x4090E0)
def ascii_foot(scr, r0, W):
    for k, (line, col) in enumerate((("    __/\\__      .    __/\\__", 0x4090E0), (" __/      \\____/\\__/      \\_", 0x4090E0), ("/   .  '      .   '   .    '", 0x505860), ("-=[ TATE menus ]=------------", 0xA0A8B0))):
        scr.text((W - 29) // 2, r0 + k * .85, line, col)

# ---- NFO: grey shade blocks that dissolve, red accents
def nfo_logo(scr, r0, W):
    c0 = mid(W); L = letters()
    for x, y in L: shade(scr, c0 + x + 1, r0 + (y + 2) / 2, c0 + x + 2, r0 + (y + 3) / 2, 0x901010, 2)
    for x, y in L:
        a = r0 + (y + 1) / 2; scr.box(c0 + x, a, c0 + x + 1, a + .5, 0x000000)
        shade(scr, c0 + x, a, c0 + x + 1, a + .5, (0xFFFFFF, 0xE0E0E0, 0xC8C8C8, 0xB0B0B0, 0x989898, 0x888888)[y], (4, 4, 4, 3, 2, 2)[y])
    for k in range(3): shade(scr, k, r0 + .5, k + 1, r0 + 3.5, 0x888888, 3 - k); shade(scr, W - 1 - k, r0 + .5, W - k, r0 + 3.5, 0x888888, 3 - k)
def nfo_head(scr, y, W, text):
    for k in range(3): shade(scr, 1 + k, y + .08, 2 + k, y + .92, 0xA0A0A0, k + 1)
    b = len(text) + 6; n = W - 1 - b; scr.box(4, y + .08, b, y + .92, 0xA0A0A0); scr.text(5, y, text, 0x000000)
    for k in range(n): shade(scr, b + k, y + .08, b + k + 1, y + .92, 0xA0A0A0 if k < n * .7 else 0xA01818, max(1, 3 - k * 3 // n))
def nfo_foot(scr, r0, W):
    for x in range(W):
        d = abs(x + .5 - W / 2) / (W / 2); h = max(1, int(7 * d * d + .5))
        for k in range(h): y = r0 + (6 - k) / 2; shade(scr, x, y, x + 1, y + .5, 0xC02020 if k == h - 1 else 0x909090, max(1, min(4, h - k)))
    scr.text((W - 10) // 2, r0 + 2, "TATE menus", 0xC0C0C0)

# ---- Phosphor: a one-colour green terminal with falling code
def phosphor_logo(scr, r0, W):
    rain(scr, r0, W, 4, 5); outlined(scr, r0, mid(W), 1, letters(), 0x000800, lambda x, y: (0xD0FFD8, 0x80FF98, 0x40FF60, 0x28D048, 0x189830, 0x107020)[y])
def phosphor_head(scr, y, W, text):
    scr.text(1, y, "> " + text, 0xA0FFB0); x0, y0 = scr.cell(len(text) + 4, y + .5); scr.fill(x0, y0, scr.cell(W - 1, y)[0], y0 + scr.sy, 0x188030)
def phosphor_foot(scr, r0, W): rain(scr, r0, W, 3, 77)

def _style(strip, rim, edge, draw, face, **colours):
    return {"strip": strip, "rim": rim, "edge": edge, "logo": draw[0], "head": draw[1], "foot": draw[2],
            "face": dict({"go": 0x2050C0, "on": 0x008800, "off": 0x606060, "lit": 0xFFFF55}, **face), "colours": colours}

STYLES = {
    "Slime": _style((0x021802, 0x063006, 0x0A480A, 0x106010, 0x187818, 0x209020, 0x28A028, 0x209020), 0x90FF40,
                    ((0x90FF40, 0x208018, 0x0A3008), (0x40A020, 0x105010, 0x062006)), (slime_logo, slime_head, slime_foot),
                    dict(go=0x702090, on=0x207818), SEL=0x70FF30, HEAD=0x90FF40, RULE=0x207010, DOTS=0x305828),
    "Graffiti": _style((0x300838, 0x501058, 0x781878, 0xA02088, 0xC83080, 0xE85060, 0xF87840, 0xE85060), 0xFFE040,
                       ((0xFF60C0, 0xA02088, 0x400840), (0xFF9030, 0xA04010, 0x401808)), (graffiti_logo, graffiti_head, graffiti_foot),
                       dict(go=0x7030C0, on=0x008878, lit=0xFFE040), SEL=0xFF60C0, HEAD=0xFFB020, RULE=0x803070, KEYS=0xFF60C0, DOTS=0x604060),
    "Chrome": _style((0x180030, 0x300048, 0x500060, 0x780870, 0xA01878, 0xC83070, 0xF06050, 0xC83070), 0xFFB040,
                     ((0x60E0FF, 0x3060C0, 0x101850), (0xFF50D0, 0x901080, 0x300438)), (chrome_logo, chrome_head, chrome_foot),
                     dict(go=0x4040C0, on=0x008890, lit=0xFFD860), SEL=0xFF70E0, HEAD=0x60E0FF, RULE=0xA02090, KEYS=0xFF70E0, DOTS=0x583870),
    "Skyline": _style((0x081028, 0x0C1838, 0x142448, 0x1C3060, 0x284078, 0x385490, 0x4868A8, 0x385490), 0xFFD860, None,
                      (skyline_logo, skyline_head, skyline_foot), dict(go=0x385098, on=0x187848, lit=0xFFFFFF),
                      SEL=0xFFD860, HEAD=0xFFD860, RULE=0x405088, DOTS=0x485070),
    "Shooter": _style((0x200400, 0x380800, 0x581000, 0x801800, 0xA82800, 0xD04000, 0xF06010, 0xD04000), 0xFFC040, None,
                      (shooter_logo, shooter_head, shooter_foot), dict(go=0x2060B0, on=0x188030, lit=0xFFFFFF),
                      SEL=0xFF9030, HEAD=0xFF9030, SUM=0x60D0FF, RULE=0x803010, DOTS=0x505050),
    "ASCII": _style((0x0055AA,) * 8, 0xFFFFFF, None, (ascii_logo, ascii_head, ascii_foot), dict(go=0x0055AA, on=0x0078C8, off=0x505860, lit=0xFFFFFF),
                    SEL=0xFF8800, HEAD=0xFFFFFF, SUM=0xFF8800, RULE=0x0055AA, KEYS=0xFF8800, DOTS=0x505860),
    "NFO": _style((0x181818, 0x282828, 0x383838, 0x484848, 0x585858, 0x686868, 0x787878, 0x686868), 0xE02020,
                  ((0xA0A0A0, 0x585858, 0x282828), (0x707070, 0x383838, 0x181818)), (nfo_logo, nfo_head, nfo_foot),
                  dict(go=0x686868, on=0xA81818, off=0x404040, lit=0xFF5050), SEL=0xD8D8D8, HEAD=0xFFFFFF, SUM=0xFF5050, RULE=0x606060,
                  KEYS=0xFF5050, DOTS=0x585858, INST=0xFFFFFF),
    "Phosphor": _style((0x021004, 0x041C08, 0x06280C, 0x083410, 0x0A4014, 0x0C4C18, 0x0E581C, 0x0C4C18), 0x40FF60, None,
                       (phosphor_logo, phosphor_head, phosphor_foot), dict(go=0x0C5818, on=0x189030, off=0x103818, lit=0xC0FFC8),
                       FG=0x40FF60, DIM=0x20A038, SEL=0x40FF60, HEAD=0xA0FFB0, RULE=0x188030, WHITE=0xA0FFB0, YEL=0xD0FFD8, HELP=0x30C848,
                       HINT=0x28B040, DOTS=0x186828, INST=0x40FF60, TICK=0x189030, BTN=0x0C5818),
}
