"""Where things go on the screen. A layout draws with any theme from looks/.

Browser in menu.py calls list_page for a whole page, move when the stick picks another game in it, and settled once the
stick has stopped, when the game's picture is worth reading.
"""
import games as game_list
from pictures import HEIGHT as PICTURE_HEIGHT
from pictures import WIDTH as PICTURE_WIDTH
from screen import HEIGHT, WIDTH
from theme import mix

LEFT, INNER = 8, WIDTH - 16
RIGHT = LEFT + INNER
LINE_CHARS = INNER // 8
HEAD_Y, HELP_Y = 24, 274
ROW_HEIGHT, ROW_STEP = 14, 15
TAB_Y, TAB_WIDTH, TAB_STEP = 38, 53, 57
TYPES = ("ALL", None), ("SHMP", "shoot"), ("ACT", "act"), ("PUZ", "puzzle")
LONG_NAMES = {"ALL": "ALL GAMES", "SHMP": "SHOOTERS", "ACT": "ACTION", "PUZ": "PUZZLE"}
TILE_COLUMNS, TILE_WIDTH, TILE_HEIGHT, TILE_STEP_X, TILE_STEP_Y = 6, 34, 28, 38, 37


def split_lines(title, chars=LINE_CHARS, most=2):
    """Splits a long title at spaces, so that the version in brackets stays readable. The last line is filled up."""
    lines = []
    while len(title) > chars and len(lines) < most - 1:
        cut = title.rfind(" ", 0, chars + 1)
        if cut < 1:
            cut = chars
        lines.append(title[:cut])
        title = title[cut:].strip()
    return lines + [title[:chars]]


def plain(title):
    """Without the version in brackets."""
    return title.split(" (")[0].upper()


def short(title, room):
    title = plain(title)
    return title if len(title) <= room else title[:room - 2].rstrip() + ".."


def squeeze(text, room, others=()):
    """Cuts from the middle, or as near to it as leaves a difference from the others."""
    def cut(text, end):
        return text if len(text) <= room else text[:room - 2 - end] + ".." + text[len(text) - end:]
    middle = (room - 2) // 2
    ends = sorted(range(room - 1), key=lambda end: abs(end - middle))
    return cut(text, next((end for end in ends if all(cut(text, end) != cut(other, end) for other in others)), middle))


