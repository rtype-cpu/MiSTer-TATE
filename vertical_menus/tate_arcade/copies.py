"""The games without a menu folder ("TATE Arcade only"): list.zip says what each entry of the folder would be, and the entry is made in
memory when its game starts. It has the name of the folder's entry, so MiSTer finds the same settings, saves and button maps."""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(HERE))
import mracopy      # noqa: E402: the setup script's, one folder up

# MiSTer looks for a game's core in "cores" beside the first folder of its path that starts with "_". One such folder for the official
# cores and one for the setup script's, which are in no folder of MiSTer's own
OFFICIAL, OURS = "/tmp/_tate", "/tmp/_tate_rt"


class Copies:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        self.list = json.loads(self.zip.read("list.json"))
        self.folders = {}
        self.games = {os.path.join(self.list["folder"], game["path"]): game for game in self.list["games"]
                      if "text" in game or self.official(game["mra"])}

    def paths(self, alternates):
        """The path each entry would have in the menu folder."""
        return [path for path, game in self.games.items() if alternates or "/" not in game["path"]]

    def official(self, name):
        """An official MRA, hidden from MiSTer's menu or not. None: it is gone."""
        for top in (self.list["arcade"], self.list["hidden"]):
            place, _, file = os.path.join(top, name).rpartition("/")
            if place not in self.folders:
                try:
                    self.folders[place] = {found.lower() for found in os.listdir(place)}
                except OSError:
                    self.folders[place] = set()
            if file.lower() in self.folders[place]:
                return os.path.join(place, file)
        return None

    def make(self, path):
        """Puts the entry together. Returns the file for MiSTer to load."""
        game = self.games[path]
        as_it_is = "text" not in game and not game.get("copy") and not game.get("bits")
        text = "" if as_it_is and not game.get("ourcore") else self.text(game)
        ours = self.takes_ours(game.get("ourcore"), mracopy.mra_tag(text, "rbf"))
        root = OURS if ours else OFFICIAL
        os.makedirs(root, exist_ok=True)
        link(self.list["cores"] if ours else os.path.join(self.list["arcade"], "cores"), os.path.join(root, "cores"))
        for roms in ("mame", "hbmame"):
            link(os.path.join(self.list["arcade"], roms), os.path.join(root, roms))
        copy = os.path.join(root, game["path"])
        os.makedirs(os.path.dirname(copy), exist_ok=True)
        if as_it_is:
            link(self.official(game["mra"]), copy)
        else:
            write(copy, text.encode("utf-8"))
        if "save" in game:
            save = os.path.join(self.list["saves"], os.path.basename(path)[:-4] + ".nvm")
            if not os.path.lexists(save):
                os.makedirs(self.list["saves"], exist_ok=True)
                write(save, self.zip.read(game["save"]))
        if "options" in game:
            name, data = game["options"]
            options = os.path.join(self.list["config"], name)
            if not os.path.lexists(options):
                os.makedirs(self.list["config"], exist_ok=True)
                write(options, bytes.fromhex(data))
        return copy

    def takes_ours(self, core, name):
        """MiSTer would load this core of ours for an MRA that names the core so, if it were beside the official ones: the last by name counts"""
        def fits(file):
            return re.match(r"(arcade-)?%s[._]" % re.escape(name), file, re.I) and file.lower().endswith(".rbf")
        return bool(core and fits(core)) and core >= max(filter(fits, os.listdir(os.path.join(self.list["arcade"], "cores"))), default="")

    def source(self, game):
        """The MRA that the entry is made from: the official one, or one of the setup script's."""
        if "text" in game:
            return self.zip.read(game["text"]).decode("utf-8")
        with open(self.official(game["mra"]), encoding="utf-8", errors="replace") as f:
            return f.read()

    def text(self, game):
        text = mracopy.make(self.source(game), **game.get("copy", {}))
        if text is None:
            raise ValueError("the MRA of %s has changed too much" % game["path"])
        return mracopy.flip_tag(text, game["bits"]) if game.get("bits") else text

    def keep_only(self, copy):
        """The game of this copy is up. The one before it isn't read any more."""
        for root in (OFFICIAL, OURS):
            for place, folders, files in os.walk(root):
                folders[:] = [name for name in folders if not os.path.islink(os.path.join(place, name))]
                for name in files:
                    if name.lower().endswith(".mra") and os.path.join(place, name) != copy:
                        os.remove(os.path.join(place, name))


def link(target, path):
    if os.path.islink(path) and os.readlink(path) == target:
        return
    if os.path.lexists(path):
        os.remove(path)
    if os.path.lexists(target):
        os.symlink(target, path)


def write(path, data):
    """The file whole or not at all: MiSTer may be reading the one from before."""
    with open(path + ".new", "wb") as f:
        f.write(data)
    os.replace(path + ".new", path)
