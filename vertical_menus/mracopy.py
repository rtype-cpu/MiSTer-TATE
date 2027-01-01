"""How a TATE menu's copy of an MRA differs from the MRA it is made from. Install writes the copies into the menu folders; without
those folders TATE Arcade makes each one when its game starts (tate_arcade/copies.py). Both use make()."""
import re

# ---------------------------------------------------------------- reading and changing an MRA's text
_XC = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
_NOCOM = {}
def nocom(text):
    """the MRA text with every XML comment blanked out, same length: a match in it has the same position in the real text. Some official
    MRAs quote an old <switches default=...> line in a comment before the real one (Thunder Dragon 2 [MD])"""
    if "<!--" not in text: return text
    r = _NOCOM.get(text)
    if r is None:
        if len(_NOCOM) > 256: _NOCOM.clear()
        r = _NOCOM[text] = _XC.sub(lambda m: re.sub(r"[^\r\n]", " ", m.group()), text)
    return r

def sub1(rx, new, text, flags=0):
    """re.subn(count=1) that never matches inside an XML comment. new: plain text, or a function of the match (whose groups have comments blanked)"""
    m = re.search(rx, nocom(text), flags)
    return (text[:m.start()] + (new(m) if callable(new) else new) + text[m.end():], 1) if m else (text, 0)

def mra_tag(text, tag):
    x = re.search(rf"<{tag}>(.*?)</{tag}>", nocom(text), re.S); return x.group(1).strip() if x else ""

# ---------------------------------------------------------------- the buttons
# an author's MRA whose pad buttons are in the wrong order, or whose Start or Coin has a name of its own that Start adds a coin doesn't know:
# {setname: (names it has, names the copy gets, default)}; our copies only, and only while the author's line is still that one
BUTTONS = {s: ("Fire,-,Start 1P,-,Coin", "Fire,Start 1P,Coin,Pause,Start 2P", "A,Start,Select,L,R") for s in ("megaforc", "megaforcu")}
BUTTONS["speedrace"] = ("Gas,Champion,Next play,Coin", "Gas,Champion,Start,Coin", "A,B,Start,Select")
BUTTONS.update({s: ("Players / Speed Up,Start,-,Coin 50 Pts,Coin 25 Pts,Pause", "Players / Speed Up,Start,-,Coin,Coin 25 Pts,Pause", "A,Start,Select,R,L") for s in ("cocoloco", "cocolocoa")})
BUTTONS["cocolocob"] = ("Speed Up,Start 1P,Start 2P,Coin 50 Pts,Coin 25 Pts,Pause", "Speed Up,Start 1P,Start 2P,Coin,Coin 25 Pts,Pause", "A,Start,X,Select,R,L")
BUTTONS["merlinmm"] = ("Start,Coin 10p,Coin 20p,Coin 50p,Coin 100p,Service,Pause", "Start,Coin,Coin 20p,Coin 50p,Coin 100p,Service,Pause", "Start,Select,R,Y,X,L")
BUTTONS["galgame"] = tuple("Torpedo,Thrust,Hyperspace,1 Player,2 Players,%s,Coin 25c,Pause,Gravity Switch,Sun Switch,Speed Switch" % c for c in ("Coin 10c", "Coin")) + ("A,B,X,Start,Y,Select,R,L",)
BUTTONS.update({s: tuple("Start 1P,Start 2P,%s,Right Coin,Aux Coin,Self Test,Pause" % c for c in ("Left Coin", "Coin")) + ("Start,R,Select,X,Y,,L",) for s in ("quantum", "quantum1", "quantump")})
def fix_buttons(text, setname):
    b = BUTTONS.get(setname)
    if not b: return text
    return sub1(r'<buttons\b[^>]*\bnames="' + re.escape(b[0]) + r'"[^>]*>', f'<buttons default="{b[2]}" names="{b[1]}">', text)[0]

