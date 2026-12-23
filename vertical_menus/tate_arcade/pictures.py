"""Game details and preview pictures.

The setup script writes the details, by title, to games.json; the last one is the name of the game's picture.
fetch_pictures.py makes games.zip, which holds the pictures by that name. A game without one there can get one that
camera.py takes: it is in games.zip as OWN and the title. An empty name in games.json means it can't. A picture is a palette (a count, then three bytes
a color) followed by 120x160 pixels, one byte each, column by column.
"""
import json
import os
import zipfile
import zlib

WIDTH, HEIGHT = 120, 160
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


class Pictures:
    def __init__(self, folder, wanted=True):
        self.folder = folder
        self.wanted = wanted
        self.zip = self.stamp = None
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
        return bool(self.zip) and name in self.zip.NameToInfo

    def load(self, name):
        """(palette, columns), or None without that picture or when it is damaged. The palette is a list of 0xRRGGBB colors."""
        if not self.has(name):
            return None
        data = read_picture(self.zip, name)
        if not data:
            return None
        end = 1 + data[0] * 3
        palette = [int.from_bytes(data[i:i + 3], "big") for i in range(1, end, 3)]
        return palette, [data[i:i + HEIGHT] for i in range(end, end + WIDTH * HEIGHT, HEIGHT)]
