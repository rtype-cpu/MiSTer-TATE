"""A purple sky with a striped sun, and a grid floor."""
from screen import HEIGHT, WIDTH
from theme import Theme, mix


class Look(Theme):
    back = chosen_text = 0x160628
    head = 0xFFFFFF
    text = tab_text = 0xFFE4D0
    title = help = warning = 0xFFC850
    chosen = 0xFF7A48
    info = 0xE8A8D8
    count = 0xFFFFFF
    frame_color = 0xFF4F9A
    tile = 0x34104C
    faint = 0x6C4488
    sign = 0xFFC850, 0xD02868

    def paint(self, screen):
        screen.clear(self.back)
        for y in range(0, 34, 2):
            screen.fill(0, y, WIDTH, 2, mix(0x2A0850, 0xF0486A, y / 34))
        for y in range(8, 34, 2):
            if y <= 18 or (y - 18) % 6 < 4:
                half = int((26 ** 2 - (y - 34) ** 2) ** 0.5)
                screen.fill(128 - half, y, 2 * half, 2, mix(0xFFE860, 0xFF7030, (y - 8) / 26))
        screen.fill(0, 34, WIDTH, 2, 0xFF9AD0)
        for y, color in ((290, 0x7A2080), (296, 0x8E2890), (304, 0xA030A0), (314, 0xB038B0)):
            screen.fill(0, y, WIDTH, 2, color)
        for line in range(-9, 10):
            for y in range(290, HEIGHT, 2):
                x = int(WIDTH / 2 + line * (14 + (y - 290) * 0.7))
                if 0 <= x < WIDTH:
                    screen.fill(x, y, 1, 2, 0x8E2890)
