"""Neon list with a tab for each type of game and, when there are pictures, a tall preview beside it."""
import games as game_list
from screen import WIDTH

BACK, CYAN, PINK, WHITE = 0x07001A, 0x29F3FF, 0xFF4FE0, 0xECE6FF
DIM, YELLOW, EDGE, RULE = 0xC4BCF5, 0xFFD84A, 0x1D5F78, 0x3C286E

LEFT, INNER = 8, WIDTH - 16
# The CRT hides about 14 lines at the top and bottom, so nothing is drawn within 24 of either edge.
HEAD_Y, TAB_Y, LIST_Y, TITLE_Y, INFO_Y, HELP_Y = 24, 38, 58, 229, 253, 274
ROWS, ROW_HEIGHT, ROW_WIDTH = 11, 15, 97
TAB_WIDTH, TAB_STEP = 53, 57
PICTURE_X, PICTURE_Y, PICTURE_WIDTH, PICTURE_HEIGHT = 110, 60, 120, 160
LINE_CHARS = INNER // 8
TILE_COLUMNS, TILE_WIDTH, TILE_HEIGHT, TILE_STEP_X, TILE_STEP_Y = 6, 34, 28, 38, 37


def two_lines(title, chars=LINE_CHARS):
    """Splits a long title at a space, so that the version in brackets stays readable."""
    if len(title) <= chars:
        return title, ""
    cut = title.rfind(" ", 0, chars + 1)
    if cut < 1:
        cut = chars
    return title[:cut], title[cut:].strip()[:chars]


class Look:
    page_size = ROWS
    letter_columns = TILE_COLUMNS
    tabs = (("ALL", None), ("SHMP", "shoot"), ("ACT", "act"), ("PUZ", "puzzle"))

    def __init__(self, screen, pictures):
        self.screen = screen
        self.pictures = pictures
        self.shown = None

    @property
    def row_width(self):
        return ROW_WIDTH if self.pictures.zip else INNER

    def list_page(self, games, selected, tabs, tab):
        s = self.screen
        s.clear(BACK)
        s.text(LEFT, HEAD_Y, "TATE ARCADE", PINK, BACK)
        for index, name in enumerate(tabs):
            self.tab(LEFT + index * TAB_STEP, name, index == tab)
        if self.pictures.zip:
            s.frame(PICTURE_X - 2, PICTURE_Y - 2, PICTURE_WIDTH + 4, PICTURE_HEIGHT + 4, PINK)
            self.draw_picture()
        page = selected // ROWS
        for index in range(page * ROWS, min(len(games), (page + 1) * ROWS)):
            self.list_row(games, index, index == selected)
        s.fill(LEFT, 266, INNER, 2, RULE)
        s.text(LEFT, HELP_Y, "START:PLAY", YELLOW, BACK)
        self.right(HELP_Y, "BUTTON:A-Z", YELLOW)

    def tab(self, x, name, chosen):
        s = self.screen
        s.fill(x, TAB_Y, TAB_WIDTH, 12, CYAN if chosen else BACK)
        if not chosen:
            s.frame(x, TAB_Y, TAB_WIDTH, 12, EDGE)
        s.text(x + (TAB_WIDTH - len(name) * 8) // 2, TAB_Y + 2, name,
               BACK if chosen else CYAN, CYAN if chosen else BACK)

    def list_row(self, games, index, selected):
        y = LIST_Y + index % ROWS * ROW_HEIGHT
        back = CYAN if selected else BACK
        title = games[index].title.split(" (")[0].upper()
        room = (self.row_width - 1) // 8
        if len(title) > room:
            title = title[:room - 2].rstrip() + ".."
        self.screen.fill(LEFT, y, self.row_width, ROW_HEIGHT - 1, back)
        self.screen.text(LEFT + 1, y + 3, title, BACK if selected else WHITE, back)
        if selected:
            self.details(games, index)

    def details(self, games, index):
        s, game = self.screen, games[index]
        s.fill(LEFT + INNER - 72, HEAD_Y, 72, 8, BACK)
        self.right(HEAD_Y, "%d/%d" % (index + 1, len(games)), DIM)
        s.fill(LEFT, TITLE_Y, INNER, INFO_Y + 8 - TITLE_Y, BACK)
        for line, text in enumerate(two_lines(game.title.upper())):
            s.text(LEFT, TITLE_Y + line * 11, text, CYAN, BACK)
        players = game.players and game.players + "P"
        room = LINE_CHARS - len(players) - 1
        s.text(LEFT, INFO_Y, (game.year + " " + game.maker.upper()).strip()[:room], DIM, BACK)
        self.right(INFO_Y, players, DIM)

    def settled(self, game):
        """The stick has stopped on this game, so its picture is worth reading."""
        if self.shown != game.picture:
            self.shown = game.picture
            if self.pictures.zip:
                self.draw_picture()

    def draw_picture(self):
        picture = self.pictures.load(self.shown) if self.shown else None
        if picture:
            self.screen.image(PICTURE_X, PICTURE_Y, *picture)
        else:
            self.screen.fill(PICTURE_X, PICTURE_Y, PICTURE_WIDTH, PICTURE_HEIGHT, BACK)
            self.screen.text(PICTURE_X + 20, PICTURE_Y + 76, "NO PICTURE", DIM, BACK)

    def letter_page(self, first, selected):
        s = self.screen
        s.clear(BACK)
        s.text(LEFT, HEAD_Y, "TATE ARCADE", PINK, BACK)
        s.center(44, "PICK A LETTER", WHITE, BACK)
        for position in range(len(game_list.LETTERS)):
            self.letter_tile(first, position, position == selected)
        s.fill(LEFT, 266, INNER, 2, RULE)
        s.text(LEFT, HELP_Y, "STICK:MOVE", YELLOW, BACK)
        self.right(HELP_Y, "BUTTON:GO", YELLOW)

    def letter_tile(self, first, position, selected):
        letter = game_list.LETTERS[position]
        x = LEFT + position % TILE_COLUMNS * TILE_STEP_X
        y = 68 + position // TILE_COLUMNS * TILE_STEP_Y
        back = CYAN if selected else BACK
        self.screen.fill(x, y, TILE_WIDTH, TILE_HEIGHT, back)
        if not selected:
            self.screen.frame(x, y, TILE_WIDTH, TILE_HEIGHT, EDGE)
        color = BACK if selected else WHITE if letter in first else RULE
        self.screen.text(x + 9, y + 6, letter, color, back, 2)

    def message(self, heading, text):
        s = self.screen
        s.clear(BACK)
        s.frame(LEFT, 118, INNER, 74, PINK)
        s.center(134, heading, YELLOW, BACK)
        for line, part in enumerate(two_lines(text.upper(), LINE_CHARS - 2)):
            s.center(154 + line * 12, part, WHITE, BACK)

    def question(self, heading, lines):
        s = self.screen
        s.clear(BACK)
        s.frame(LEFT, 104, INNER, 40 + 14 * len(lines), PINK)
        s.center(120, heading, YELLOW, BACK)
        for line, text in enumerate(lines):
            s.center(142 + line * 14, text, WHITE, BACK)

    def right(self, y, text, color):
        self.screen.text(LEFT + INNER - len(text) * 8, y, text, color, BACK)
