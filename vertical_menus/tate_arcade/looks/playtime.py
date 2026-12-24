"""Bright, for children: a blue sky, clouds and green hills."""
import math

from screen import HEIGHT, WIDTH
from theme import Theme

CLOUD, HILL, NEAR_HILL = 0xD8F0FF, 0x208838, 0x186C2C


class Look(Theme):
    back = 0x58B8F0
    head = text = tab_text = title = info = warning = 0x183060
    help = chosen_text = frame_color = tile = 0xFFFFFF
    chosen = 0xE83030
    faint = 0xA8C8E0
    sign = 0xFFD838, 0xF08020

    def paint(self, screen):
        screen.clear(self.back)
        for x, y, width in ((150, 8, 60), (20, 12, 44)):
            screen.fill(x + 12, y - 5, width - 26, 6, CLOUD)
            screen.fill(x + 2, y, width - 4, 10, CLOUD)
            screen.fill(x, y + 2, width, 6, CLOUD)
        for x in range(WIDTH):
            for top, color in ((268 + 2 * math.sin(x / 13), HILL), (294 + 5 * math.sin(x / 19), NEAR_HILL)):
                screen.fill(x, int(top), 1, HEIGHT - int(top), color)

    def bar(self, screen, x, y, width, height, color=None):
        """With rounded corners."""
        color = self.chosen if color is None else color
        screen.fill(x + 2, y, width - 4, height, color)
        for column, inset in ((x, 2), (x + 1, 1), (x + width - 2, 1), (x + width - 1, 2)):
            screen.fill(column, y + inset, 1, height - 2 * inset, color)
