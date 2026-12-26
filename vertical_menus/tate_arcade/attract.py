"""Attract mode: the games of the list one after the other, in a random order, while nobody is at the controls.

A press while a game is up stops the changes, and that game stays until nobody has touched it for a while. MiSTer_kiosk sees the
controls during a game: it writes the time they were last used to a file, and it brings the sound back at the first press.
"""
import fcntl
import os
import random
import time

LAST_USE = "/tmp/kiosk_input"       # milliseconds of the clock that never jumps. Not there: a MiSTer_kiosk that doesn't write it
SILENT = "/tmp/kiosk_silent"        # MiSTer_kiosk keeps the game silent while it exists
STATE = "/tmp/kiosk_attract"        # lets it go on when this program is started again during a game
SETUP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the setup script
RETRY, TRIES = 10, 5                # seconds until the next game after one that doesn't load, and how many before the usual wait

# LIST: the list is up. SHOWING: the games change. STOPPED: somebody pressed something. PLAYERS: a player picked the game in the list.
# ALONE: a game it has nothing to do with.
LIST, SHOWING, STOPPED, PLAYERS, ALONE = "list", "showing", "stopped", "players", "alone"


def last_use():
    """When somebody last used the controls in a game, 0 for never, None when MiSTer_kiosk doesn't tell."""
    try:
        with open(LAST_USE) as f:
            return int(f.read() or 0) / 1000
    except (OSError, ValueError):
        return None


def setup_runs():
    """The setup script is open, or works without its screen. Both end with the program itself, however it stops: its process number
    is no setup script any more, and the system takes its lock away."""
    try:
        with open(os.path.join(SETUP, ".ui.pid")) as f:
            pid = f.read().split()[0]
        with open("/proc/%s/cmdline" % pid, "rb") as f:
            if b"ui.py" in f.read():
                return True
    except (OSError, IndexError):
        pass
    try:
        with open(os.path.join(SETUP, ".lock")) as f:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except OSError:
        pass
    return False


def remove(path):
    if os.path.exists(path):
        os.remove(path)


class Attract:
    def __init__(self, config, games, may_show=lambda game: True):
        self.on = config.getboolean("attract", False)
        if self.on:
            self.start_after, self.change_every, self.resume_after = (
                config.getint(key) * 60 for key in ("attract_start", "attract_change", "attract_resume"))
            self.take_over = config.getboolean("attract_left", True)
            self.sound = config.getboolean("attract_sound", False)
        self.games = games
        self.may_show = may_show
        self.left = []          # the games not shown yet
        self.shown = 0          # games of this round that may be shown
        self.failed = 0         # games in a row that didn't load
        self.state = ALONE
        self.core = ""          # the core of the game it watches
        self.since = 0          # a use of the controls after this time is a press during the game
        self.checked = 0        # when due() last looked at the controls
        self.until = 0

    def go_on(self):
        """This program starts while a game is up: a game it watched is watched again."""
        try:
            with open(STATE) as f:
                state, since, core = f.read().split(None, 2)
        except (OSError, ValueError):
            return
        if self.on:
            self.state, self.since, self.core = state, float(since), core
            self.until = time.monotonic() + self.change_every

    def at_list(self):
        """The list opens, or somebody uses it."""
        self.end()
        self.state = LIST
        self.core = ""
        self.failed = 0
        if self.on:
            self.until = time.monotonic() + self.start_after

    def end(self):
        self.state = ALONE
        remove(SILENT)
        remove(STATE)

    def on_screen(self, core):
        """The core of the game that is up. One that the list didn't have loaded is left alone."""
        if core and core != self.core and self.state != ALONE:
            self.end()

    def stopped(self):
        """Somebody has begun to use the controls while the games change. True once."""
        if self.state != SHOWING or (last_use() or 0) <= self.since:
            return False
        remove(SILENT)
        self._enter(STOPPED, self.since)
        return True

    def due(self):
        """It is time for the next game. It waits for the setup script: a game would take the screen from it."""
        if not self._time_is_up():
            return False
        if not setup_runs():
            return True
        if self.state == LIST:
            self.until = self.checked + self.start_after
        return False

    def _time_is_up(self):
        self.checked = time.monotonic()
        if not self.on or self.state == ALONE or self.state == LIST and self.checked < self.until:
            return False
        used = last_use()
        if used is None:
            print("Attract mode is off: this MiSTer_kiosk doesn't tell when the controls are used", flush=True)
            self.on = False
            self.end()
            return False
        if self.state in (STOPPED, PLAYERS):
            stays = not self.resume_after or self.state == PLAYERS and not self.take_over
            return not stays and self.checked - max(used, self.since) >= self.resume_after
        return self.checked >= self.until and not (self.state == SHOWING and used > self.since)

    def next_game(self, playing):
        """A game that wasn't up since all of them were, and not the one that is up. Its sound is off from the start when wanted so.
        None: this one may not be shown (its ROMs aren't on this MiSTer, or Install took it out of the list), ask again. Only one game
        is looked at each time, so the controls never wait for it."""
        if not self.left:
            self.shown = 0
            self.left = random.sample(self.games, len(self.games))
        if self.left[-1] is playing:
            self.left.insert(0, self.left.pop())
        game = self.left.pop()
        if not self.may_show(game):
            if not self.left and not self.shown:
                self._wait_again()
            return None
        self.shown += 1
        if not self.sound:
            open(SILENT, "w").close()
        return game

    def _wait_again(self):
        """Not one game may be shown. Their ROMs may come later, so all of them are looked at again after the usual wait."""
        self.until = self.checked + (self.start_after if self.state == LIST else self.change_every)
        if self.state in (STOPPED, PLAYERS):
            self._enter(self.state, self.checked)

    def started(self, core, by_player=False):
        """The next game is up with this core, or it didn't load ("") and what was up still is."""
        if by_player:
            if not core:
                self.at_list()
            elif self.on:
                self.core = core
                self._enter(PLAYERS, time.monotonic())
            else:
                self.end()
            return
        self.failed = 0 if core else self.failed + 1
        self.core = core or self.core
        if core or self.state != LIST:
            self._enter(SHOWING, self.checked)
        wait = self.start_after if self.state == LIST else self.change_every
        self.until = time.monotonic() + (RETRY if self.failed % TRIES else wait)

    def _enter(self, state, since):
        self.state, self.since = state, since
        with open(STATE, "w") as f:
            f.write("%s %f %s" % (state, since, self.core))