class Layout:
    """What all layouts share. A layout has to give page_size, list_page and move."""
    letter_columns = TILE_COLUMNS
    name_chars = LINE_CHARS - 1

    def __init__(self, screen, theme, pictures):
        self.screen, self.theme, self.pictures = screen, theme, pictures
        self.shown = None
        self.games, self.selected, self.tabs, self.tab = [], 0, [], 0
        self.behind = theme.back
        theme.paint(screen)
        self.empty = screen.copy()
        self.paint()
        self.page = screen.copy()

    def groups(self, games):
        """[(tab name, its games)], what left and right step through."""
        tabs = [(name, chosen) for name, chosen in (
            (name, [game for game in games if type in (None, game.type)]) for name, type in TYPES) if chosen]
        return tabs if len(tabs) > 1 else [("ALL", games)]

    def paint(self):
        """What never changes on the list page."""
        self.text(LEFT, HEAD_Y, "TATE ARCADE", self.theme.head)
        self.help("START:PLAY", "BUTTON:A-Z")

    def open_page(self, games, selected, tabs, tab):
        self.games, self.selected, self.tabs, self.tab = games, selected, tabs, tab
        self.screen.restore(self.page)

    # Parts of a page

    def text(self, x, y, text, color, background=None, scale=1):
        self.screen.text(x, y, text, color, background, scale)

    def right(self, y, text, color, background=None):
        self.text(RIGHT - len(text) * 8, y, text, color, background)

    def help(self, left, right):
        self.text(LEFT, HELP_Y, left, self.theme.help)
        self.right(HELP_Y, right, self.theme.help)

    def wipe(self, x, y, width, height):
        self.screen.restore(self.page, x, y, width, height)

    def row(self, x, y, width, text, chosen, centered=False):
        self.wipe(x, y, width, ROW_HEIGHT)
        if chosen:
            self.theme.bar(self.screen, x, y, width, ROW_HEIGHT)
        indent = (width - len(text) * 8) // 2 if centered else 1
        self.text(x + indent, y + 3, text, *self.row_colors(chosen, self.theme.text))

    def row_colors(self, chosen, color):
        return (self.theme.chosen_text, self.theme.chosen) if chosen else (color, self.behind)

    def tile(self, x, y, width, height, text, chosen, color, scale=1):
        if chosen:
            self.theme.bar(self.screen, x, y, width, height)
        else:
            self.theme.tile_back(self.screen, x, y, width, height)
        self.text(x + (width - len(text) * 8 * scale) // 2, y + (height - 8 * scale) // 2, text,
                  self.theme.chosen_text if chosen else color, None, scale)

    def tab_line(self):
        for index, name in enumerate(self.tabs):
            self.tile(LEFT + index * TAB_STEP, TAB_Y, TAB_WIDTH, 12, name, index == self.tab, self.theme.tab_text)

    def head_right(self, text):
        self.wipe(RIGHT - 72, HEAD_Y, 72, 8)
        self.right(HEAD_Y, text, self.theme.count)

    def count(self):
        self.head_right("%d/%d" % (self.selected + 1, len(self.games)))

    def tab_heading(self):
        """The name of the chosen tab, for layouts with no room for tabs."""
        name = self.tabs[self.tab]
        self.wipe(LEFT, HEAD_Y, 88, 8)
        self.text(LEFT, HEAD_Y, "TATE ARCADE" if name == "ALL" else LONG_NAMES[name], self.theme.head)

    def left_out(self, room):
        """What the name in the list leaves out, when the game beside it has the same name there."""
        title, chars = self.games[self.selected].title, self.name_chars
        beside = self.games[max(0, self.selected - 1):self.selected + 2]
        alike = [game.title for game in beside if short(game.title, chars) == short(title, chars)]
        if len(alike) < 2:
            return ""
        one_name = len(set(map(plain, alike))) == 1

        def rest(title):
            name = plain(title)
            return title.upper()[len(name) if one_name else name.rfind(" ", 0, chars - 1) + 1:].strip()
        return squeeze(rest(title), room, [rest(other) for other in alike if other != title])

    def about(self, room):
        """Year and maker, or what tells the chosen game from the one beside it."""
        game = self.games[self.selected]
        return self.left_out(room) or (game.year + " " + game.maker.upper()).strip()[:room]

    def info(self, y):
        """What there is to say about the chosen game, and its players, on one line."""
        game = self.games[self.selected]
        players = game.players and game.players + "P"
        self.wipe(LEFT, y, INNER, 8)
        self.text(LEFT, y, self.about(LINE_CHARS - len(players) - 1), self.theme.info, self.behind)
        self.right(y, players, self.theme.info, self.behind)

    def info_centered(self, y, color):
        game = self.games[self.selected]
        self.wipe(LEFT, y, INNER, 8)
        players = "  " + game.players + "P" if game.players else ""
        self.screen.center(y, self.about(LINE_CHARS - len(players)) + players, color, self.behind)

    # Pictures

    picture_place = None

    def settled(self, game):
        if self.shown != game.picture:
            self.shown = game.picture
            if self.pictures.zip:
                self.draw_picture()

    def load_picture(self):
        return self.pictures.load(self.shown) if self.shown else None

    def draw_picture(self):
        if not self.picture_place:
            return
        x, y = self.picture_place
        picture = self.load_picture()
        if picture:
            self.screen.image(x, y, *picture)
        else:
            self.wipe(x, y, PICTURE_WIDTH, PICTURE_HEIGHT)
            self.text(x + 20, y + 76, "NO PICTURE", self.theme.info)

    def framed_picture(self):
        x, y = self.picture_place
        self.theme.frame(self.screen, x - 2, y - 2, PICTURE_WIDTH + 4, PICTURE_HEIGHT + 4)
        self.draw_picture()

    # The other pages

    def letter_page(self, first, selected):
        s = self.screen
        s.restore(self.empty)
        self.text(LEFT, HEAD_Y, "TATE ARCADE", self.theme.head)
        s.center(44, "PICK A LETTER", self.theme.text)
        for position in range(len(game_list.LETTERS)):
            self.letter_tile(first, position, position == selected)
        self.help("STICK:MOVE", "BUTTON:GO")

    def letter_tile(self, first, position, selected):
        letter = game_list.LETTERS[position]
        x = LEFT + position % TILE_COLUMNS * TILE_STEP_X
        y = 68 + position // TILE_COLUMNS * TILE_STEP_Y
        self.screen.restore(self.empty, x, y, TILE_WIDTH, TILE_HEIGHT)
        self.tile(x, y, TILE_WIDTH, TILE_HEIGHT, letter, selected, self.theme.text if letter in first else self.theme.faint, 2)

    def message(self, heading, text):
        self.notice(118, 74, heading, 36, split_lines(text.upper(), LINE_CHARS - 2), 12)

    def question(self, heading, lines):
        self.notice(104, 40 + 14 * len(lines), heading, 38, lines, 14)

    def notice(self, y, height, heading, first_line, lines, step):
        s = self.screen
        s.restore(self.empty)
        self.theme.frame(s, LEFT, y, INNER, height)
        s.center(y + 16, heading, self.theme.warning)
        for line, text in enumerate(lines):
            s.center(y + first_line + line * step, text, self.theme.text)


