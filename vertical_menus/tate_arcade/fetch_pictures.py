"""Makes games.zip, the preview pictures: downloads each picture that games.json names, shrinks it and packs them all.

Install starts this in the background and so does every power-on. It ends at once when nothing is missing. Pictures are
downloaded to /tmp and written to storage in one go at the end, or when this program is told to stop; the next run gets
the rest. Pictures that games.json no longer names are left out, except the ones camera.py took. Pictures made for the other
kind of screen (CRT or HDMI) are downloaded again and stay until the new ones are here.

camera.py starts this with a picture's name and its pixels, to add that one. It is written when the menu is on the screen.
"""
import array
import collections
import configparser
import ctypes
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.parse
import zipfile
import zlib

from pictures import DETAILS, OWN, PICTURES, open_pictures, read_picture, size_of, wanted_size

HERE = os.path.dirname(os.path.abspath(__file__))
WIDTH, HEIGHT = wanted_size(HERE)
# Most pictures are in the libretro-thumbnails project. A fixed version: names in the newest one can change.
COLLECTIONS = "https://raw.githubusercontent.com/libretro-thumbnails/"
SOURCE = os.environ.get("TATE_PICTURES_URL", COLLECTIONS + "MAME/98a416763471b2325914712aec42b9fe7cf5d37b/Named_Snaps/")
# Its other collections, for the games that MAME's has no picture of. Their pictures' names start with the collection's.
OTHERS = {"FBNeo_-_Arcade_Games": "701bce96b276cabee65970b57d8aa00926f692bc", "Atomiswave": "659628cc76bdd25c2c05ef604d922427814bea5c"}
TATE = "tate/"      # a picture in this project's own collection, whose address is in menu.ini
CERTIFICATES = "/etc/ssl/certs/cacert.pem"
CORE_NAME = "/tmp/CORENAME"
WORK, LOCK = "/tmp/tate_pictures", "/tmp/tate_pictures.lock"
BATCH, PARALLEL = 48, 8
WAITS = (5, 15, 30, 60, 120)        # seconds, after a batch that brought nothing
COLORS = 255
FEWER = bytes(value & 0xF8 for value in range(256))
ROUGHER = (0xF0F0F0, 0xE0E0E0, 0xC0C0C0, 0x808080, 0)


downloads = []       # every curl started


class Stopped(Exception):
    pass


