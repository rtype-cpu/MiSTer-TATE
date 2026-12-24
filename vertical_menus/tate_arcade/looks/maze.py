"""Black with dots, and blue double walls around the picture."""
from theme import Theme, floor

DOT, WALL = 0xFFB8A0, 0x2B3CFF


class Look(Theme):
    head = title = chosen = warning = 0xFFE600
    text = tab_text = 0xF4F4FF
    info = DOT
    help = 0x4CF0FF
    tile = 0x10186C
    faint = 0x6470D0
    sign = WALL, 0x0A1050
    frame_color = WALL

    def paint(self, screen):
        screen.clear(self.back)
        y = floor(screen)
        for x in range(21, screen.width - 20, 9):
            screen.fill(x, y + 3, 2, 2, DOT)
        for x in (8, screen.width - 15):
            screen.fill(x, y + 1, 7, 7, DOT)
            screen.fill(x + 1, y, 5, 9, DOT)

    def frame(self, screen, x, y, width, height):
        """Two thin walls with round corners. The inner one touches the picture."""
        for gap, corner in ((3, 4), (0, 2)):
            self.wall(screen, x - gap, y - gap, width + 2 * gap, height + 2 * gap, corner)

    @staticmethod
    def wall(screen, x, y, width, height, corner):
        right, bottom = x + width - 2, y + height - 2
        for line in (y, bottom):
            screen.fill(x + corner, line, width - 2 * corner, 2, WALL)
        for column in (x, right):
            screen.fill(column, y + corner, 2, height - 2 * corner, WALL)
        for step in range(1, corner):
            for column in (x + step, right - step):
                for line in (y + corner - step, bottom - corner + step):
                    screen.fill(column, line, 2, 2, WALL)
