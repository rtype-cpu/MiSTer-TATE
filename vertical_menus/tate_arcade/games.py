"""The game list: every .mra directly inside the chosen menu folder and, when wanted, the alternate versions in it. Without a menu
folder it is what copies.py has."""
import os
import re

from pictures import NO_DETAILS, OWN

TAG = re.compile(r"\s*\[[^\]]*\]")
ALTERNATES = "_Alternatives"
LETTERS = "#ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class Game:
    def __init__(self, path, details):
        self.path = path
        name = os.path.splitext(os.path.basename(path))[0]
        self.title = TAG.sub("", name).strip() or name
        self.year, self.maker, self.players, self.type, _ = details.get(self.title, NO_DETAILS)
        self.name_picture(details)

    def name_picture(self, details):
        name = details.get(self.title, NO_DETAILS)[-1]
        self.picture = OWN + self.title if name is None else name

    @property
    def letter(self):
        first = self.title[0].upper()
        return first if first in LETTERS else "#"


def in_folder(folder, alternates):
    folders = [folder]
    if alternates:
        folders += [place for place, _, _ in os.walk(os.path.join(folder, ALTERNATES))]
    return [os.path.join(place, name) for place in folders for name in os.listdir(place)
            if name.lower().endswith(".mra") and not name.startswith(".")]


def load(paths, details):
    games = [Game(path, details) for path in paths]
    games.sort(key=lambda game: (LETTERS.index(game.letter), game.title.lower(), game.path))
    return games


def first_of_each_letter(games):
    first = {}
    for index, game in enumerate(games):
        first.setdefault(game.letter, index)
    return first