class Paged(Layout):
    """A page of games that stays while the stick moves in it."""

    @property
    def name_width(self):
        return 97 if self.picture_place and self.pictures.zip else INNER

    @property
    def name_chars(self):
        return (self.name_width - 1) // 8

    def games_on_page(self):
        start = self.selected // self.page_size * self.page_size
        return range(start, min(len(self.games), start + self.page_size))

    def list_page(self, games, selected, tabs, tab):
        self.open_page(games, selected, tabs, tab)
        self.heading()
        for index in self.games_on_page():
            self.game_row(index)
        self.details()

    def move(self, selected):
        old, page = self.selected, self.games_on_page()
        if selected not in page:
            self.list_page(self.games, selected, self.tabs, self.tab)
            return
        self.selected = selected
        self.game_row(old)
        self.game_row(selected)
        self.details()


class List(Paged):
    """A tab for each type of game, and the picture beside the names."""
    page_size = 11
    picture_place = 110, 60

    def heading(self):
        self.tab_line()
        if self.pictures.zip:
            self.framed_picture()

    def game_row(self, index):
        self.row(LEFT, 58 + index % self.page_size * ROW_STEP, self.name_width,
                 short(self.games[index].title, self.name_chars), index == self.selected)

    def left_out(self, room):
        """Nothing: the whole title is below the names."""
        return ""

    def details(self):
        self.count()
        self.wipe(LEFT, 229, INNER, 19)
        for line, text in enumerate(split_lines(self.games[self.selected].title.upper())):
            self.text(LEFT, 229 + line * 11, text, self.theme.title, self.behind)
        self.info(253)


class Numbers(Paged):
    """A numbered list like an x-in-1 board's. No pictures, so the names have more room."""
    page_size = 13

    @property
    def digits(self):
        return max(3, len(str(len(self.games))))

    @property
    def name_chars(self):
        return LINE_CHARS - 2 - self.digits

    def heading(self):
        self.tab_line()
        self.head_right("%d IN 1" % len(self.games))

    def game_row(self, index):
        y, chosen = 55 + index % self.page_size * ROW_STEP, index == self.selected
        number = "%0*d" % (self.digits, index + 1)
        self.row(LEFT, y, INNER, " " * (self.digits + 1) + short(self.games[index].title, self.name_chars), chosen)
        self.text(LEFT + 1, y + 3, number, *self.row_colors(chosen, self.theme.title))

    def details(self):
        self.info(254)


class Letters(Paged):
    """All letters on top: left and right change the letter, up and down the game."""
    page_size = 9
    letter_columns = 0
    picture_place = 110, 100
    COLUMNS, WIDE, HIGH = 9, 24, 17

    def groups(self, games):
        return [(letter, [game for game in games if game.letter == letter]) for letter in game_list.first_of_each_letter(games)]

    def paint(self):
        self.text(LEFT, HEAD_Y, "TATE ARCADE", self.theme.head)
        self.help("START:PLAY", "< > LETTER")

    def heading(self):
        now = self.tabs[self.tab]
        self.head_right("%s:%d" % (now, len(self.games)))
        for index, letter in enumerate(game_list.LETTERS):
            self.tile(LEFT + index % self.COLUMNS * 25, 38 + index // self.COLUMNS * 19, self.WIDE, self.HIGH, letter,
                      letter == now, self.theme.text if letter in self.tabs else self.theme.faint)
        if self.pictures.zip:
            self.framed_picture()

    def game_row(self, index):
        self.row(LEFT, 98 + index % self.page_size * ROW_STEP, self.name_width,
                 short(self.games[index].title, self.name_chars), index == self.selected)

    def details(self):
        game = self.games[self.selected]
        self.wipe(LEFT, 240, 96, 20)
        rest = self.left_out(24)
        lines = (rest[:12], rest[12:]) if rest else (
            (game.year + " " + (game.players and game.players + "P")).strip(), game.maker.upper()[:12])
        for line, text in enumerate(lines):
            self.text(LEFT, 240 + line * 12, text, self.theme.info, self.behind)


