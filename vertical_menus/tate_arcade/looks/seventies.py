"""Brown and cream, with the three stripes of a 1970s cabinet."""
from theme import Theme, is_tall, stripes

STRIPES = 0xF8C038, 0xF08C1E, 0xD04820


class Look(Theme):
    back = chosen_text = 0x2C160A
    head = text = tab_text = frame_color = 0xFFE8BC
    title = help = warning = 0xF8B830
    chosen = 0xF08C1E
    info = 0xDCB47C
    tile = 0x4A2814
    faint = 0x8C6444
    sign = 0xF8C038, 0xD04820

    def paint(self, screen):
        screen.clear(self.back)
        for y in (0, 623) if is_tall(screen) else (2, 294):
            stripes(screen, y, STRIPES, 5, 6)
