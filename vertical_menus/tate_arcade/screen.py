"""A 240x320 portrait picture shown on MiSTer's 640x240 framebuffer, for a tube turned on its side.

Each framebuffer line is one portrait column, with every pixel doubled along the line.
"""
import fcntl
import mmap
import os
import struct

WIDTH, HEIGHT = 240, 320
LINE_BYTES = HEIGHT * 2 * 4
FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "font8x8.bin"), "rb") as f:
    FONT = f.read()


class ScreenError(Exception):
    pass


class Screen:
    def __init__(self, rotate="cw"):
        self.clockwise = rotate == "cw"
        self.columns = [bytearray(LINE_BYTES) for _ in range(WIDTH)]
        self.dirty = set()
        self.glyphs = {}
        self.map = None

    def open(self, path="/dev/fb0"):
        self.close()
        with open(path, "r+b") as f:
            var = fcntl.ioctl(f, FBIOGET_VSCREENINFO, bytes(160))
            width, height, _, _, _, _, bits = struct.unpack_from("7I", var)
            fixed = fcntl.ioctl(f, FBIOGET_FSCREENINFO, bytes(80))
            pointer = struct.calcsize("L")
            self.stride = struct.unpack_from("I", fixed, 16 + pointer + 4 * 4 + 2 * 4)[0]
            if (width, height, bits) != (HEIGHT * 2, WIDTH, 32):
                raise ScreenError("framebuffer is %dx%d at %d bits" % (width, height, bits))
            self.map = mmap.mmap(f.fileno(), self.stride * height)
        self.dirty = set(range(WIDTH))

    def close(self):
        if self.map:
            self.map.close()
            self.map = None

    def fill(self, x, y, width, height, color):
        pixels = self._pixel(color) * (height * 2)
        start = self._offset(y, height)
        for column in range(x, x + width):
            self.columns[column][start:start + len(pixels)] = pixels
            self.dirty.add(column)

    def frame(self, x, y, width, height, color):
        self.fill(x, y, width, 2, color)
        self.fill(x, y + height - 2, width, 2, color)
        self.fill(x, y, 2, height, color)
        self.fill(x + width - 2, y, 2, height, color)

    def image(self, x, y, palette, columns):
        """Draws a picture given as columns of palette numbers."""
        pixels = [self._pixel(color) * 2 for color in palette]
        start = self._offset(y, len(columns[0]))
        for column in columns:
            strip = b"".join([pixels[number] for number in (column if self.clockwise else reversed(column))])
            self.columns[x][start:start + len(strip)] = strip
            self.dirty.add(x)
            x += 1

    def clear(self, color):
        self.fill(0, 0, WIDTH, HEIGHT, color)

    def text(self, x, y, text, color, background, scale=1):
        size = 8 * scale
        start = self._offset(y, size)
        for char in text:
            for strip in self._glyph(char, color, background, scale):
                if 0 <= x < WIDTH:
                    self.columns[x][start:start + len(strip)] = strip
                    self.dirty.add(x)
                x += 1

    def center(self, y, text, color, background, scale=1):
        self.text((WIDTH - len(text) * 8 * scale) // 2, y, text, color, background, scale)

    def show(self):
        for x in self.dirty:
            line = WIDTH - 1 - x if self.clockwise else x
            start = line * self.stride
            self.map[start:start + LINE_BYTES] = self.columns[x]
        self.dirty.clear()

    def _offset(self, y, height):
        return (y if self.clockwise else HEIGHT - y - height) * 8

    @staticmethod
    def _pixel(color):
        return bytes((color & 255, color >> 8 & 255, color >> 16 & 255, 0))

    def _glyph(self, char, color, background, scale):
        key = (char, color, background, scale)
        if key not in self.glyphs:
            code = ord(char) if 32 <= ord(char) <= 126 else ord("?")
            rows = FONT[(code - 32) * 8:(code - 32) * 8 + 8]
            if not self.clockwise:
                rows = rows[::-1]
            ink, paper = self._pixel(color) * (2 * scale), self._pixel(background) * (2 * scale)
            strips = [b"".join(ink if row << bit & 128 else paper for row in rows) for bit in range(8)]
            self.glyphs[key] = [strip for strip in strips for _ in range(scale)]
        return self.glyphs[key]
