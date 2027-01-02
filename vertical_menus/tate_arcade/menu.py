"""TATE Arcade: the game list. MiSTer, as the locked-down MiSTer_kiosk, starts the games; this only picks them."""
import configparser
import errno
import fcntl
import importlib
import json
import math
import os
import sys
import time
import xml.etree.ElementTree as ET

import games as game_list
import layouts
from attract import Attract, setup_runs
from camera import Camera
from controls import Controls
from dark import Dark
from pictures import Pictures
from screen import Screen, ScreenError

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(HERE))      # romfiles.py, the setup script's
OPENER = os.path.join(os.path.dirname(os.path.dirname(HERE)), "TATE_Arcade.sh")      # the entry in MiSTer's Scripts menu that opens this list
COMMANDS = "/dev/MiSTer_cmd"
CORE_NAME = "/tmp/CORENAME"
UNLOCK = "/tmp/kiosk_unlock"
LEFT = "left"                               # in that file: somebody left the list, which still runs
LAST_GAME = "/tmp/kiosk_last_game"
SETTINGS = "/tmp/kiosk_settings"            # the settings of the list that runs, for the setup script
TURNED_GAME = "/tmp/kiosk_turned_game"      # MiSTer_kiosk doesn't turn the picture of the game named in it
HDMI_SCREEN = "/tmp/kiosk_hdmi_screen"      # MiSTer_kiosk's note: "1" while an HDMI screen answers, else "0"
DIRECT_VIDEO = "/tmp/kiosk_direct_video"    # MiSTer_kiosk's note: "1" while the picture goes out as direct video, else "0"
PICTURE = "/tmp/kiosk_picture"               # MiSTer_kiosk's note: the framebuffer's size in the menu. With it the list may be drawn behind a game
ALIVE = "/tmp/kiosk_alive"                  # tells MiSTer_kiosk that the list doesn't hang: it opens MiSTer's menu when this stands still
VOLUME = "/tmp/kiosk_volume"                 # the game about to start and its volume, in steps of 6 dB, for MiSTer_kiosk
VOLUMES = "volumes.json"                    # the setup script's: {path in the games' folder: steps}
LOADING = "/tmp/kiosk_loading"              # asks MiSTer_kiosk to show our page while it copies the ROMs. It answers with two percentages
START_COIN = "/tmp/kiosk_start_coin"        # while it is there, MiSTer_kiosk puts a coin in when Start is pressed. The games that differ are in it
FRAMEBUFFER = "/sys/module/MiSTer_fb/parameters/mode"
KDSETMODE, KD_TEXT, KD_GRAPHICS = 0x4B3A, 0, 1
KDSKBMODE, K_UNICODE, K_OFF = 0x4B45, 3, 4
HOLD_START = 5              # seconds: MiSTer_kiosk ends a game once Start was held this long (HOLD_EXIT_MS)
HOLD_SHOW, HOLD_MENU = 4, 10    # seconds: Start held in the list tells what comes, then opens MiSTer's menu ("hold_menu")
LOAD_TIMEOUT = 8
ATTRACT_TIMEOUT = 20        # nobody waits for these games, and a large one takes longer
QUESTION_TIMEOUT = 20
SETTLE = 0.12
ALIVE_EVERY = 2
SCREEN_TRIES = 20
SIZE_TIMEOUT = 1
COPY_TIMEOUT = 60           # seconds without news of the copying
COPIED = 0.8                # how full the bar of LOADING ROMS is then. The rest is for the game's own start, which nobody can measure:
START_PACE = 3              # it fills more and more slowly, two thirds of it in so many seconds
LARGE = 6000000             # bytes of packed ROMs that take MiSTer more than a second to copy


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def send(command):
    """Gives MiSTer a command. Returns False while MiSTer is starting and nobody listens yet."""
    try:
        fd = os.open(COMMANDS, os.O_WRONLY | os.O_NONBLOCK)
    except OSError as error:
        if error.errno in (errno.ENXIO, errno.ENOENT):
            return False
        raise
    try:
        os.write(fd, (command + "\n").encode())
    finally:
        os.close(fd)
    return True


