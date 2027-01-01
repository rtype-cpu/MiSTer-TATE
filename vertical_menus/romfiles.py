"""What an MRA loads and whether it is on this MiSTer: ROM zips, the ROMs inside them, CHDs and other files. For Install ("Only games
with ROMs", vm.py keeps the answers) and for TATE Arcade's attract mode, which asks about one game at a time."""
import os
import re
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.environ.get("VM_ROOT") or "/media/fat"
ZIPS = [os.path.join(ROOT, *p) for p in (("games", "mame"), ("games", "hbmame"), ("_Arcade", "mame"), ("_Arcade", "hbmame"))]
# the other places the MiSTer looks for games/mame (USB, network share): searched as well when they are there (zip_dirs)
AWAY = [os.path.join(b, p, z) for b in [os.path.join(os.path.dirname(ROOT), f"usb{n}") for n in range(6)] + [os.path.join(ROOT, "cifs")]
        for p in ("games", "") for z in ("mame", "hbmame")]
OPTIONAL = {"jtbeta.zip"}      # jotego's beta key: only needed by beta cores, released cores run without it

def zip_dirs():
    """every place the MiSTer reads arcade ROM zips from: the SD card, and USB drives and the network share that are there"""
    return ZIPS + [d for d in AWAY if os.path.isdir(d)]

def zip_list(p):
    """(crcs, lower-case names) of a zip's entries, None if unreadable"""
    try:
        with zipfile.ZipFile(p) as z: inf = z.infolist()
    except Exception: return None
    return [i.CRC for i in inf], [i.filename.lower() for i in inf]

def parsed(mra):
    """an MRA's XML, None if Python can't read it. A comment that XML doesn't allow is no reason: the MiSTer's own reader takes it"""
    try: return ET.fromstring(mra)
    except Exception: text = mra if isinstance(mra, str) else mra.decode("utf-8", "replace")
    try: return ET.fromstring(re.sub(r"<!--.*?-->|<\?xml.*?\?>", "", text, flags=re.S).lstrip("\ufeff"))
    except Exception: return None

def needs(mra):
    """what an MRA (its bytes or text) loads: {"files": [path under ROOT], "roms": [[zips, [[name, crc], ...]], ...]}, or None if
    Python can't parse it (the MiSTer's own reader is more lenient, so such a game is kept)"""
    root = parsed(mra)
    if root is None: return None
    need = {"files": [os.path.join(f.get("root", "games"), f.get("path", "")) for f in root.iter("file")], "roms": []}
    for rom in root.iter("rom"):
        zips = [z for z in (rom.get("zip") or "").split("|") if z]
        if not zips or all(z.lower() in OPTIONAL or z.lower().startswith("/sound/") for z in zips): continue      # /sound/: samples (Carnival, Journey, Pulsar), the game plays without them
        need["roms"].append([zips, [[pt.get("name"), pt.get("crc") or ""] for pt in rom.iter("part") if pt.get("name") and not pt.get("zip")]])
    return need

def zip_sets(p):
    l = zip_list(p); return l and (set(l[0]), set(l[1]))

def problem(need, dirs, listed=zip_sets, there=os.path.isfile):
    """None when everything needs() found is on this MiSTer, else what is missing (first problem found). dirs: the folders with zips;
    listed(path): zip_list of a zip as sets, None if unreadable; there(path): is this zip here"""
    if need is None: return None
    for f in need["files"]:
        if not os.path.isfile(os.path.join(ROOT, f)): return "missing " + f
    for zips, parts in need["roms"]:
        lists = []
        for z in zips:
            cands = [os.path.join(ROOT, "games", z.lstrip("/"))] if "/" in z else [os.path.join(d, z) for d in dirs]
            p = next((c for c in cands if there(c)), None)
            if p:
                zl = listed(p)
                if zl is None: return "unreadable zip " + os.path.relpath(p, ROOT)
                lists.append(zl)
        if not lists: return "no zip " + " or ".join(zips)
        crcs = lists[0][0] if len(lists) == 1 else set().union(*(l[0] for l in lists))
        names = lists[0][1] if len(lists) == 1 else set().union(*(l[1] for l in lists))
        for n, c in parts:
            try: ok = int(c, 16) in crcs if c else n.lower() in names
            except ValueError: ok = n.lower() in names
            if not ok: return f"missing {n}" + (f" (crc {c})" if c else "") + " in " + "|".join(zips)
    return None

def can_start(mra, dirs):
    """False when MiSTer can't put the game's main ROM (index 0) together. As MiSTer does it: a part is found by its crc or else by its
    name, one ROM is enough where an MRA has several for other versions of the zips, and one without an md5 starts with parts missing: then
    it can't only when none is there. In doubt it can"""
    try: roms = [r for r in ET.fromstring(mra).iter("rom") if (r.get("index") or "0").strip() == "0"]
    except Exception: return True
    zips = {}
    def has(z, name, crc):
        if z not in zips:
            cands = [os.path.join(p, z.lstrip("/")) for p in [os.path.join(ROOT, "games")] + [os.path.dirname(d) for d in dirs]] if "/" in z else [os.path.join(d, z) for d in dirs]
            zips[z] = [l for l in map(zip_sets, filter(os.path.isfile, cands)) if l]
        try: code = int(crc or "0", 16)
        except ValueError: code = 0
        return any(code and code in crcs or name.lower() in names for crcs, names in zips[z])
    def enough(rom):
        there = [any(has(z, p.get("name"), p.get("crc")) for z in (p.get("zip") or rom.get("zip") or "").split("|") if z) for p in rom.iter("part") if p.get("name")]
        return all(there) or (rom.get("md5") or "none").lower() == "none" and any(there)
    return not roms or any(map(enough, roms))
