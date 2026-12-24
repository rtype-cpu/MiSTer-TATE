"""What a theme gives every layout: its colors, the art at the top and bottom, and how tiles, bars and frames look.

Each theme is a module in looks/ with a Look class. The CRT hides about 14 lines at the top and bottom, so art there may
be cut off. Text stays between lines 24 and 296, and layouts keep lines 38 to 264 for the games. The tall picture for HDMI, 360x640,
shows all of its lines: layouts keep lines 46 to 597 for the games, and art below the help begins at floor().
"""


def is_tall(screen):
    return screen.height > 320


def floor(screen):
    """The line where art at the bottom begins."""
    return screen.height - (20 if is_tall(screen) else 30)


def mix(first, second, share):
    """A color between two others: share 0 is the first, 1 the second."""
    return sum(int((first >> shift & 255) * (1 - share) + (second >> shift & 255) * share) << shift for shift in (16, 8, 0))


class Theme:
    back = head = text = tab_text = title = info = help = warning = 0
    chosen = chosen_text = tile = frame_color = faint = 0
    sign = 0, 0

    @property
    def count(self):
        """The number of games, at the top right."""
        return self.info

    def paint(self, screen):
        """The whole background, before any layout draws on it."""
        screen.clear(self.back)

    def bar(self, screen, x, y, width, height, color=None):
        """What is behind the chosen game, letter or tab."""
        screen.fill(x, y, width, height, self.chosen if color is None else color)

    def tile_back(self, screen, x, y, width, height):
        """What is behind a letter or tab that isn't chosen."""
        self.bar(screen, x, y, width, height, self.tile)

    def frame(self, screen, x, y, width, height):
        """Around a picture or a message, 2 pixels wide. The numbers are its outer edge."""
        screen.frame(x, y, width, height, self.frame_color)


def stripes(screen, y, colors, height, step):
    for index, color in enumerate(colors):
        top = y + index * step
        screen.fill(0, top, screen.width, min(height, screen.height - top), color)