def alive(last=[-ALIVE_EVERY]):
    """Called wherever the list waits or works for long, never from a thread: a list that hangs has to stop calling it."""
    now = time.monotonic()
    if now - last[0] >= ALIVE_EVERY:
        last[0] = now
        try:
            with open(ALIVE, "w") as f:
                f.write("%d" % (now * 1000))
        except OSError as error:
            print("Could not write %s: %r" % (ALIVE, error), flush=True)


def starts_at_power_on():
    return not os.path.exists(os.path.join(HERE, "open.ini"))


def leave_list():
    """Opens MiSTer's menu. MiSTer_kiosk opens the list again after "Reboot" there when it finds LEFT and nothing else in the file."""
    with open(UNLOCK, "w") as f:
        f.write(LEFT if starts_at_power_on() else "")


def at_menu():
    return read(CORE_NAME) == "MENU"


def core_loaded():
    """When MiSTer last loaded a core. It writes this file each time, also when its menu follows its menu."""
    try:
        return os.stat(CORE_NAME).st_mtime_ns
    except OSError:
        return 0


def menu_size():
    """True while the framebuffer has the size of MiSTer's menu, False while a game has another one or MiSTer is setting it. None: this
    MiSTer_kiosk is from before it told the size, and shows the list only when asked."""
    note = read(PICTURE).split()[:2]
    return read(FRAMEBUFFER).split()[2:4] == note if note else None


def start_coins(on, coins):
    """coins: "set name:coins" or "set name:coins:how often Start is pressed" for each game that differs."""
    if on:
        with open(START_COIN + ".new", "w") as f:
            f.write("".join(game.replace(":", " ") + "\n" for game in coins.split()))
        os.replace(START_COIN + ".new", START_COIN)
    elif os.path.exists(START_COIN):
        os.remove(START_COIN)


def set_console(request, value):
    with open("/dev/tty1", "rb+", buffering=0) as tty:
        fcntl.ioctl(tty, request, value)


def console_mode(mode):
    """Graphics mode stops the text console drawing over the menu."""
    set_console(KDSETMODE, mode)


def console_keyboard(on):
    """Off keeps typed keys from the Linux login prompt behind the menu and the games."""
    set_console(KDSKBMODE, K_UNICODE if on else K_OFF)


