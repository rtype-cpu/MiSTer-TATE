"""A purple sky with a striped sun, and a grid floor."""
from theme import Theme, floor, is_tall, mix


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
        ground, sun, size = (42, 232, 34) if is_tall(screen) else (34, 128, 26)
        for y in range(0, ground, 2):
            screen.fill(0, y, screen.width, 2, mix(0x2A0850, 0xF0486A, y / ground))
        for y in range(ground - size, ground, 2):
            if y <= ground - 16 or (y - ground + 16) % 6 < 4:
                half = int((size ** 2 - (y - ground) ** 2) ** 0.5)
                screen.fill(sun - half, y, 2 * half, 2, mix(0xFFE860, 0xFF7030, (y - ground + size) / size))
        screen.fill(0, ground, screen.width, 2, 0xFF9AD0)
        horizon = floor(screen)
        for y, color in ((0, 0x7A2080), (6, 0x8E2890), (14, 0xA030A0), (24, 0xB038B0)):
            if horizon + y < screen.height:
                screen.fill(0, horizon + y, screen.width, 2, color)
        middle = screen.width // 2
        for line in range(-14, 15):
            for y in range(horizon, screen.height, 2):
                x = int(middle + line * (14 + (y - horizon) * 0.7))
                if 0 <= x < screen.width:
                    screen.fill(x, y, 1, 2, 0x8E2890)