# "Fix game buttons": which of the player's buttons an input starts on comes from the core's or the MRA's default list, and most lists put
# Coin on R, Pause and Service on buttons the player needs, or the main button on B or Y. A menu copy gets a list by game_buttons's rules
# instead. The words in that list stand for the buttons the player set up in the MiSTer's main menu, and a map the player saved for the
# game still comes first.
# The inputs of the cores whose MRAs have no such list, in the order the core reads them: core: (inputs, defaults); no defaults: the inputs' names
CORE_BUTTONS = {
    "pacman": ("Fire,Start 1P,Start 2P,Coin,Cheat,Pause", "A,Start,Select,R,L,X"),
    "galaxian": ("Fire,Start 1P,Start 2P,Coin,Test,Pause", "A,Start,Select,R,L,C"),
    "phoenix": ("Fire,Barrier,Start 1P,Start 2P,Coin,Pause", "A,B,Start,Select,R,C"),
    "pleiads": ("Fire,Barrier,Start 1P,Start 2P,Coin", "A,B,Start,Select,R"),
    "donkeykong": ("Jump,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "galaga": ("Fire,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "bagman": ("Fire 1,Fire 2,Start 1P,Start 2P,Coin,Pause", "A,B,Start,Select,R,L"),
    "arkanoid": ("Fire,Fast,Start P1,Coin,Start P2,Pause", "A,B,Start,R,Select,L"),
    "centipede": ("Fire,Start 1P,Start 2P,Coin,Pause", ""),
    "Vastar": ("Button 1,Button 2,Button 3,Button 4,Coin,Start 1P,Start 2P,Pause", ""),
    "Kyugo": ("Fire,Fire2,Start P1,Start P2,Coin,Pause", "A,B,Start,R,Select,L"),
    "xevious": ("Fire,Bomb,Start 1P,Start 2P,Coin,Pause", "A,B,Start,Select,R,L"),
    "crazykong": ("Jump,Start 1P,Start 2p,Coin", "A,Start,Select,R"),
    "gaplus": ("Fire,Start 1P,Start 2P,Coin,Pause", ""),
    "pengo": ("Kick,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "timepilot": ("Fire,Start P1,Coin,Start P2,Pause", "B,Start,R,Select,L"),
    "burningrubber": ("Fire,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R"),
    "bombjack": ("Jump,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "digdug": ("Pump,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "pooyan": ("Fire,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "SlapFight": ("Fire,Weapon Select,Start 1P,Start 2P,Coin,Pause", ""),
    "traverseusa": ("Gas,Brake,Start 1P,Start 2P,Coin", "A,B,Start,Select,R"),
    "burgertime": ("Fire,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "Performan": ("Button 1,Button 2,Start 1P,Start 2P,Coin,Pause", ""),
    "superbreakout": ("Serve,Start 1P,Start 2P,Coin", "A,Start,Select,R"),
    "ataritetris": ("Rotate,Start 1P,Start 2P,Coin,Pause", "A,Start,Select,R,L"),
    "exerion": ("Fire,Fast Fire,Start 1P,Start 2P,Coin,Pause", ""),
    "naughtyboy": ("Fire,Start 1P,Start 2P,Coin,Pause", "A,B,Start,Select,R,C"),
    "SpaceFirebird": ("Fire 1,Fire 2,Start 1P,Start 2P,Coin", ""),
    "mcr1": ("Fire A,Fire B,Fire C,Fire D,Fire E,Fire F,Start 1P,Start 2P,Coin,Pause", "A,B,X,Y,,,Start,Select,R,L"),
    "Tank": ("R_FWD,R_REV,L_FWD,L_REV,Fire,Start,Coin", ""),
    "crazyballoon": ("Start 1P,Start 2P,Coin", "Start,Select,R"),
    "druaga": ("Trig1,Trig2,Start 1P,Start 2P,Coin", ""),
    "PsikyoSH2": ("B1,B2,B3,Start,Coin,Test,Service", ""),
    "astrocade": ("Fire 1,Fire 2,Start 1P,Start 2P,Coin,Pause", ""),
    "JunoFirst": ("Fire,Warp,Start 1P,Start 2P,Coin,Pause", "B,A,Select,Start,R,L"),      # as wired: the core's own names are in another order
    "Tutankham": ("Fire Left,Fire Right,Flash Bomb,Coin,Start 1P,Start 2P,Pause", "B,A,X,Select,Start,R,L"),
    "joust2": ("Flap,Transform(Start),Coin,Pause", "A,Start,Select,R,L,X"),
    "BluePrint": ("Button 1,Button 2,Button 3,Button 4,Coin,Start 1P,Start 2P,Pause,Button 5,Button 6,Rack Test", "A,B,X,Y,Select,Start,R,L"),
    "Leland": ("Gas,Nitro,Menu Enter,Coin,Start", ""),
    "Kaneko16": ("Shot,Bomb,Start,Coin,Pause,Service Coin", ""),
    "Battlantis": ("Fire,Coin,Start,Start 2", ""),
    "SKNS": ("B1,B2,Start,Coin,Service", ""),
    "Daikaiju": ("Fire,Secondary,Start 1,Start 2,Coin 1,Coin 2,Service Mode,Pause", ""),
}
CORE_NAMED = {k.lower(): v for k, v in CORE_BUTTONS.items()}
COIN_NAMES = {"coin", "coin1", "coin1p", "coina", "coinl", "coinleft"}      # as written in the lists, without spaces and brackets
START_NAMES = {"start", "start1", "start1p", "startp1", "p1start", "p1starta", "1pstart"}
OPERATOR = re.compile(r"pause|core credits|service|^(rack |do |select |self )?tests?\b|^advance$|^auto up$|(high score|hs|memory) reset|^key out$|cheat|kill player|(fast|slow) scroll|^tilt$|^slam$|^ss$|save ?states?|save/load", re.I)
NOT_PLAY = re.compile(r"(?<!can/)(?<!ball )start|coin|credit|\bplayer\b|^p\d$|^unused$", re.I)      # with OPERATOR: the inputs that aren't pressed in play
FACE = ["A", "B", "X", "Y"]; SHOULDER = ["R", "L", "R2", "L2", "R3", "L3"]
DIAMOND = {"up": "X", "down": "B", "bottom": "B", "left": "Y", "right": "A"}      # where the four buttons are on a pad
AIM = {"up": "X", "down": "B", "bottom": "B", "left": "L", "right": "R"}      # the same with the fire button on A
TURN = {"left": "L", "ccw": "L", "right": "R", "cw": "R"}
PAD = {"a": "A", "jump": "A", "b": "B", "x": "X", "c": "X", "y": "Y", "d": "Y", "r": "R", "rt": "R", "coin": "R", "l": "L", "lt": "L", "l2": "L2", "r2": "R2",
       "l3": "L3", "r3": "R3", "select": "Select", "mode": "Select", "game select": "Select", "start 2p": "Select",
       "start": "Start", "run": "Start", "pause": "Start", "start 1p": "Start"}      # the words the MiSTer knows in a default list, and their button
def pad_button(word):
    """the button a word of a default list stands for ("" = none), by the MiSTer's own rules"""
    w = word.split("|")[0].split("(")[0].strip().lower(); f = re.match(r"(?:fire|button)(.*)", w)
    if f: return "A" if not f.group(1) else next((b for n, b in zip("1234", "ABXY") if n in f.group(1)), "")
    return PAD.get(w, "")

def by_side(inputs, sides):
    """the inputs that differ only in their last word, a side: [{side: place in the list}]"""
    sets = {}
    for i, n in enumerate(inputs):
        w = n.split("(")[0].lower().split()
        if w and w[-1] in sides: sets.setdefault(" ".join(w[:-1]), {})[w[-1]] = i
    return list(sets.values())

def game_buttons(text, main=None, keep=False):
    """the MRA text with these default buttons; the text itself when it has them already, or when its inputs aren't known:
    Coin on Select, Start on Start. Pause, Service, Test, Tilt, cheats and save states: no button. The first game button on A, the others
    after it. A game button that has none gets a free one. main: the name of the main input where it isn't the first one; keep: the game
    buttons keep their places"""
    tag = re.search(r"<buttons\b[^>]*>", nocom(text)); own = tag.group() if tag else ""
    def attr(k):
        m = re.search(rf"\b{k}\s*=\s*(\"[^\"]*\"|'[^']*')", own); return m.group(1)[1:-1] if m else ""
    core = re.sub(r"^(RT|Arcade)-|(-[A-Za-z]*Flip|-Shade)$", "", mra_tag(text, "rbf")); known = CORE_NAMED.get(core.lower())
    names, words = attr("names") or (known or ("", ""))[0], attr("default")
    if not names or (not words and not known): return text
    inputs = [n.strip() for n in names.split(",") if n.strip() != "-"]       # "-" has no place in the default list
    words = words or known[1]; words = [w.strip() for w in words.split(",")] if words else []
    words += inputs[len(words):]; was = list(words)       # an input after the end of the list goes by its own name
    play = [i for i, n in enumerate(inputs) if n and not OPERATOR.search(n) and not NOT_PLAY.search(n)]
    play.sort(key=lambda i: inputs[i] != main)      # where the first game input isn't the main one
    on = lambda i: pad_button(words[i])
    def free(order): used = {pad_button(w) for w in words}; return next((b for b in order if b not in used), "-")
    def put(i, want):
        """input i on this button; one that was there moves to a free button"""
        old = on(i)
        if old != want: words[i] = want
        for j in range(len(words)):
            if j != i and on(j) == want: words[j] = "-"; words[j] = free(FACE + SHOULDER if j in play else [old] * (old in SHOULDER) + SHOULDER)
    for i, n in enumerate(inputs):
        if OPERATOR.search(n) and on(i): words[i] = "-"
    for want, called in (("Select", COIN_NAMES), ("Start", START_NAMES)):
        at = [i for i, n in enumerate(inputs) if re.sub(r"[\s()]", "", n).lower() in called]
        if at: put(next((i for i in at if on(i) == want), at[0]), want)      # named twice: the one that is right already
    if play and not keep:
        ways = [s for s in by_side(inputs, DIAMOND) if len(s) == 4]; aims = {i for s in ways for i in s.values()}      # one button per direction
        fire = [i for i in play if i not in aims]; face = [i for i in fire if on(i) in FACE or i == fire[0]]
        if ways and fire[:1] == play[:1] and on(fire[0]) != "A":
            put(fire[0], "A")
            for k, i in ways[0].items(): put(i, AIM[k])
        elif fire and on(fire[0]) in ["", *FACE[1:]]:
            for i in face: words[i] = "-"
            for i, b in zip(face, FACE): put(i, b)
        elif len(play) == 1: put(play[0], "A")
        for sides, count in ((DIAMOND, 4), (TURN, 2)):
            for s in by_side(inputs, sides):
                if len(s) == count and not all(on(i) for i in s.values()) and not any(on(j) == sides[k] for k in s for j in play if j not in s.values()):
                    for k, i in s.items(): put(i, sides[k])
        for i in play:
            if not on(i): words[i] = free(FACE + SHOULDER)
    if words == was: return text
    new = ",".join(words)
    if attr("default"): tag_new = re.sub(r"\bdefault\s*=\s*(\"[^\"]*\"|'[^']*')", lambda m: f'default="{new}"', own, count=1)
    elif own: tag_new = re.sub(r"^<buttons\b", lambda m: f'<buttons default="{new}"', own)
    else: return sub1(r"\s*</misterromdescription>", lambda m: f'\n\t<buttons default="{new}"></buttons>\n</misterromdescription>', text)[0]
    return text[:tag.start()] + tag_new + text[tag.end():]

def edit_mra(text, setname=None, dip_default=None, rbf=None, switches=None):
    """the MRA text with these values, or None when it has no place for one. switches: a proven <switches> block, for an MRA without one"""
    if rbf:     # the MRA names the wrong core (meathax's _Meatcores Meta Fox / Arbalester say jtarblst)
        text, n = sub1(r"<rbf>.*?</rbf>", f"<rbf>{rbf}</rbf>", text, re.S)
        if not n: return None
    if setname:
        text, n = sub1(r"<setname>.*?</setname>", f"<setname>{setname}</setname>", text, re.S)
        if not n: text, n = sub1(r"</name>", f"</name>\n\t<setname>{setname}</setname>", text)
    if dip_default and switches and not re.search(r'<switches\b[^>]*\bdefault="', nocom(text)):
        # the MRA has no usable switches (empty <switches></switches> or none): put in the proven block first
        text, n = sub1(r"<switches\b[^>]*/>|<switches\b[^>]*>.*?</switches>", switches, text, re.S)
        if not n:
            m = re.search(r"</misterromdescription>", nocom(text)); n = bool(m)
            if m:
                a = text[:m.start()]; ws = a[len(a.rstrip()):]; text = a + switches + ws + text[m.start():]
        if not n: return None
    if dip_default:
        text, n = sub1(r'(<switches\b[^>]*\bdefault=")[^"]*"', lambda m: m.group(1) + dip_default + '"', text)
        if not n: return None
    return text

def flip_tag(text, bits):
    """the text with the core options that turn the picture ("lo-hi=v", joined with +) for TATE Arcade's MiSTer_kiosk, which sets them in place
    of a .CFG file. At the start: only the first 64 KB are searched"""
    return sub1(r"<misterromdescription\b[^>]*>", lambda m: f"{m.group()}<kiosk_flip>{bits}</kiosk_flip>", text)[0]

_BUTTONED = [None, ""]      # the last MRA's text with its buttons done, the slow part: its other edits are tried one by one on it
def make(text, pad=None, buttons=None, **edits):
    """the copy: the MRA text with every change its game needs, or None. pad: fix_buttons's set name; buttons: game_buttons's (main, keep);
    edits: edit_mra's"""
    if pad or buttons:
        key = (text, pad, tuple(buttons or ()))
        if _BUTTONED[0] != key:
            if pad: text = fix_buttons(text, pad)
            if buttons: text = game_buttons(text, *buttons)
            _BUTTONED[:] = key, text
        text = _BUTTONED[1]
    return edit_mra(text, **edits)
