"""Takes the preview picture of a game that has none in the collections, while somebody plays it.

It looks at the game's picture in memory from one minute after the start, when tests and loading are over, every ten seconds for four
minutes. The look with the most detail is kept: a game being played shows more than a title, a text page or an empty screen.
Nothing is written before the game is left. fetch_pictures.py then adds the picture to games.zip.
"""
import mmap
import os
import subprocess
import sys
import time
import zlib

from fetch_pictures import Imlib, entry
from pictures import OWN

FIRST, EVERY, LAST = 60, 10, 300        # seconds after the start
SETTLED = 6                             # new pictures in a row
LEAST_DETAIL = 700                      # an empty screen or a line of text packs smaller than this
FRAME_ADDRESS, FRAME_SIZE = 0x20000000, 2048 * 3 * 1024      # MiSTer's scaler.h
HERE = os.path.dirname(os.path.abspath(__file__))


def head(buffer):
    """((start, width, height, line length), frame number) of the picture in memory, or None. The number goes round from 0 to 7."""
    data = buffer[:16]
    start, width, height, line = (int.from_bytes(data[i:i + 2], "big") for i in (2, 6, 8, 10))
    if data[:2] != b"\1\1" or width < 200 or height < 160 or line < width * 3 or start + line * height > FRAME_SIZE:
        return None
    return (start, width, height, line), data[5] >> 5


def settled(buffer):
    """The size of the picture when new ones of that size keep coming. Around a change of size, old lines are still in memory."""
    first = seen = head(buffer)
    changes = 0
    end = time.monotonic() + 0.5
    while first and seen and seen[0] == first[0] and time.monotonic() < end:
        time.sleep(0.005)
        now = head(buffer)
        changes += now != seen
        seen = now
        if changes == SETTLED:
            return first[0]
    return None


def frame():
    """(width, height, pixels with blue first) as the game draws it, which is on its side. None: no usable picture."""
    memory = os.open("/dev/mem", os.O_RDONLY | os.O_SYNC)
    try:
        with mmap.mmap(memory, FRAME_SIZE, mmap.MAP_SHARED, mmap.PROT_READ, offset=FRAME_ADDRESS) as buffer:
            size = settled(buffer)
            if not size:
                return None
            start, width, height, line = size
            data = buffer[start:start + line * height]
            now = head(buffer)
            if not now or now[0] != size:
                return None
    finally:
        os.close(memory)
    data = b"".join([data[row * line:row * line + width * 3] for row in range(height)])
    pixels = bytearray(width * height * 4)
    pixels[0::4], pixels[1::4], pixels[2::4] = data[2::3], data[1::3], data[0::3]
    return width, height, bytes(pixels)


class Camera:
    def __init__(self, pictures, clockwise):
        self.pictures = pictures
        self.clockwise = clockwise
        self.imlib = None
        self.name = None

    def start(self, game):
        """A game starts. It gets a picture when it has none and may have one."""
        self.name = game.picture if self.pictures.wanted and (game.picture or "").startswith(OWN) else None
        if self.name and self.pictures.has(self.name):
            self.name = None
        self.begun = time.monotonic()
        self.next = self.begun + FIRST
        self.best, self.detail = None, LEAST_DETAIL

    def look(self):
        now = time.monotonic()
        if not self.name or now < self.next or now > self.begun + LAST:
            return
        self.next = now + EVERY
        try:
            seen = frame()
            if not seen:
                return
            self.imlib = self.imlib or Imlib()
            pixels = self.imlib.upright(*seen, self.clockwise)
        except (OSError, ValueError):
            self.name = None
            return
        detail = len(zlib.compress(pixels, 1)) if pixels else 0
        if detail > self.detail:
            self.best, self.detail = pixels, detail

    def finish(self):
        """The game is left. Another program saves the picture, so the list doesn't wait for it."""
        name, self.name = self.name, None
        if not name or not self.best:
            return
        saver = subprocess.Popen([sys.executable, "-B", os.path.join(HERE, "fetch_pictures.py"), name], stdin=subprocess.PIPE,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            saver.stdin.write(self.best)
            saver.stdin.close()
        except OSError:
            pass
        self.best = None
