"""Draws the page that MiSTer_kiosk shows from power-on until the list is there: starting.pic, in the layout and theme of menu.ini.

Install runs this. The pixels are in the order of the framebuffer's lines, so MiSTer_kiosk (kiosk_start.cpp) only has to enlarge them."""
import configparser
import importlib
import os
import struct

import layouts
from pictures import Pictures
from screen import CRT_SIZE, Screen

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = "starting.pic"
MARK = b"ATE1"


def draw(config):
    hdmi = config.get("screen", "crt") == "hdmi"
    screen = Screen(config.get("rotate", "cw"), hdmi)
    screen.set_size(CRT_SIZE, 1, 1)
    theme = importlib.import_module("looks." + config.get("look", "neon")).Look()
    look = layouts.LAYOUTS[config.get("layout", "list")](screen, theme, Pictures(HERE, False))
    look.message("STARTING", "TATE ARCADE")
    lines = reversed(screen.columns) if screen.clockwise else screen.columns
    return MARK + struct.pack("<I", hdmi) + screen._pixel(theme.back) + b"".join(lines)


if __name__ == "__main__":
    settings = configparser.ConfigParser(interpolation=None)
    settings.read(os.path.join(HERE, "menu.ini"))
    page, path = draw(settings["menu"]), os.path.join(HERE, PAGE)
    try:
        with open(path, "rb") as f:
            same = f.read() == page
    except OSError:
        same = False
    if not same:
        with open(path + ".new", "wb") as f:
            f.write(page)
        os.replace(path + ".new", path)
