"""Dark violet with cyan and pink."""
from theme import Theme


class Look(Theme):
    back = 0x07001A
    head = frame_color = 0xFF4FE0
    text = 0xECE6FF
    tab_text = title = chosen = 0x29F3FF
    chosen_text = back
    info = 0xC4BCF5
    help = warning = 0xFFD84A
    faint = 0x3C286E
    edge = 0x1D5F78
    sign = 0x29F3FF, 0x3A1080

    def paint(self, screen):
        screen.clear(self.back)
        screen.fill(8, 266, 224, 2, self.faint)

    def tile_back(self, screen, x, y, width, height):
        screen.frame(x, y, width, height, self.edge)
