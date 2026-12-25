"""Attract mode: the games of the list one after the other, in a random order, while nobody is at the controls.

A press while a game is up stops the changes, and that game stays. MiSTer_kiosk sees the controls during a game: it writes the time
they were last used to a file, and it brings the sound back at the first press.
"""
import os
import random
import time

LAST_USE = "/tmp/kiosk_input"       # milliseconds of the clock that never jumps. Not there: a MiSTer_kiosk that doesn't write it
SILENT = "/tmp/kiosk_silent"        # MiSTer_kiosk keeps the game silent while it exists
STATE = "/tmp/kiosk_attract"        # lets it go on when this program is started again during a game
RETRY, TRIES = 10, 5                # seconds until the next game after one that doesn't load, and how many before the usual wait
RESUME_AFTER_PLAYERS_GAME = False   # True: a game that a player started from the list also makes way after "Resume after"

# LIST: the list is up. SHOWING: the games change. STOPPED: somebody pressed something. ALONE: a game it has nothing to do with.
LIST, SHOWING, STOPPED, ALONE = "list", "showing", "stopped", "alone"


def last_use():
    """When somebody last used the controls in a game, 0 for never, None when MiSTer_kiosk doesn't tell."""
    try:
        with open(LAST_USE) as f:
            return int(f.read() or 0) / 1000
    except (OSError, ValueError):
        return None


def remove(path):
    if os.path.exists(path):
        os.remove(path)


class Attract:
    def __init__(self, config, games):
        self.on = config.getboolean("attract", False)
        if self.on:
            self.start_after, self.change_every, self.resume_after = (
                config.getint(key) * 60 for key in ("attract_start", "attract_change", "attract_resume"))
            self.sound = config.getboolean("attract_sound")
        self.games = games
        self.left = []          # the games not shown yet
        self.failed = 0         # games in a row that didn't load
        self.state = ALONE
        self.since = 0          # a use of the controls after this time is a press during the game
        self.checked = 0        # when due() last looked at the controls
        self.until = 0

    def go_on(self):
        """This program starts while a game is up: one of attract mode's stays one."""
        try:
            with open(STATE) as f:
                state, since = f.read().split()
        except (OSError, ValueError):
            return
        if self.on:
            self.state, self.since = state, float(since)
            self.until = time.monotonic() + self.change_every

    def at_list(self):
        """The list opens, or somebody uses it."""
        self.end()
        self.state = LIST
        self.failed = 0
        if self.on:
            self.until = time.monotonic() + self.start_after

    def end(self):
        self.state = ALONE
        remove(SILENT)
        remove(STATE)

    def stopped(self):
        """Somebody has begun to use the controls while the games change. True once."""
        if self.state != SHOWING or (last_use() or 0) <= self.since:
            return False
        remove(SILENT)
        self._enter(STOPPED, self.since)
        return True

    def due(self):
        """It is time for the next game."""
        self.checked = time.monotonic()
        if not self.on or self.state == ALONE or self.state == LIST and self.checked < self.until:
            return False
        used = last_use()
        if used is None:
            print("Attract mode is off: this MiSTer_kiosk doesn't tell when the controls are used", flush=True)
            self.on = False
            self.end()
            return False
        if self.state == STOPPED:
            return self.resume_after > 0 and self.checked - max(used, self.since) >= self.resume_after
        return self.checked >= self.until and not (self.state == SHOWING and used > self.since)

    def next_game(self, playing):
        """A game that wasn't up since all of them were, and not the one that is up. Its sound is off from the start when wanted so."""
        if not self.left:
            self.left = random.sample(self.games, len(self.games))
            if self.left[-1] is playing:
                self.left.reverse()
        if not self.sound:
            open(SILENT, "w").close()
        return self.left.pop()

    def started(self, loaded, by_player=False):
        """The next game is up, or it didn't load and what was up still is."""
        if by_player:
            if loaded and self.on and RESUME_AFTER_PLAYERS_GAME:
                self._enter(STOPPED, time.monotonic())
            elif loaded:
                self.end()
            else:
                self.at_list()
            return
        self.failed = 0 if loaded else self.failed + 1
        if loaded or self.state != LIST:
            self._enter(SHOWING, self.checked)
        wait = self.start_after if self.state == LIST else self.change_every
        self.until = time.monotonic() + (RETRY if self.failed % TRIES else wait)

    def _enter(self, state, since):
        self.state, self.since = state, since
        with open(STATE, "w") as f:
            f.write("%s %f" % (state, since))
