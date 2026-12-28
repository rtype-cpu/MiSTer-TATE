"""Where things go on the screen. A layout draws with any theme from looks/.

Browser in menu.py calls list_page for a whole page, move when the stick picks another game in it, and settled once the
stick has stopped, when the game's picture is worth reading.

There are two sizes: 240x320 for a CRT, and 360x640 for an HDMI screen turned on its side. SIZES has the places that all
layouts share, and each layout adds its own in crt and tall. fit makes them all attributes of the layout.
"""
import math
import time

import games as game_list
from pictures import HDMI_LARGE
from theme import mix

SIZES = {
    (240, 320): dict(
        name="crt", left=8, inner=224, head_y=24, head_scale=1, count_y=24, help_y=274,
        row_height=14, row_step=15, tab_y=38, tab_width=53, tab_height=12, tab_step=57,
        letters_head_y=57, letters_y=72, letter_scale=2,
        tile_width=34, tile_height=28, tile_step_x=38, tile_step_y=37,
        message_y=118, message_height=74, message_scale=1, message_text_y=36, question_y=104,
        picture_size=(120, 160)),
    (360, 640): dict(
        name="tall", left=16, inner=328, head_y=20, head_scale=2, count_y=24, help_y=607,
        row_height=15, row_step=16, tab_y=46, tab_width=76, tab_height=16, tab_step=84,
        letters_head_y=96, letters_y=140, letter_scale=3,
        tile_width=48, tile_height=56, tile_step_x=56, tile_step_y=72,
        message_y=262, message_height=100, message_scale=2, message_text_y=54, question_y=236,
        picture_size=(192, 256))}
TYPES = ("ALL", None), ("SHMP", "shoot"), ("ACT", "act"), ("PUZ", "puzzle")
LONG_NAMES = {"ALL": "ALL GAMES", "SHMP": "SHOOTERS", "ACT": "ACTION", "PUZ": "PUZZLE"}
TILE_COLUMNS = 6
BUTTON = 13                 # a round button's size, with its letter in the middle
ARROW = 13                  # the size of the boxed arrows beside the page number
FLASH = 0.12                # seconds an arrow is lit after a push
BUTTON_EDGE = 4, 2, 1, 1, 0, 0, 0, 0, 0, 1, 1, 2, 4


def split_lines(title, chars, most=2):
    """Splits a long title at spaces, so that the version in brackets stays readable. The last line is filled up."""
    lines = []
    while len(title) > chars and len(lines) < most - 1:
        cut = title.rfind(" ", 0, chars + 1)
        if cut < 1:
            cut = chars
        lines.append(title[:cut])
        title = title[cut:].strip()
    return lines + [title[:chars]]


