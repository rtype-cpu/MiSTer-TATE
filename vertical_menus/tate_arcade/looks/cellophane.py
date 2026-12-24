"""White on black with red and green film over the glass, as on early space shooters."""
from theme import Theme, floor


class Look(Theme):
    head = warning = 0xFF4236
    text = tab_text = chosen = frame_color = 0xF4F4F4
    title = info = help = 0x30F050
    tile = 0x282828
    faint = 0x707070
    sign = 0xFF4236, 0x801810

    def paint(self, screen):
        screen.clear(self.back)
        screen.fill(0, floor(screen), screen.width, 2, self.help)