class Centered(Layout):
    """The chosen game stays in the middle, and the list moves past it."""
    page_size = 10

    def list_page(self, games, selected, tabs, tab):
        self.open_page(games, selected, tabs, tab)
        self.heading()
        self.around()

    def move(self, selected):
        self.selected = selected
        self.around()

    def near(self, step):
        """The name that many places further, going round at the ends. Empty where a short list would repeat itself."""
        count = len(self.games)
        if step and abs(step) * 2 > count - (step > 0):
            return ""
        return self.games[(self.selected + step) % count].title


class Showcase(Centered):
    """The picture in the middle, with full names below."""
    picture_place = 60, 40

    def heading(self):
        self.tab_heading()
        self.framed_picture()
        if len(self.tabs) > 1:
            for x, arrow in ((18, "<"), (204, ">")):
                self.tile(x, 111, 18, 18, arrow, False, self.theme.tab_text)

    def around(self):
        self.count()
        self.info_centered(207, self.theme.info)
        for step in (-1, 0, 1):
            self.row(LEFT, 218 + (step + 1) * ROW_STEP, INNER, short(self.near(step), self.name_chars), step == 0, True)


class Marquee(Centered):
    """One game at a time on a lit sign, with its whole name. No pictures."""
    name_chars = 4 * 13
    SIGN_Y, SIGN_HEIGHT = 80, 90

    def paint(self):
        s, t, y, height = self.screen, self.theme, self.SIGN_Y, self.SIGN_HEIGHT
        self.text(LEFT, HEAD_Y, "TATE ARCADE", t.head)
        s.fill(4, y, 232, height, t.chosen)
        s.fill(8, y + 4, 224, height - 8, 0)
        for line in range(y + 6, y + height - 6, 4):
            s.fill(10, line, 220, 4, mix(*t.sign, min(1, abs(line + 2 - y - height / 2) / 40)))
        for x in range(14, 230, 12):
            for line in (y + 1, y + height - 3):
                s.fill(x, line, 4, 2, 0xFFFFFF)
        s.center(244, "PRESS START", t.title, self.behind, 2)

    def heading(self):
        name = LONG_NAMES[self.tabs[self.tab]]
        self.help("< " + name + " >" if len(self.tabs) > 1 else name, "BUTTON:A-Z")

    def around(self):
        s, t = self.screen, self.theme
        self.count()
        for step, y, fade in ((-2, 46, 0.35), (-1, 62, 0.2), (1, 202, 0.2), (2, 218, 0.35)):
            self.wipe(LEFT, y, INNER, 8)
            s.center(y, short(self.near(step), LINE_CHARS), mix(t.text, t.back, fade), self.behind)
        self.wipe(10, self.SIGN_Y + 6, 220, self.SIGN_HEIGHT - 12)
        name = plain(self.games[self.selected].title)
        lines = split_lines(name, 13, 4)
        if not name.endswith(lines[-1]):
            lines[-1] = lines[-1][:11].rstrip() + ".."
        y = self.SIGN_Y + self.SIGN_HEIGHT // 2 + 1 - 9 * len(lines)
        for index, line in enumerate(lines):
            x = (WIDTH - len(line) * 16) // 2
            self.text(x + 2, y + index * 19 + 2, line, 0, None, 2)
            self.text(x, y + index * 19, line, 0xFFFFFF, None, 2)
        self.info_centered(180, t.title)


class CloseUp(Centered):
    """The picture fills the screen, at twice its size, and shows through the bands behind the names."""
    TOP, BOTTOM = 38, 204
    SHADE = 0.74

    def paint(self):
        self.behind = None
        self.edges()

    def edges(self):
        for y in (self.TOP, self.BOTTOM - 2):
            self.screen.fill(0, y, WIDTH, 2, self.theme.frame_color)

    def list_page(self, games, selected, tabs, tab):
        self.open_page(games, selected, tabs, tab)
        self.draw_picture()

    def draw_picture(self):
        """Makes the page anew: the picture is behind everything else."""
        s, picture = self.screen, self.load_picture()
        if picture:
            s.double_image(*picture, [mix(color, self.theme.back, self.SHADE) for color in picture[0]], self.TOP, self.BOTTOM)
        else:
            s.clear(self.theme.back)
            s.center(116, "NO PICTURE", self.theme.info)
        self.edges()
        self.page = s.copy()
        self.tab_heading()
        self.around()

    def around(self):
        self.count()
        for step in range(-2, 3):
            self.row(LEFT, 208 + (step + 2) * 14, INNER, short(self.near(step), self.name_chars), step == 0)
        self.info(282)


LAYOUTS = {"list": List, "showcase": Showcase, "letters": Letters, "numbers": Numbers, "marquee": Marquee, "closeup": CloseUp}