class Browser:
    """What is selected, and how the stick and buttons change it."""

    def __init__(self, games, look, selected=0):
        self.look = look
        self.tabs = look.groups(games)
        self.places = [0] * len(self.tabs)
        self._open_tab(0)
        self.show(games[selected])

    def show(self, game):
        """Selects the game: on the open tab when it is there, else on the first tab that has it."""
        self.letter = None          # the one picked on the letter page, None: the list is shown
        self.on_tabs = False        # the stick is on the tabs of the letter page
        if game not in self.games:
            self.places[self.tab] = self.selected
            self._open_tab(next(tab for tab, (_, games) in enumerate(self.tabs) if game in games))
        self.selected = self.games.index(game)

    def name_pictures(self, details):
        """The setup can give games other pictures while the list runs."""
        for _, games in self.tabs:
            for game in games:
                game.name_picture(details)

    def _open_tab(self, tab):
        self.tab = tab
        self.games = self.tabs[tab][1]
        self.first = game_list.first_of_each_letter(self.games)
        self.selected = self.places[tab]

    def draw(self):
        if self.letter is None:
            self.look.list_page(self.games, self.selected, [name for name, _ in self.tabs], self.tab)
        else:
            self.look.letter_page(self.first, None if self.on_tabs else self.letter, [name for name, _ in self.tabs], self.tab)

    @property
    def pages(self):
        """The directions that change the whole page, so that a held stick repeats them slower."""
        return ("left", "right") if self.letter is None or self.on_tabs else ()

    def press(self, action):
        """Returns the game to start, if any."""
        if self.letter is None and action in ("left", "right"):
            self.look.flash(action)
        if self.letter is not None:
            self._press_letters(action)
        elif action == "start":
            return self.games[self.selected]
        elif action == "button" and self.look.letter_columns:
            self.letter = game_list.LETTERS.index(self.games[self.selected].letter)
            self.draw()
        elif action == "tab" and not self.look.stick_tabs:
            self._turn_tab(1)
        elif action in ("left", "right") and self.look.stick_tabs and len(self.tabs) > 1:
            self._turn_tab(1 if action == "right" else -1)
        else:
            step = {"up": -1, "down": 1, "left": -self.look.page_size, "right": self.look.page_size}.get(action)
            if step:
                self._select(step)
        return None

    def _turn_tab(self, step):
        if len(self.tabs) > 1:
            self.places[self.tab] = self.selected
            self._open_tab((self.tab + step) % len(self.tabs))
            self.draw()

    def settled(self):
        """The stick has been still for a moment."""
        if self.letter is None:
            self.look.settled(self.games[self.selected])

    def _select(self, step):
        old, last = self.selected, len(self.games) - 1
        new = old + step
        if not 0 <= new <= last:
            at_end = old == (last if step > 0 else 0)
            new = (0 if step > 0 else last) if at_end else (last if step > 0 else 0)
        self.selected = new
        self.look.move(new)

    def _press_letters(self, action):
        count, columns = len(game_list.LETTERS), self.look.letter_columns
        if action in ("start", "button"):
            if not self.on_tabs:
                self.selected = self.first.get(game_list.LETTERS[self.letter], self.selected)
            self.letter, self.on_tabs = None, False
            self.draw()
            return
        if action == "tab" or self.on_tabs and action in ("left", "right"):
            self._turn_tab(-1 if action == "left" else 1)
            return
        if self.on_tabs or action == "up" and self.letter < columns and len(self.tabs) > 1:
            if action == ("down" if self.on_tabs else "up"):
                self.on_tabs = not self.on_tabs
                self.draw()
            return
        step = {"up": -columns, "down": columns, "left": -1, "right": 1}.get(action)
        if not step:
            return
        old = self.letter
        if abs(step) == 1:
            self.letter = (old + step) % count
        elif 0 <= old + step < count:
            self.letter = old + step
        self.look.letter_tile(self.first, old, False)
        self.look.letter_tile(self.first, self.letter, True)