def whole_lines(title, chars, most=2):
    """Like split_lines, but nothing is cut in the middle: from a title that is too long the brackets at its end go first, then words."""
    rest = title
    while rest:
        lines = split_lines(rest, chars, len(rest))
        if len(lines) <= most and rest.count("(") <= rest.count(")"):
            return lines
        bracket = "(" in rest and (rest.endswith(")") or rest.count("(") > rest.count(")"))
        rest = rest[:rest.rfind("(") if bracket else rest.rfind(" ") + 1].rstrip(" -:,&/")
    return split_lines(title, chars, most)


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
    stick_tabs = False          # left and right step through the tabs, not the pages
    crt = tall = {}

    def __init__(self, screen, theme, pictures):
        self.screen, self.theme, self.pictures = screen, theme, pictures
        self.shown = self.columns = None
        self.games, self.selected, self.tabs, self.tab = [], 0, [], 0
        self.lit, self.lit_until = None, math.inf       # the arrow that is lit: "left" or "right"
        self.fit()

    def fit(self):
        """Takes the places for the screen's size and paints what never changes. The screen has new columns when its size or scale changed."""
        if self.columns is self.screen.columns:
            return
        self.columns = self.screen.columns
        self.size = self.screen.width, self.screen.height
        self.listed = False         # the screen shows the list page
        self.arrange()
        self.behind = self.theme.back
        self.theme.paint(self.screen)
        self.empty = self.screen.copy()
        self.paint()
        self.page = self.screen.copy()

    def arrange(self):
        vars(self).update(SIZES[self.size])
        vars(self).update(getattr(self, self.name))
        self.right_end = self.left + self.inner
        self.line_chars = self.inner // 8

    @property
    def name_chars(self):
        return self.line_chars - 1

    def groups(self, games):
        """[(tab name, its games)], what button B steps through."""
        tabs = [(name, chosen) for name, chosen in (
            (name, [game for game in games if type in (None, game.type)]) for name, type in TYPES) if chosen]
        return tabs if len(tabs) > 1 else [("ALL", games)]

    def paint(self):
        """What never changes on the list page."""
        self.head("TATE ARCADE")

    def open_page(self, games, selected, tabs, tab):
        self.games, self.selected, self.tabs, self.tab = games, selected, tabs, tab
        self.screen.restore(self.page)
        self.listed = True
        self.hints()
        self.draw_arrows()

    def hints(self):
        """What the controls do on the list page."""
        self.help("START:PLAY", "A-Z")

    # Parts of a page

    def text(self, x, y, text, color, background=None, scale=1):
        self.screen.text(x, y, text, color, background, scale)

    def head(self, text):
        self.text(self.left, self.head_y, text, self.theme.head, None, self.head_scale)

    def right(self, y, text, color, background=None):
        self.text(self.right_end - len(text) * 8, y, text, color, background)

    def help(self, left, a):
        """The line at the bottom. a: what button A does. B is there when there are categories."""
        self.text(self.left, self.help_y, left, self.theme.help)
        end = self.right_end
        if len(self.tabs) > 1:
            end = self.key(end, "B", "CATEGORY")
            end -= (end - self.left - len(left + a) * 8 - BUTTON - 4) // 2
        self.key(end, "A", a)

    def key(self, end, button, text):
        """A button and what it does, on the bottom line, up to end. Returns where it begins."""
        start = end - len(text) * 8 - BUTTON - 4
        self.button(start, self.help_y, button)
        self.text(start + BUTTON + 4, self.help_y, text, self.theme.help)
        return start

    def button(self, x, y, name, scale=1):
        """A round button. y is the line of the text beside it."""
        for row, edge in enumerate(BUTTON_EDGE):
            self.screen.fill(x + edge * scale, y + (row - 3) * scale, (BUTTON - 2 * edge) * scale, scale, self.theme.chosen)
        self.text(x + 3 * scale, y, name, self.theme.chosen_text, None, scale)

    def wipe(self, x, y, width, height):
        self.screen.restore(self.page, x, y, width, height)

    def row(self, x, y, width, text, chosen, centered=False):
        self.wipe(x, y, width, self.row_height)
        self.row_text(x, y, width, text, chosen, centered)

    def row_text(self, x, y, width, text, chosen, centered=False):
        if chosen:
            self.theme.bar(self.screen, x, y, width, self.row_height)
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
            if self.name == "tall" and name != "ALL":
                name = LONG_NAMES[name]
            self.tile(self.left + index * self.tab_step, self.tab_y, self.tab_width, self.tab_height, name, index == self.tab,
                      self.theme.tab_text)

    def head_right(self, text):
        self.wipe(self.right_end - 72, self.count_y, 72, 8)
        self.right(self.count_y, text, self.theme.count)

    def count(self):
        self.head_right("%d/%d" % (self.selected + 1, len(self.games)))

    # The arrows for the stick's left and right

    def place(self):
        """(where in the list, out of how many), between the arrows."""
        return self.selected + 1, len(self.games)

    def place_width(self):
        return len("%d/%d" % ((self.place()[1],) * 2)) * 8

    def draw_place(self):
        width, end = self.place_width(), self.right_end - ARROW - 4
        text = "%d/%d" % self.place()
        self.wipe(end - width, self.count_y, width, 8)
        self.text(end - (width + len(text) * 8) // 2, self.count_y, text, self.theme.count)

    def arrows(self):
        """Where the arrows are: (x of the left one, x of the right one, y, size)."""
        right = self.right_end - ARROW
        return right - self.place_width() - 8 - ARROW, right, self.count_y - 3, ARROW

    def draw_arrows(self):
        for way in ("left", "right"):
            self.draw_arrow(way)

    def draw_arrow(self, way):
        left, right, y, size = self.arrows()
        x, lit = left if way == "left" else right, way == self.lit
        self.wipe(x, y, size, size)
        (self.theme.bar if lit else self.theme.tile_back)(self.screen, x, y, size, size)
        width = (size + 2) // 3
        x, y = x + (size - width) // 2, y + size // 2
        for column in range(width):
            half = column if way == "left" else width - 1 - column
            self.screen.fill(x + column, y - half, 1, 2 * half + 1, self.theme.chosen_text if lit else self.theme.tab_text)

    def flash(self, way):
        """Lights an arrow for a moment. flash_end puts it out."""
        old, self.lit, self.lit_until = self.lit, way, time.monotonic() + FLASH
        if old != way:
            self.draw_arrow(way)
            if old:
                self.draw_arrow(old)

    def flash_left(self):
        return max(0, self.lit_until - time.monotonic())

    def flash_end(self):
        if self.lit and not self.flash_left():
            old, self.lit, self.lit_until = self.lit, None, math.inf
            if self.listed:
                self.draw_arrow(old)

    def tab_heading(self):
        """The name of the chosen tab, for layouts with no room for tabs. Returns where it ends."""
        name = self.tabs[self.tab]
        text = "TATE ARCADE" if name == "ALL" else LONG_NAMES[name]
        self.wipe(self.left, self.head_y - 3 * self.head_scale, (92 + BUTTON) * self.head_scale, BUTTON * self.head_scale)
        self.head(text)
        return self.left + (len(text) * 8 + 4) * self.head_scale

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
        self.wipe(self.left, y, self.inner, 8)
        self.text(self.left, y, self.about(self.line_chars - len(players) - 1), self.theme.info, self.behind)
        self.right(y, players, self.theme.info, self.behind)

    def info_centered(self, y, color):
        game = self.games[self.selected]
        self.wipe(self.left, y, self.inner, 8)
        players = "  " + game.players + "P" if game.players else ""
        self.screen.center(y, self.about(self.line_chars - len(players)) + players, color, self.behind)

    # Pictures

    picture_place = None

    def settled(self, game):
        if self.shown != game.picture:
            self.shown = game.picture
            if self.pictures.zip:
                self.draw_picture()

    def load_picture(self):
        return self.pictures.load(self.shown, *self.picture_size) if self.shown else None

    def draw_picture(self):
        if not self.picture_place:
            return
        (x, y), (width, height) = self.picture_place, self.picture_size
        picture = self.load_picture()
        if picture:
            self.screen.image(x, y, *picture, height)
        else:
            self.wipe(x, y, width, height)
            self.text(x + (width - 80) // 2, y + height // 2 - 4, "NO PICTURE", self.theme.info)

    def framed_picture(self):
        (x, y), (width, height) = self.picture_place, self.picture_size
        self.theme.frame(self.screen, x - 2, y - 2, width + 4, height + 4)
        self.draw_picture()

    # The other pages

    def clear_page(self):
        self.listed = False
        self.screen.restore(self.empty)

    def letter_page(self, first, selected, tabs, tab):
        """selected: the letter's position, None while the stick is on the tabs."""
        s = self.screen
        self.tabs, self.tab = tabs, tab
        self.clear_page()
        self.head("TATE ARCADE")
        if len(tabs) > 1:
            self.tab_line()
        s.center(self.letters_head_y, "PICK A CATEGORY" if selected is None else "PICK A LETTER", self.theme.text)
        for position in range(len(game_list.LETTERS)):
            self.letter_tile(first, position, position == selected)
        self.help("STICK:MOVE", "GO")

    def letter_tile(self, first, position, selected):
        letter = game_list.LETTERS[position]
        x = self.left + position % TILE_COLUMNS * self.tile_step_x
        y = self.letters_y + position // TILE_COLUMNS * self.tile_step_y
        self.screen.restore(self.empty, x, y, self.tile_width, self.tile_height)
        self.tile(x, y, self.tile_width, self.tile_height, letter, selected,
                  self.theme.text if letter in first else self.theme.faint, self.letter_scale)

    def message(self, heading, text, hint=""):
        """A page with a heading and the title of a game, and with a hint in a line of its own at the bottom."""
        self.notice(self.message_y, self.message_height + (16 if hint else 0), heading, self.message_scale,
                    self.message_text_y, split_lines(text.upper(), self.line_chars - 2), 12)
        if hint:
            self.screen.center(self.message_y + self.message_height - 6, hint, self.theme.info)

    def loading(self, text, step, hint):
        """The page of a game that starts. step: what is going on. progress fills the bar below it."""
        self.notice(self.message_y, self.message_height + 48, "LOADING", self.message_scale,
                    self.message_text_y, whole_lines(text.upper(), self.line_chars - 2), 12)
        self.screen.center(self.message_y + self.message_height - 8, step, self.theme.text)
        self.screen.center(self.message_y + self.message_height + 28, hint, self.theme.info)
        self.filled = 0
        x, y, width, height = self.gauge
        self.screen.frame(x - 4, y - 4, width + 8, height + 8, self.theme.info)

    @property
    def gauge(self):
        return self.left + 16, self.message_y + self.message_height + 10, self.inner - 32, 6

    def progress(self, share):
        """Returns True when there is something new to show."""
        x, y, width, height = self.gauge
        filled = int(width * share)
        if filled <= self.filled:
            return False
        self.screen.fill(x + self.filled, y, filled - self.filled, height, self.theme.warning)
        self.filled = filled
        return True

    def question(self, heading, lines):
        self.notice(self.question_y, 40 + 14 * len(lines), heading, 1, 38, lines, 14)

    def notice(self, y, height, heading, scale, first_line, lines, step):
        s = self.screen
        self.clear_page()
        self.theme.frame(s, self.left, y, self.inner, height)
        s.center(y + 16, heading, self.theme.warning, None, scale)
        for line, text in enumerate(lines):
            s.center(y + first_line + line * step, text, self.theme.text)


class Paged(Layout):
    """A page of games that stays while the stick moves in it."""

    def place(self):
        return self.selected // self.page_size + 1, (len(self.games) - 1) // self.page_size + 1

    @property
    def name_width(self):
        return self.list_width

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
        self.selected = selected
        if selected in page:
            self.game_row(old)
            self.game_row(selected)
        else:
            page = self.games_on_page()
            for index in page:
                self.game_row(index)
            for place in range(len(page), self.page_size):
                self.wipe(self.left, self.list_y + place * self.row_step, self.name_width, self.row_height)
        self.details()


class List(Paged):
    """A tab for each category, and the picture beside the names, or above them on a tall screen."""
    crt = dict(page_size=11, picture_place=(110, 60), list_y=58, list_width=97, title_y=229, info_y=253)
    tall = dict(page_size=13, picture_place=(84, 72), list_y=388, list_width=328, title_y=342, info_y=368)
    tall_plain = dict(page_size=30, list_y=118, title_y=72, info_y=98)

    def heading(self):
        self.tab_line()
        if self.pictures.zip:
            self.framed_picture()

    def open_page(self, *page):
        self.arrange()
        if not self.pictures.zip:
            vars(self).update(self.tall_plain if self.name == "tall" else {"list_width": self.inner})
        super().open_page(*page)

    def game_row(self, index):
        self.row(self.left, self.list_y + index % self.page_size * self.row_step, self.name_width,
                 short(self.games[index].title, self.name_chars), index == self.selected)

    def left_out(self, room):
        """Nothing: the whole title is below the names, or above them on a tall screen."""
        return ""

    def details(self):
        self.draw_place()
        self.wipe(self.left, self.title_y, self.inner, 19)
        for line, text in enumerate(split_lines(self.games[self.selected].title.upper(), self.line_chars)):
            self.text(self.left, self.title_y + line * 11, text, self.theme.title, self.behind)
        self.info(self.info_y)


class Numbers(Paged):
    """A numbered list like an x-in-1 board's. No pictures, so the names have more room."""
    crt = dict(page_size=13, list_y=55, list_width=224, info_y=254)
    tall = dict(page_size=32, list_y=70, list_width=328, info_y=587)

    @property
    def digits(self):
        return max(3, len(str(len(self.games))))

    @property
    def name_chars(self):
        return self.line_chars - 2 - self.digits

    def paint(self):
        """Nothing: the heading changes with the tab."""

    def heading(self):
        self.tab_line()
        self.head("%d IN 1" % len(self.games))

    def game_row(self, index):
        y, chosen = self.list_y + index % self.page_size * self.row_step, index == self.selected
        number = "%0*d" % (self.digits, index + 1)
        self.row(self.left, y, self.inner, " " * (self.digits + 1) + short(self.games[index].title, self.name_chars), chosen)
        self.text(self.left + 1, y + 3, number, *self.row_colors(chosen, self.theme.title))

    def details(self):
        self.draw_place()
        self.info(self.info_y)


class Letters(Paged):
    """All letters on top: left and right change the letter, up and down the game."""
    letter_columns = 0
    stick_tabs = True
    crt = dict(page_size=9, picture_place=(110, 100), list_y=98, list_width=97, letter_step_x=25, letter_step_y=19,
               letter_width=24, letter_height=17)
    tall = dict(page_size=28, picture_place=(152, 142), list_y=140, list_width=130, letter_step_x=37, letter_step_y=30,
                letter_width=32, letter_height=26, info_y=592)
    COLUMNS = 9

    def groups(self, games):
        return [(letter, [game for game in games if game.letter == letter]) for letter in game_list.first_of_each_letter(games)]

    def paint(self):
        self.head("TATE ARCADE")
        self.text(self.left, self.help_y, "START:PLAY", self.theme.help)
        self.right(self.help_y, "LETTER", self.theme.help)

    def arrows(self):
        right = self.right_end - 6 * 8 - 4 - ARROW
        return right - 2 - ARROW, right, self.help_y - 3, ARROW

    def hints(self):
        """Nothing: what the controls do is the same for all letters."""

    def heading(self):
        now = self.tabs[self.tab]
        self.head_right("%s:%d" % (now, len(self.games)))
        for index, letter in enumerate(game_list.LETTERS):
            self.tile(self.left + index % self.COLUMNS * self.letter_step_x, self.tab_y + index // self.COLUMNS * self.letter_step_y,
                      self.letter_width, self.letter_height, letter, letter == now,
                      self.theme.text if letter in self.tabs else self.theme.faint, self.head_scale)
        if self.pictures.zip:
            self.framed_picture()

    @property
    def name_width(self):
        return self.list_width if self.pictures.zip else self.inner

    def game_row(self, index):
        self.row(self.left, self.list_y + index % self.page_size * self.row_step, self.name_width,
                 short(self.games[index].title, self.name_chars), index == self.selected)

    def details(self):
        game = self.games[self.selected]
        year = (game.year + " " + (game.players and game.players + "P")).strip()
        if self.name == "tall":
            if self.pictures.zip:
                self.beside(game, year)
            else:
                self.info(self.info_y)
            return
        self.wipe(self.left, 240, 96, 20)
        rest = self.left_out(24)
        for line, text in enumerate((rest[:12], rest[12:]) if rest else (year, game.maker.upper()[:12])):
            self.text(self.left, 240 + line * 12, text, self.theme.info, self.behind)

    def beside(self, game, year):
        """The game's full name in large letters, below the picture."""
        x, y, room = self.picture_place[0], 412, 12
        self.wipe(x, y, self.right_end - x, 176)
        name, _, version = game.title.upper().partition(" (")
        for line in split_lines(name, room, 5):
            self.text(x, y, line, self.theme.title, self.behind, 2)
            y += 20
        for line in split_lines("(" + version, 2 * room, 3) if version else ():
            self.text(x, y + 4, line, self.theme.title, self.behind)
            y += 12
        self.text(x, y + 10, year, self.theme.info, self.behind)
        self.text(x, y + 22, game.maker.upper()[:2 * room], self.theme.info, self.behind)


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

    def passing_rows(self, distance, centered=False):
        """The chosen game's name with the ones around it."""
        self.wipe(self.left, self.list_y, self.inner, 2 * self.side * distance + self.row_height)
        for index, step in enumerate(range(-self.side, self.side + 1)):
            self.row_text(self.left, self.list_y + index * distance, self.inner, short(self.near(step), self.name_chars), step == 0, centered)


class Showcase(Centered):
    """The picture in the middle, with full names below."""
    crt = dict(picture_place=(60, 40), info_y=207, list_y=218, side=1, arrow_places=(18, 204), arrow_y=111, arrow_size=18)
    tall = dict(picture_place=(36, 52), picture_size=HDMI_LARGE["showcase"], info_y=452, list_y=472, side=3,
                arrow_places=(5, 331), arrow_y=232, arrow_size=24)

    def paint(self):
        """Nothing: the heading changes with the tab."""

    def heading(self):
        self.tab_heading()
        self.framed_picture()

    def arrows(self):
        return (*self.arrow_places, self.arrow_y, self.arrow_size)

    def around(self):
        self.count()
        self.info_centered(self.info_y, self.theme.info)
        self.passing_rows(self.row_step, True)


class Marquee(Centered):
    """One game at a time on a lit sign, with its whole name. No pictures."""
    name_chars = 4 * 13
    crt = dict(sign_x=4, sign_y=80, sign_height=90, sign_scale=2, sign_step=19, start_y=244, start_scale=2, info_y=180, name_scale=1,
               names=((-2, 46, 0.35), (-1, 62, 0.2), (1, 202, 0.2), (2, 218, 0.35)))
    tall = dict(sign_x=4, sign_y=210, sign_height=148, sign_scale=3, sign_step=30, start_y=560, start_scale=3, info_y=376, name_scale=2,
                names=((-4, 56, 0.35), (-3, 94, 0.3), (-2, 132, 0.2), (-1, 170, 0.1), (1, 404, 0.1), (2, 442, 0.2), (3, 480, 0.3), (4, 518, 0.35)))

    def paint(self):
        s, t, x, y, height = self.screen, self.theme, self.sign_x, self.sign_y, self.sign_height
        width = s.width - 2 * x
        self.head("TATE ARCADE")
        s.fill(x, y, width, height, t.chosen)
        s.fill(x + 4, y + 4, width - 8, height - 8, 0)
        bands = range(y + 6, y + height - 6, 4)
        colors = [mix(*t.sign, min(1, abs(line + 2 - y - height / 2) / (height / 2 - 5))) for line in bands]
        for line, color in zip(bands, colors):
            s.fill(x + 6, line, width - 12, 4, color)
        self.sign_colors = [*colors, 0, 0xFFFFFF]
        self.sign_column = bytes(band for band in range(len(colors)) for _ in range(4))
        for bulb in range(x + 10, x + width - 6, 12):
            for line in (y + 1, y + height - 3):
                s.fill(bulb, line, 4, 2, 0xFFFFFF)
        s.center(self.start_y, "PRESS START", t.title, self.behind, self.start_scale)

    def hints(self):
        self.help(LONG_NAMES[self.tabs[self.tab]], "A-Z")

    def heading(self):
        self.widths = dict.fromkeys(self.names, 0)
        self.sign_width = self.sign_lines = 0

    def around(self):
        self.draw_place()
        for place in self.names:
            self.passing_name(place)
        name = plain(self.games[self.selected].title)
        lines = split_lines(name, 13, 4)
        if not name.endswith(lines[-1]):
            lines[-1] = lines[-1][:11].rstrip() + ".."
        self.sign(lines)
        self.info_centered(self.info_y, self.theme.title)

    def passing_name(self, place):
        """A name above or below the sign, over the one that was there."""
        step, y, fade = place
        height = 8 * self.name_scale
        letters = self.screen.marks(short(self.near(step), self.line_chars // self.name_scale), self.name_scale, height)
        width = max(len(letters) // height, self.widths[place])
        self.widths[place] = len(letters) // height
        if not width:
            return
        around = bytes((width * height - len(letters)) // 2)
        self.screen.image((self.screen.width - width) // 2, y, (self.behind, mix(self.theme.text, self.theme.back, fade)),
                          around + letters + around, height)

    def sign(self, lines):
        """The chosen name with a shadow on the sign's colors, over the one that was there. Each byte of a large number is a pixel."""
        size, step, shadow = 8 * self.sign_scale, self.sign_step, 2
        count, longest = len(lines), max(map(len, lines)) * size
        most, width = max(count, self.sign_lines), max(longest, self.sign_width) + 2 * shadow
        height = step * most - step + size + shadow
        self.sign_lines, self.sign_width = count, longest
        letters = 0
        for index, line in enumerate(lines):
            x, y = (width - len(line) * size) // 2, step // 2 * (most - count) + index * step
            letters |= int.from_bytes(self.screen.marks(line, self.sign_scale, height), "little") << 8 * (x * height + y)
        shade = letters << 8 * (shadow * height + shadow)
        top = self.sign_height // 2 + 1 - step // 2 * most
        behind = int.from_bytes(self.sign_column[top - 6:top - 6 + height] * width, "little")
        black = len(self.sign_colors) - 2
        pixels = behind & ~((letters | shade) * 255) | (shade & ~letters) * black | letters * (black + 1)
        self.screen.image((self.screen.width - width) // 2, self.sign_y + top, self.sign_colors, pixels.to_bytes(width * height, "little"), height)


class CloseUp(Centered):
    """The picture fills the screen and shows through the bands behind the names. What a tall screen has left above and
    below the picture is its mirror image."""
    crt = dict(top=38, bottom=204, picture_y=0, picture_size=(240, 320), side=2, list_y=208, list_step=14, info_y=282, shade_above=0.74)
    tall = dict(top=44, bottom=478, picture_y=44, picture_size=HDMI_LARGE["closeup"], side=3, list_y=484, list_step=16, info_y=607, shade_above=0.92)
    SHADE = 0.74

    def paint(self):
        self.behind = None
        self.drawn = False          # the picture that the page has
        self.shades = {share: [[mix(level << shift, self.theme.back & 255 << shift, share) for level in range(256)] for shift in (16, 8, 0)]
                       for share in {self.shade_above, self.SHADE}}

    def edges(self):
        for y in (self.top, self.bottom - 2):
            self.screen.fill(0, y, self.screen.width, 2, self.theme.frame_color)

    def list_page(self, games, selected, tabs, tab):
        self.games, self.selected, self.tabs, self.tab = games, selected, tabs, tab
        self.draw_picture()

    def draw_picture(self):
        """Makes the page anew when its picture changed: the picture is behind everything else."""
        s, picture = self.screen, self.load_picture()
        if picture is not self.drawn:
            self.paint_picture(picture)
            self.drawn, self.page = picture, s.copy()
        elif not self.listed:
            s.restore(self.page)
        self.listed = True
        after = self.tab_heading()
        if len(self.tabs) > 1:
            self.button(after, self.head_y, "B", self.head_scale)       # no line at the bottom to say it
        self.draw_arrows()
        self.around()

    def paint_picture(self, picture):
        s = self.screen
        if picture:
            palette, columns = picture[0], self.mirrored(picture[1])
            shaded = {share: [red[color >> 16] | green[color >> 8 & 255] | blue[color & 255] for color in palette]
                      for share, (red, green, blue) in self.shades.items()}
            for first, last, colors in ((0, self.top, shaded[self.shade_above]), (self.top, self.bottom, palette),
                                        (self.bottom, s.height, shaded[self.SHADE])):
                s.image(0, first, colors, b"".join([column[first:last] for column in columns]), last - first)
        else:
            s.clear(self.theme.back)
            s.center((self.top + self.bottom) // 2 - 5, "NO PICTURE", self.theme.info)
        self.edges()

    def mirrored(self, pixels):
        """The picture's columns, as long as the screen is high."""
        height = self.picture_size[1]
        above, below = self.picture_y, self.screen.height - self.picture_y - height
        columns = [pixels[start:start + height] for start in range(0, len(pixels), height)]
        return [column[:above][::-1] + column + column[height - below:][::-1] for column in columns] if above or below else columns

    def around(self):
        self.draw_place()
        self.passing_rows(self.list_step)
        self.info(self.info_y)


LAYOUTS = {"list": List, "showcase": Showcase, "letters": Letters, "numbers": Numbers, "marquee": Marquee, "closeup": CloseUp}
