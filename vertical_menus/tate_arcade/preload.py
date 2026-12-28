"""Reads what a game loads before its core starts, so that the wait is on the list's LOADING screen and not on a black one. The files
stay in Linux's memory, where MiSTer then finds them. Nothing here decides whether a game starts: what isn't found is left to MiSTer.
"""
import os
import struct
import time
import xml.etree.ElementTree as ET
import zipfile

import romfiles         # the setup script's, one folder up

PIECE = 256 * 1024
MOST = 160 * 1024 * 1024        # of about 490 MB that Linux has
LONGEST = 20                    # seconds: a slow network share isn't waited for
HEADER = 30


def core_of(mra, path):
    """The newest core with the name in the MRA, as MiSTer picks it."""
    name = ET.fromstring(mra).findtext("rbf", "").strip().lower()
    folder = os.path.join(os.path.dirname(path), "cores")
    while name and not os.path.isdir(folder):           # the entry may lie in a folder of the menu
        up = os.path.dirname(os.path.dirname(folder))
        if up == os.path.dirname(folder):
            return None
        folder = os.path.join(up, "cores")
    found = [file for file in os.listdir(folder) if name and file.lower().endswith(".rbf")
             and file.lower().startswith(tuple(start + name + end for start in ("", "arcade-") for end in "._"))]
    return os.path.join(folder, max(found)) if found else None


def parts_of(zips, wanted, folders):
    """[(file, start, length)] of the parts in the first copy of each zip, which is the one that MiSTer opens."""
    crcs = {int(crc, 16) for _, crc in wanted if crc}
    names = {name.lower() for name, _ in wanted}
    parts = []
    for name in zips:
        places = [os.path.join(romfiles.ROOT, "games", name.lstrip("/"))] if "/" in name else [os.path.join(folder, name) for folder in folders]
        path = next((place for place in places if os.path.isfile(place)), None)
        if not path:
            continue
        with zipfile.ZipFile(path) as packed:
            for info in packed.infolist():
                if info.CRC in crcs or os.path.basename(info.filename).lower() in names:
                    packed.fp.seek(info.header_offset + HEADER - 4)
                    head = HEADER + sum(struct.unpack("<HH", packed.fp.read(4)))
                    parts.append((path, info.header_offset, head + info.compress_size))
    return parts


def files_of(path):
    """What the MRA at path loads, the core first."""
    with open(path, "rb") as f:
        mra = f.read()
    parts = []
    core = core_of(mra, path)
    if core:
        parts.append((core, 0, os.path.getsize(core)))
    folders = romfiles.zip_dirs() + [os.path.dirname(path)]
    for zips, wanted in (romfiles.needs(mra) or {"roms": []})["roms"]:
        parts += parts_of(zips, wanted, folders)
    return list(dict.fromkeys(parts))


def preload(path, show=lambda share: None):
    """show is called with the share that is read, from 0 to 1. Returns how many bytes of ROMs the game has, packed."""
    roms = 0
    try:
        parts = files_of(path)
        total = min(MOST, sum(length for _, _, length in parts))
        roms = sum(length for name, _, length in parts if not name.lower().endswith(".rbf"))
        end, done = time.monotonic() + LONGEST, 0
        show(0)
        for name, start, length in parts:
            with open(name, "rb", buffering=0) as f:
                f.seek(start)
                while length > 0:
                    size = len(f.read(min(PIECE, length)))
                    done, length = done + size, length - size
                    if not size:
                        break
                    if done >= MOST or time.monotonic() > end:
                        return roms
                    show(min(1, done / total))
        show(1)
    except Exception as error:      # whatever is wrong with one game: MiSTer starts it as before, or says why not
        print("Could not read %s ahead: %r" % (path, error), flush=True)
    return roms