class Menu:
    def __init__(self, config, path):
        self.path, self.settings = path, read(path)
        with open(SETTINGS, "w", encoding="utf-8") as f:
            f.write(self.settings)
        pictures = Pictures(HERE, config.getboolean("pictures", True))
        self.hdmi = config.get("screen", "crt") == "hdmi"
        self.hdmi_too = config.getboolean("hdmi_too", False)        # drawn for a CRT, but the picture may be watched on HDMI
        self.screen = Screen(config.get("rotate", "cw"), self.hdmi)
        self.may_change = config.getboolean("direct_video_auto", False)     # MiSTer picks direct video or not each time it loads a core
        self.direct = ""                    # what it picked for this visit
        self.size = ""                      # of the framebuffer, for this visit
        theme = importlib.import_module("looks." + config.get("look", "neon")).Look()
        self.look = layouts.LAYOUTS[config.get("layout", "list")](self.screen, theme, pictures)
        self.controls = Controls(config.get("repeat", "normal"))
        self.hold_menu = config.getboolean("hold_menu", False)
        if self.hold_menu:
            self.controls.hold_after = HOLD_SHOW
        start_coins(config.getboolean("start_coin", False), config.get("coins", ""))
        self.camera = Camera(pictures, self.screen.clockwise)
        self.dark = Dark(setup_runs)
        self.no_screen = self.loaded = 0
        self.started = False
        place, alternates = config["games"], config.getboolean("alternates", False)
        self.copies = None      # the games are in a menu folder
        if os.path.isfile(place):
            from copies import Copies       # here: it needs the setup script's part of it, a menu folder doesn't
            self.copies = Copies(place)
        self.folder = self.copies.list["folder"] if self.copies else place
        paths = self.copies.paths(alternates) if self.copies else game_list.in_folder(place, alternates)
        games = game_list.load(paths, pictures.details())
        if not games:
            raise SystemExit("No games in " + place)
        paths = [game.path for game in games]
        last = read(LAST_GAME)
        selected = paths.index(last) if last in paths else 0
        self.browser = Browser(games, self.look, selected)
        self.playing = games[selected]      # the game on the screen, or the last one that was
        self.back = False                   # a game was up since the list was
        self.current = None                 # what is_listed() read last
        self.behind = None                  # the game whose place in the list is drawn behind it, for when it is left
        self.attract = Attract(config, games, lambda game: self.is_listed(game) and self.check_roms(game, self.all_there))
        if not at_menu():
            self.attract.go_on()

    def run(self):
        try:
            while True:
                alive()
                unlocked = os.path.exists(UNLOCK)
                console_keyboard(unlocked)
                if unlocked:
                    self.attract.end()
                    self.leave_console()
                if at_menu():
                    for note in (TURNED_GAME, VOLUME):
                        if os.path.exists(note):
                            os.remove(note)
                    self.camera.finish()
                    if not unlocked:
                        self.visit()
                else:
                    self.watch_game()
                    if not unlocked:
                        self.draw_behind()
                time.sleep(0.1 if self.behind or not self.loaded or self.no_screen else 0.3)
        finally:
            self.leave_console()
            console_keyboard(True)

    def draw_behind(self):
        """Draws the list while a game is up. MiSTer_kiosk shows it as soon as the menu is loaded, long before it takes commands again."""
        if self.behind is self.playing or not menu_size():
            return
        try:
            self.screen.open(layouts.SIZES, self.look.theme.back)
            self.look.fit()
            console_mode(KD_GRAPHICS)
            self.behind = self.playing
            self.browser.show(self.playing)
            self.browser.draw()
            self.browser.settled()
            self.screen.show()
        except (ScreenError, OSError) as error:
            print("Could not draw behind the game: %r" % error, flush=True)
            self.behind = self.playing      # once is enough: the list is drawn when it is back
        finally:
            self.screen.close()

    def draw_page_behind(self, game):
        """Draws the loading page while the game before it is still up. Returns False when it can't."""
        if not self.behind or not menu_size():
            return False
        self.behind = "page"        # no game: the list is drawn over it once one runs
        try:
            self.screen.open(layouts.SIZES, self.look.theme.back)
            self.look.fit()
            self.loading_page(game, "READING FILES")
            return True
        except (ScreenError, OSError) as error:
            print("Could not draw behind the game: %r" % error, flush=True)
            return False

    def leave_console(self):
        if self.behind:
            self.behind = None
            console_mode(KD_TEXT)

    def still_here(self):
        """MiSTer's menu is the one of this visit. When it is loaded again, its picture goes out another way or has another size (a
        screen was plugged in or switched on), the screen has to be asked for again."""
        return at_menu() and core_loaded() == self.loaded and read(FRAMEBUFFER) == self.size and not (self.may_change and read(DIRECT_VIDEO) != self.direct)

    def visit(self):
        """One stay in the menu, until a game starts, MiSTer loads its menu again or the operator unlocks MiSTer. After a load
        MiSTer has read MiSTer.ini again: when Install changed the settings, start.sh starts this program again with them."""
        before, self.loaded = self.loaded, core_loaded()
        if before not in (0, self.loaded) and read(self.path) not in ("", self.settings):
            raise SystemExit
        if not self.take_screen():
            return
        self.attract.at_list()
        if self.back:
            self.back = False
            self.browser.show(self.playing)
        self.controls.open()
        try:
            self.browser.draw()
            self.browser.settled()
            self.screen.show()
            moved = False
            if read(DIRECT_VIDEO) != "1":       # there the picture comes from the scaler, which shows the list whatever the menu's core does
                self.dark.begin()
            while self.still_here() and not os.path.exists(UNLOCK):
                alive()
                self.dark.look(self.screen)
                self.controls.stick.pages = self.browser.pages
                actions = self.controls.wait(min(SETTLE if moved else 0.3, self.look.flash_left()))
                self.look.flash_end()
                if self.controls.start_held() >= HOLD_SHOW:
                    self.leave_by_start()
                    moved = False
                    continue
                if moved and not actions:
                    self.browser.settled()
                elif not actions and self.look.pictures.renew():
                    self.browser.name_pictures(self.look.pictures.details())
                    self.browser.draw()
                moved = bool(actions)
                if actions or self.controls.start_held():
                    self.attract.at_list()
                elif self.attract.due():
                    game = self.attract.next_game(self.playing)
                    if game:
                        self.start(game, attract=True)
                for action in actions:
                    if action == "operator":
                        self.offer_stock_menu()
                        break
                    game = self.browser.press(action)
                    if game:
                        self.start(game)
                        break
                self.screen.show()
        finally:
            self.dark.end()
            self.controls.close()
            self.screen.close()
            console_mode(KD_TEXT)
        if self.still_here():
            send("kiosk_fb 0")

    def leave_by_start(self):
        """Start is held in the list: MiSTer's menu opens when it stays down, and letting go stays in the list."""
        shown = None
        while self.still_here() and self.controls.start_held():
            alive()
            left = HOLD_MENU - int(self.controls.start_held())
            if left <= 0:
                leave_list()
                return
            if left != shown:
                shown = left
                self.look.message("MISTER'S MENU", "KEEP HOLDING START: %d" % left, "LET GO: BACK TO THE LIST")
                self.screen.show()
            self.controls.wait(0.1)
        self.browser.draw()
        self.browser.settled()
        self.screen.show()
        self.attract.at_list()

    def offer_stock_menu(self):
        """F12 or Esc on a plugged-in keyboard. Only Y opens MiSTer's menu; anything else goes back."""
        if not os.path.exists(OPENER):
            back = "TO COME BACK, RESTART", "THE MISTER."
        elif starts_at_power_on():
            back = "TO COME BACK, RESTART", "OR OPEN TATE_ARCADE", "IN SCRIPTS."
        else:
            back = "TO COME BACK, OPEN", "TATE_ARCADE IN SCRIPTS."
        self.look.question("LEAVE TATE ARCADE?", ("THIS OPENS MISTER'S", "NORMAL MAIN MENU.", "", *back, "", "Y:YES    N:NO"))
        self.screen.show()
        deadline = time.monotonic() + QUESTION_TIMEOUT
        actions = []
        while not actions and self.still_here() and time.monotonic() < deadline:
            alive()
            actions = self.controls.wait(0.3)
        if actions[:1] == ["yes"]:
            leave_list()
        else:
            self.browser.draw()
        self.attract.at_list()

    def take_screen(self):
        if not send("kiosk_fb 1"):
            return False
        drawn, self.behind = self.behind is not None, None
        first, self.started = not self.started, True        # MiSTer_kiosk's page from power-on is there, and goes over into the list
        if self.may_change or menu_size() is None:
            time.sleep(0.3)
        else:
            deadline = time.monotonic() + SIZE_TIMEOUT
            while not menu_size() and time.monotonic() < deadline:
                time.sleep(0.02)
        self.size = read(FRAMEBUFFER)
        try:
            if self.may_change:
                self.direct = read(DIRECT_VIDEO)
                if not self.direct:
                    raise ScreenError("MiSTer didn't say how its picture goes out")
                self.screen.hdmi = self.hdmi and self.direct == "0"
            self.screen.open(layouts.SIZES, self.look.theme.back, keep=drawn, over=first)
            self.look.fit()
        except (ScreenError, OSError) as error:
            print(error, flush=True)
            self.no_screen += 1
            if self.no_screen >= SCREEN_TRIES:
                send("kiosk_fb 0")
                open(UNLOCK, "w").close()
            return False
        self.no_screen = 0
        console_mode(KD_GRAPHICS)
        return True

    def start(self, game, attract=False):
        """Starts a game from the list, for a player or for attract mode."""
        self.loading_page(game, "READING FILES")
        self.controls.close()
        found = attract or self.check_roms(game, self.can_start)
        if found and not attract:
            self.camera.start(game)
        core = self.load(game, ATTRACT_TIMEOUT if attract else LOAD_TIMEOUT, page=True) if found else ""
        self.attract.started(core, by_player=not attract)
        if not core:
            self.look.message("COULD NOT START" if found else "ROMS NOT FOUND", game.title)
            self.screen.show()
            time.sleep(3)
            self.controls.open()
            self.browser.draw()

    def loading_page(self, game, step):
        self.look.loading(game.title, step, "HOLD START %d S: BACK" % HOLD_START)
        self.screen.show()

    def show_progress(self, share):
        alive()
        if self.look.progress(share):
            self.screen.show()

    def watch_game(self):
        """A game is on the screen. Attract mode may have the next one start, straight from this one."""
        self.back = True
        self.attract.on_screen(read(CORE_NAME))
        if self.attract.stopped():
            self.camera.start(self.playing)
        self.camera.look()
        game = self.attract.next_game(self.playing) if self.attract.due() else None
        if game:
            self.camera.finish()
            drawn = self.draw_page_behind(game)
            self.attract.started(self.load(game, ATTRACT_TIMEOUT, page=drawn))
            self.screen.close()

    def is_listed(self, game):
        """False when Install has taken the game out of the list since this program started: the list that runs keeps its games
        until the next start, but attract mode shows none that the settings leave out now. In doubt it is listed."""
        try:
            settings = configparser.ConfigParser(interpolation=None)
            settings.read(self.path)
            place, alternates = settings["menu"]["games"], settings["menu"].getboolean("alternates", False)
            if not os.path.isfile(place):
                return (os.path.exists(game.path) and game.path.startswith(place + "/")
                        and (alternates or game_list.ALTERNATES not in game.path[len(place):].split("/")))
            from copies import Copies
            wrote = place, alternates, os.stat(place).st_mtime_ns
            if self.current is None or self.current[0] != wrote:
                self.current = wrote, set(Copies(place).paths(alternates))
            return game.path in self.current[1]
        except Exception as error:
            print("Could not read the list again: %r" % error, flush=True)
            return True

    @staticmethod
    def all_there(romfiles, mra, folders):
        """Everything that the game loads is on this MiSTer, by the same rules as the setup script's "Only games with ROMs"."""
        return not romfiles.problem(romfiles.needs(mra), folders)

    @staticmethod
    def can_start(romfiles, mra, folders):
        """MiSTer finds enough to start the game."""
        return romfiles.can_start(mra, folders)

    def check_roms(self, game, check):
        """What check says about the game's MRA. In doubt its ROMs are there."""
        alive()
        try:
            import romfiles     # here: the setup script's, one folder up
            if self.copies:
                mra = self.copies.source(self.copies.games[game.path])
            else:
                with open(game.path, "rb") as f:
                    mra = f.read()
            return check(romfiles, mra, romfiles.zip_dirs() + [os.path.dirname(game.path)])
        except Exception as error:      # also an older setup script, whose romfiles has less or isn't there
            print("Could not look for the ROMs of %s: %r" % (game.path, error), flush=True)
            return True

    def load(self, game, timeout, page=False):
        """Reads a game's files, then has MiSTer load it. page: the loading page is drawn. Returns the name of its core, "" when it
        didn't: without that core MiSTer stays where it is."""
        before = core_loaded()
        path = game.path
        if self.copies:
            try:
                path = self.copies.make(path)
            except Exception as error:      # whatever is wrong with one game: the others still start
                print("Could not make %s: %r" % (path, error), flush=True)
                return ""
        large = read_ahead(path, self.show_progress if page else lambda share: alive()) >= LARGE
        if self.hdmi:
            with open(TURNED_GAME, "w") as f:
                f.write(path)
        elif self.hdmi_too and read(HDMI_SCREEN) == "1":
            with open(TURNED_GAME, "w") as f:
                f.write(path + ("\n1" if self.screen.clockwise else "\n2"))
        self.tell_volume(game, path)
        page = page and bool(menu_size())
        if read(PICTURE):
            with open(LOADING, "w") as f:
                f.write("none" if not page else ("hdmi" if self.screen.hdmi else "crt") + (" large" if large else ""))
        core = self.wait_for_core(before, timeout, game if page else None, 2 if sent_apart(path) else 1) if send("load_core " + path) else ""
        if not core:
            if os.path.exists(LOADING):
                os.remove(LOADING)
            return ""
        if self.copies:
            self.copies.keep_only(path)
        self.playing = game
        with open(LAST_GAME, "w") as f:
            f.write(game.path)
        return core

    def tell_volume(self, game, path):
        """Even game volume: MiSTer_kiosk takes it for this start of the game, unless the user has set the game's own."""
        try:
            with open(os.path.join(HERE, VOLUMES), encoding="utf-8") as f:
                steps = json.load(f).get(os.path.relpath(game.path, self.folder), 0)
        except FileNotFoundError:
            steps = 0
        except Exception as error:
            print("Could not read the volumes: %r" % error, flush=True)
            steps = 0
        if steps:
            with open(VOLUME, "w") as f:
                f.write("%s\n%d" % (path, steps))
        elif os.path.exists(VOLUME):
            os.remove(VOLUME)

    def wait_for_core(self, before, timeout, game, steps):
        """Returns the name of the core once the game runs, "" when it doesn't come. MiSTer names the core only after it has copied the
        ROMs, which can take much longer than the timeout. MiSTer_kiosk tells how far it is, and takes the file away once the
        game runs. game: whose LOADING ROMS is drawn, None for no page. That waits for MiSTer_kiosk's first news: by then the menu is
        off the screen, and it comes back with the new page. steps: how many of the two numbers the bar shows."""
        news, deadline, copied = None, time.monotonic() + timeout, None
        while True:
            alive()
            coming = os.path.exists(LOADING)
            core = read(CORE_NAME)
            if core not in ("", "MENU") and core_loaded() != before and not coming:
                return core
            done = read(LOADING).split()
            if len(done) == 2 and done[0].isdigit() and done != news:
                if game and not news:
                    self.loading_page(game, "LOADING ROMS")
                news, deadline = done, time.monotonic() + COPY_TIMEOUT
                if game:
                    share = sum(map(int, done[:steps])) / (100 * steps)
                    self.show_progress(COPIED * share)
                    if share >= 0.99 and not copied:
                        copied = time.monotonic()
            if copied:
                self.show_progress(1 - (1 - COPIED) * math.exp((copied - time.monotonic()) / START_PACE))
            if time.monotonic() > deadline:
                return ""
            time.sleep(0.1 if news else 0.02)


def sent_apart(path):
    """True when MiSTer first puts the game's main ROM together and then sends it. One with an address goes straight into memory."""
    try:
        roms = [rom for rom in ET.parse(path).iter("rom") if rom.get("index", "0") == "0"]
        return not any(rom.get("address") for rom in roms)
    except (OSError, ET.ParseError):
        return True


def read_ahead(path, progress):
    """Returns the size of the game's ROMs, 0 when it isn't known."""
    try:
        from preload import preload     # here: it needs the setup script's romfiles, which an older one doesn't have
    except ImportError as error:
        print("Can't read games ahead: %r" % error, flush=True)
    else:
        return preload(path, progress)
    return 0


def main(path=os.path.join(HERE, "menu.ini")):
    os.setpriority(os.PRIO_PROCESS, 0, 0)       # MiSTer's program starts the list at power-on, and has a higher one
    settings = configparser.ConfigParser(interpolation=None)
    settings.read(path)
    Menu(settings["menu"], path).run()


if __name__ == "__main__":
    main(*sys.argv[1:2])