def stop(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    raise Stopped


class Imlib:
    """Imlib2, the library MiSTer loads its wallpapers with."""
    def __init__(self):
        self.lib = ctypes.CDLL("libImlib2.so.1")
        for name in ("imlib_load_image_immediately_without_cache", "imlib_create_cropped_scaled_image",
                     "imlib_create_image_using_copied_data", "imlib_image_get_data_for_reading_only"):
            getattr(self.lib, name).restype = ctypes.c_void_p
        self.lib.imlib_context_set_image.argtypes = [ctypes.c_void_p]
        self.lib.imlib_set_cache_size(0)
        self.lib.imlib_context_set_anti_alias(1)

    def pixels(self, path):
        """The picture at the preview's size, row by row, as pictures come in memory. None: not a picture."""
        picture = self.lib.imlib_load_image_immediately_without_cache(os.fsencode(path))
        if not picture:
            return None
        self.lib.imlib_context_set_image(picture)
        width, height = self.lib.imlib_image_get_width(), self.lib.imlib_image_get_height()
        rows = HEIGHT if width * 10 <= height * 13 else WIDTH * 3 // 4      # a wide game keeps its shape
        small = self.lib.imlib_create_cropped_scaled_image(0, 0, width, height, WIDTH, rows)
        self.lib.imlib_free_image()
        if not small:
            return None
        self.lib.imlib_context_set_image(small)
        data = ctypes.string_at(self.lib.imlib_image_get_data_for_reading_only(), WIDTH * rows * 4)
        self.lib.imlib_free_image()
        above = (HEIGHT - rows) // 2
        return bytes(WIDTH * above * 4) + data + bytes(WIDTH * (HEIGHT - rows - above) * 4)

    def upright(self, width, height, pixels, clockwise):
        """The same from the pixels of a picture that lies on its side."""
        picture = self.lib.imlib_create_image_using_copied_data(width, height, pixels)
        if not picture:
            return None
        self.lib.imlib_context_set_image(picture)
        small = self.lib.imlib_create_cropped_scaled_image(0, 0, width, height, HEIGHT, WIDTH)
        self.lib.imlib_free_image()
        if not small:
            return None
        self.lib.imlib_context_set_image(small)
        self.lib.imlib_image_orientate(1 if clockwise else 3)
        data = ctypes.string_at(self.lib.imlib_image_get_data_for_reading_only(), WIDTH * HEIGHT * 4)
        self.lib.imlib_free_image()
        return data


def entry(pixels):
    """One picture as pictures.py reads it. pixels: four bytes each, blue first."""
    pixels = bytearray(pixels.translate(FEWER))
    pixels[3::4] = bytes(len(pixels) // 4)
    pixels = array.array("I", bytes(pixels))
    ranked = [color for color, _ in collections.Counter(pixels).most_common()]
    palette = ranked[:COLORS]
    numbers = {color: number for number, color in enumerate(palette)}
    if len(ranked) > COLORS:        # the rare colors take the number of a common one close by
        near = [(mask, {color & mask: numbers[color] for color in reversed(palette)}) for mask in ROUGHER]
        for color in ranked[COLORS:]:
            numbers[color] = next(like[color & mask] for mask, like in near if color & mask in like)
    rows = bytes(map(numbers.__getitem__, pixels))
    colors = b"".join([(color | color >> 5 & 0x070707).to_bytes(3, "big") for color in palette])
    return bytes([len(palette)]) + colors + b"".join([rows[x::WIDTH] for x in range(WIDTH)])


def address(name, tate):
    collection, _, picture = name.partition("/")
    if "TATE_PICTURES_URL" in os.environ:
        return SOURCE + urllib.parse.quote(name + ".png")
    if name.startswith(TATE):
        return tate + urllib.parse.quote(picture + ".png")
    if collection in OTHERS:
        return COLLECTIONS + collection + "/" + OTHERS[collection] + "/Named_Snaps/" + urllib.parse.quote(picture + ".png")
    return SOURCE + urllib.parse.quote(name + ".png")


def download(names, number, tate):
    """Starts curl on these pictures. Returns (process, {name: file})."""
    files = {name: os.path.join(WORK, "%d_%d.png" % (number, i)) for i, name in enumerate(names)}
    config = os.path.join(WORK, "%d.txt" % number)
    with open(config, "w", encoding="utf-8") as f:
        for name, path in files.items():
            f.write('url = "%s"\noutput = "%s"\n' % (address(name, tate), path))
    command = ["curl", "-fsS", "-Z", "--parallel-max", str(PARALLEL), "--connect-timeout", "10", "--max-time", "60"]
    if os.path.isfile(CERTIFICATES):
        command += ["--cacert", CERTIFICATES]
    downloads.append(subprocess.Popen(command + ["-K", config], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    return downloads[-1], files


def stop_downloads():
    """One that went on would write its pictures over those of the next run, which uses the same file names."""
    for process in downloads:
        if process.poll() is None:
            process.kill()
            process.wait()


def fetch(names, made, tate):
    """Fills made, {name: compressed picture}. Each batch is shrunk while the next one is on its way. tate: the address of the TATE pictures."""
    imlib = Imlib()
    waiting, number, failed = collections.deque(names), 0, 0
    tries = collections.Counter()
    batch = None
    while waiting or batch:
        if waiting:
            chosen = [waiting.popleft() for _ in range(min(BATCH, len(waiting)))]
            number += 1
            coming = download(chosen, number, tate)
        else:
            coming = None
        got = 0
        if batch:
            process, files = batch
            process.wait()
            for name, path in files.items():
                pixels = imlib.pixels(path) if os.path.isfile(path) else None
                if os.path.exists(path):
                    os.remove(path)
                if pixels:
                    made[name] = zlib.compress(entry(pixels), 6)
                    got += 1
                else:
                    tries[name] += 1
                    if tries[name] <= len(WAITS):
                        waiting.append(name)
            if not got:
                if failed == len(WAITS):
                    return
                time.sleep(WAITS[failed])
                failed += 1
            else:
                failed = 0
        batch = coming


def pack(wanted, old, made):
    """games.zip with the pictures it had and the new ones, without damaged ones: those are fetched again at the next start.
    The old file stays until the new one is complete."""
    path = os.path.join(HERE, PICTURES)
    have = set(old.namelist()) if old else set()
    try:
        if have and have <= wanted and not have & made.keys() and all(read_picture(old, name) for name in have):     # nothing to leave out: a plain copy is faster
            shutil.copyfile(path, path + ".new")
            mode, kept = "a", set()
        else:
            mode, kept = "w", have & wanted - made.keys()
        with zipfile.ZipFile(path + ".new", mode, zipfile.ZIP_DEFLATED, compresslevel=6) as new:
            for name in sorted(kept):
                data = read_picture(old, name)
                if data:
                    new.writestr(name, data)
            for name in sorted(made):
                new.writestr(name, zlib.decompress(made[name]))
        with open(path + ".new", "rb") as f:
            os.fsync(f.fileno())
        os.replace(path + ".new", path)
    except (OSError, Stopped):         # storage full, or told to stop: nothing half-written stays
        if os.path.exists(path + ".new"):
            os.remove(path + ".new")
        raise


def fitting(packed):
    """The names of the pictures in games.zip that have the size for this screen."""
    return {info.filename for info in packed.infolist() if size_of(info.file_size) == (WIDTH, HEIGHT)} if packed else set()


def add(name, pixels):
    """One picture from camera.py."""
    while True:
        with open(CORE_NAME) as f:
            if f.read().strip() == "MENU":
                break
        time.sleep(1)
    old = open_pictures(HERE)
    have = set(old.namelist()) if old else set()
    if name not in fitting(old):
        pack(have | {name}, old, {name: zlib.compress(entry(pixels), 6)})


def main():
    settings = configparser.ConfigParser(interpolation=None)
    settings.read(os.path.join(HERE, "menu.ini"))
    if not settings.getboolean("menu", "pictures", fallback=False):
        return
    with open(os.path.join(HERE, DETAILS), encoding="utf-8") as f:
        names = {title: details[4] for title, details in json.load(f).items()}
    wanted = {name for name in names.values() if name}
    old = open_pictures(HERE)
    have = set(old.namelist()) if old else set()
    wanted |= {name for name in have if name.startswith(OWN) and not names.get(name[len(OWN):])}
    missing = {name for name in wanted if not name.startswith(OWN)} - fitting(old)
    if not missing and have <= wanted:
        return
    signal.signal(signal.SIGTERM, stop)
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    made = {}
    try:
        fetch(sorted(missing), made, settings.get("menu", "tate_pictures", fallback=""))
    except Stopped:
        pass
    if made:        # without new pictures it can stop: the ones nobody wants any more go the next time
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    stop_downloads()
    if made or have - wanted:
        try:
            pack(wanted, old, made)
        except Stopped:
            pass
    shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    os.setpriority(os.PRIO_PROCESS, 0, 19)
    own = sys.argv[1:]
    pixels = sys.stdin.buffer.read() if own else None
    with open(LOCK, "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if own else fcntl.LOCK_NB))
        except OSError:
            raise SystemExit
        lock.truncate(0)
        lock.write(str(os.getpid()))        # arcade.py stops this program by it
        lock.flush()
        if own:
            add(own[0], pixels)
        else:
            main()
