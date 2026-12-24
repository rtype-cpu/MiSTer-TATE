"""Game details and preview pictures.

The setup script writes the details, by title, to games.json; the last one is the name of the game's picture.
fetch_pictures.py makes games.zip, which holds the pictures by that name. A game without one there can get one that
camera.py takes: it is in games.zip as OWN and the title. An empty name in games.json means it can't. A picture is a palette (a count, then three bytes
a color) followed by its pixels, one byte each, column by column. A CRT has
one size. On HDMI they are larger, and two layouts have sizes of their own.
"""
import configparser
import json
import operator
import os
import zipfile
import zlib

CRT, HDMI = (120, 160), (192, 256)
HDMI_LARGE = {"showcase": (288, 384), "closeup": (360, 480)}       # by layout
SETTINGS = "menu.ini"
DETAILS = "games.json"
PICTURES = "games.zip"
OWN = "own/"
NO_DETAILS = ("", "", "", "", None)


def open_pictures(folder):
    """games.zip, or None when there is none that fits. One with a games.json in it names its pictures another way."""
    try:
        packed = zipfile.ZipFile(os.path.join(folder, PICTURES))
    except (OSError, zipfile.BadZipFile):
        return None
    return None if DETAILS in packed.NameToInfo else packed


def read_picture(packed, name):
    """One picture's data, or None when it is damaged."""
    try:
        return packed.read(name)
    except (OSError, EOFError, zipfile.BadZipFile, zlib.error):
        return None


def wanted_size(folder):
    """The size for the screen and the layout in menu.ini."""
    settings = configparser.ConfigParser(interpolation=None)
    settings.read(os.path.join(folder, SETTINGS))
    if settings.get("menu", "screen", fallback="crt") != "hdmi":
        return CRT
    return HDMI_LARGE.get(settings.get("menu", "layout", fallback=""), HDMI)


def size_of(length):
    """The size of a picture whose data is this long, or None."""
    for width, height in (CRT, HDMI, *HDMI_LARGE.values()):
        if 0 < length - 1 - width * height <= 255 * 3:
            return width, height
    return None


class Pictures:
    def __init__(self, folder, wanted=True):
        self.folder = folder
        self.wanted = wanted
        self.zip = self.stamp = None
        self.latest = None, None        # what load was asked for last, and its answer
        self.renew()

    def renew(self):
        """Opens games.zip when it is new. Returns True when it did: there is more to show."""
        if not self.wanted:
            return False
        try:
            found = os.stat(os.path.join(self.folder, PICTURES))
            stamp = found.st_mtime, found.st_size
        except OSError:
            stamp = None
        if stamp == self.stamp:
            return False
        self.stamp = stamp
        self.latest = None, None
        if self.zip:
            self.zip.close()
        self.zip = open_pictures(self.folder)
        return True

    def details(self):
        """{title: (year, maker, players, type, picture name)}"""
        try:
            with open(os.path.join(self.folder, DETAILS), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def has(self, name):
        """There is a picture by that name, in the size for this screen."""
        info = self.zip and self.zip.NameToInfo.get(name)
        return bool(info) and size_of(info.file_size) == wanted_size(self.folder)

    def load(self, *wanted):
        """(palette, pixels) of a picture by name, width and height, or None without that picture or when it is damaged. The palette is
        a list of 0xRRGGBB colors. The latest picture stays in memory."""
        if wanted != self.latest[0]:
            self.latest = wanted, self._read(*wanted)
        return self.latest[1]

    def _read(self, name, width, height):
        if not self.zip or name not in self.zip.NameToInfo:
            return None
        data = read_picture(self.zip, name)
        size = size_of(len(data)) if data else None
        if not size:
            return None
        end = 1 + data[0] * 3
        palette = [int.from_bytes(data[i:i + 3], "big") for i in range(1, end, 3)]
        return palette, data[end:] if size == (width, height) else scaled(data[end:], *size, width, height)


def scaled(pixels, width, height, new_width, new_height):
    """The nearest pixels: for pictures of another size until the ones for this screen and layout are here."""
    pick = operator.itemgetter(*[y * height // new_height for y in range(new_height)])
    starts = [x * width // new_width * height for x in range(new_width)]
    columns = {start: bytes(pick(pixels[start:start + height])) for start in dict.fromkeys(starts)}
    return b"".join([columns[start] for start in starts])
