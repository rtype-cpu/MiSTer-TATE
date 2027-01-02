"""An upright picture shown on MiSTer's framebuffer, for a screen turned on its side. Each of its columns is one or more framebuffer lines.

On a CRT it is 240x320 in a framebuffer of 640x240, or 640x480 at 31 kHz: every pixel is doubled along the line, and a larger
framebuffer gets a black border. On HDMI the pixels are square: the picture is the one of the layouts' sizes that fills the most of the
framebuffer at a whole-number scale, in the middle of the theme's background color.
"""
import fcntl
import mmap
import os
import struct

CRT_SIZE = 240, 320
LINE_COST = 400          # copying one more line takes as long as this many bytes more in the lines
FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "font8x8.bin"), "rb") as f:
    FONT = f.read()


class ScreenError(Exception):
    pass


def best_fit(sizes, width, height):
    """(scale, size) of the size that fills the most of a framebuffer turned on its side."""
    fits = [(min(height // size[0], width // size[1]), size) for size in sizes]
    return max(fits, key=lambda fit: fit[0] ** 2 * fit[1][0] * fit[1][1])


class Screen:
    def __init__(self, rotate="cw", hdmi=False):
        self.clockwise = rotate == "cw"
        self.hdmi = hdmi
        self.map = None
        self.top, self.left = 0, 0
        self.set_size(CRT_SIZE, 2, 1)

    def set_size(self, size, along, repeat):
        """along: framebuffer pixels for each pixel of a column. repeat: framebuffer lines for each column."""
        self.width, self.height = size
        self.along, self.repeat = along, repeat
        self.line_bytes = self.height * along * 4
        self.columns = [bytearray(self.line_bytes) for _ in range(self.width)]
        self.dirty = []         # what changed: (first column, last column + 1, start, end), the last two in bytes of a column
        self.glyphs = {}

    def open(self, sizes=(CRT_SIZE,), border=0, path="/dev/fb0", keep=False, over=False):
        """sizes: what the layouts can draw. border: the color around the picture on HDMI. keep: when the picture shown last is still
        there, it stays instead of going black first. over: only the border is drawn, the
        whole picture comes next."""
        self.close()
        with open(path, "r+b") as f:
            var = fcntl.ioctl(f, FBIOGET_VSCREENINFO, bytes(160))
            width, height, _, _, _, _, bits = struct.unpack_from("7I", var)
            fixed = fcntl.ioctl(f, FBIOGET_FSCREENINFO, bytes(80))
            pointer = struct.calcsize("L")
            self.stride = struct.unpack_from("I", fixed, 16 + pointer + 4 * 4 + 2 * 4)[0]
            if self.hdmi:
                along, size = best_fit(sizes, width, height)
                repeat, usable = along, along >= 1
            else:
                along, size, repeat = 2, CRT_SIZE, height // CRT_SIZE[0]
                usable = width >= CRT_SIZE[1] * 2 and 1 <= repeat <= 2
            if not usable or bits != 32:
                raise ScreenError("framebuffer is %dx%d at %d bits" % (width, height, bits))
            if (size, along, repeat) != ((self.width, self.height), self.along, self.repeat):
                self.set_size(size, along, repeat)
            self.top = (height - self.width * repeat) // 2
            self.left = (width - self.height * along) // 2 * 4
            self.map = mmap.mmap(f.fileno(), self.stride * height)
        if keep and self._still_there():
            self.dirty = []
            return
        pixel = self._pixel(border if self.hdmi else 0)
        if over:
            bottom, right = self.top + self.width * repeat, self.left + self.line_bytes
            self.map[:self.top * self.stride] = pixel * (self.top * self.stride // 4)
            self.map[bottom * self.stride:] = pixel * ((height - bottom) * self.stride // 4)
            for line in range(self.top * self.stride, bottom * self.stride, self.stride):
                self.map[line:line + self.left] = pixel * (self.left // 4)
                self.map[line + right:line + self.stride] = pixel * ((self.stride - right) // 4)
        else:
            self.map[:] = pixel * (self.stride * height // 4)
        self.dirty = [(0, self.width, 0, self.line_bytes)]

    def _still_there(self):
        return all(self.map[place:place + self.line_bytes] == column for x, column in enumerate(self.columns)
                   for place in (self._line(x) * self.stride + self.left,))

    def _line(self, x):
        """The first framebuffer line of a column."""
        return self.top + (self.width - 1 - x if self.clockwise else x) * self.repeat

    def lit(self):
        """How many bytes of the picture aren't 0, in every eighth column of what the framebuffer has now."""
        lines = (self._line(x) * self.stride + self.left for x in range(0, self.width, 8))
        return sum(self.line_bytes - self.map[line:line + self.line_bytes].count(0) for line in lines)

    def close(self):
        if self.map:
            self.map.close()
            self.map = None

    def fill(self, x, y, width, height, color):
        pixels = self._pixel(color) * (height * self.along)
        start = self._offset(y, height)
        end = start + len(pixels)
        for column in self.columns[x:x + width]:
            column[start:end] = pixels
        self._changed(x, x + width, start, end)

    def frame(self, x, y, width, height, color):
        self.fill(x, y, width, 2, color)
        self.fill(x, y + height - 2, width, 2, color)
        self.fill(x, y, 2, height, color)
        self.fill(x + width - 2, y, 2, height, color)

    def image(self, x, y, palette, data, height):
        """Draws a picture given as a palette and, column by column, one palette number for each pixel."""
        if not self.clockwise:
            data = data[::-1]
        step = 4 * self.along
        pixels = bytearray(len(data) * step)
        for channel in range(3):
            plane = data.translate(bytes([color >> 8 * channel & 255 for color in palette]).ljust(256, b"\0"))
            for first in range(channel, step, 4):
                pixels[first::step] = plane
        size, start = height * step, self._offset(y, height)
        strips = range(0, len(pixels), size)
        columns = self.columns[x:x + len(strips)]
        for column, offset in zip(columns, strips if self.clockwise else reversed(strips)):
            column[start:start + size] = pixels[offset:offset + size]
        self._changed(x, x + len(columns), start, start + size)

    def clear(self, color):
        self.fill(0, 0, self.width, self.height, color)

    def copy(self):
        """The picture as it is now, for restore."""
        return [bytes(column) for column in self.columns]

    def restore(self, picture, x=0, y=0, width=None, height=None):
        """Puts a part of a copied picture back, or all of it."""
        width, height = width or self.width, height or self.height
        start = self._offset(y, height)
        end = start + height * self.along * 4
        for column in range(x, x + width):
            self.columns[column][start:end] = picture[column][start:end]
        self._changed(x, x + width, start, end)

    def text(self, x, y, text, color, background=None, scale=1):
        """Without a background only the letters are drawn, which takes longer, and what is behind them stays."""
        size = 8 * scale
        start = self._offset(y, size)
        length = size * self.along * 4
        end = start + length
        places = [(place, char) for place, char in zip(range(x, x + len(text) * size, size), text) if 0 <= place <= self.width - size]
        if not places:
            return
        first, last = places[0][0], places[-1][0] + size
        columns = self.columns[first:last]
        glyphs = [self._glyph(char, color, background, scale) for _, char in places]
        if background is None:
            behind = int.from_bytes(b"".join([column[start:end] for column in columns]), "little")
            keep, ink = (int.from_bytes(b"".join(part), "little") for part in zip(*glyphs))
            pixels = (behind & keep | ink).to_bytes(length * len(columns), "little")
        else:
            pixels = b"".join(glyphs)
        for column, offset in zip(columns, range(0, len(pixels), length)):
            column[start:end] = pixels[offset:offset + length]
        self._changed(first, last, start, end)

    def center(self, y, text, color, background=None, scale=1):
        self.text((self.width - len(text) * 8 * scale) // 2, y, text, color, background, scale)

    def marks(self, text, scale, height):
        """A line of text for image: column by column a 1 for each pixel of a letter. The columns are filled up to height."""
        letters = []
        for char in text:
            key = (char, scale, height)
            if key not in self.glyphs:
                rows = self._rows(char)
                columns = [b"".join([(b"\1" if row << bit & 128 else b"\0") * scale for row in rows]).ljust(height, b"\0") for bit in range(8)]
                self.glyphs[key] = b"".join([column * scale for column in columns])
            letters.append(self.glyphs[key])
        return b"".join(letters)

    def show(self):
        """Copies what changed to the framebuffer."""
        for first, last, start, end in self.dirty:
            size = end - start
            for x in range(first, last):
                pixels = self.columns[x][start:end]
                to = self._line(x) * self.stride + self.left + start
                for place in range(to, to + self.repeat * self.stride, self.stride):
                    self.map[place:place + size] = pixels
        self.dirty.clear()

    def _changed(self, first, last, start, end):
        """Notes a part to copy, together with one of the latest when copying them as one part is quicker."""
        for place in range(max(0, len(self.dirty) - 4), len(self.dirty)):
            left, right, top, bottom = self.dirty[place]
            whole = min(left, first), max(right, last), min(top, start), max(bottom, end)
            apart = (last - first) * (end - start + LINE_COST) + (right - left) * (bottom - top + LINE_COST)
            if (whole[1] - whole[0]) * (whole[3] - whole[2] + LINE_COST) <= apart:
                self.dirty[place] = whole
                return
        self.dirty.append((first, last, start, end))

    def _offset(self, y, height):
        return (y if self.clockwise else self.height - y - height) * self.along * 4

    @staticmethod
    def _pixel(color):
        return bytes((color & 255, color >> 8 & 255, color >> 16 & 255, 0))

    @staticmethod
    def _rows(char):
        code = ord(char) if 32 <= ord(char) <= 126 else ord("?")
        return FONT[(code - 32) * 8:(code - 32) * 8 + 8]

    def _glyph(self, char, color, background, scale):
        """The pixels of a letter, column by column. Without a background it is two: the bits of the picture that stay, and the bits to add."""
        key = (char, color, background, scale)
        if key not in self.glyphs:
            rows = self._rows(char)
            if not self.clockwise:
                rows = rows[::-1]

            def pixels(ink, paper):
                return b"".join([b"".join([(ink if row << bit & 128 else paper) * (self.along * scale) for row in rows]) * scale
                                 for bit in range(8)])

            ink = self._pixel(color)
            if background is None:
                self.glyphs[key] = pixels(bytes(4), b"\xff" * 4), pixels(ink, bytes(4))
            else:
                self.glyphs[key] = pixels(ink, self._pixel(background))
        return self.glyphs[key]
