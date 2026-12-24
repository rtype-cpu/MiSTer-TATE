"""Bright, for children: a blue sky, a cloud and green hills."""
import math

from theme import Theme, is_tall

CLOUD, HILL, NEAR_HILL = 0xD8F0FF, 0x208838, 0x186C2C
# The cloud as (x, y, width), then (y, height of its waves, their length) of the hill and of the one in front of it
ART = (104, 22, 52), (268, 2, 13), (294, 5, 19)
TALL_ART = (206, 24, 52), (601, 3, 20), (626, 7, 28)


class Look(Theme):
    back = 0x58B8F0
    head = text = tab_text = title = info = warning = 0x183060
    help = chosen_text = frame_color = tile = 0xFFFFFF
    chosen = 0xE83030
    faint = 0xA8C8E0
    sign = 0xFFD838, 0xF08020

    def paint(self, screen):
        screen.clear(self.back)
        (x, y, width), hill, near = TALL_ART if is_tall(screen) else ART
        screen.fill(x + 12, y - 5, width - 26, 6, CLOUD)
        screen.fill(x + 2, y, width - 4, 10, CLOUD)
        screen.fill(x, y + 2, width, 6, CLOUD)
        for x in range(screen.width):
            for (y, high, long), color in ((hill, HILL), (near, NEAR_HILL)):
                top = int(y + high * math.sin(x / long))
                screen.fill(x, top, 1, screen.height - top, color)

    def bar(self, screen, x, y, width, height, color=None):
        """With rounded corners."""
        color = self.chosen if color is None else color
        screen.fill(x + 2, y, width - 4, height, color)
        for column, inset in ((x, 2), (x + 1, 1), (x + width - 2, 1), (x + width - 1, 2)):
            screen.fill(column, y + inset, 1, height - 2 * inset, color)
