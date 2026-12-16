# Modified cores

Some games can only be shown the right way up with a modified core. These are named `RT-<official core>[-AddFlip]_<date>.rbf`,
installed next to the official cores (which are never changed) only when *Modified core files* is
selected, and used only by the TATE menu entries. The core files are in the release zips, not in git.

## Priorities, in order

1. **Match the original board.** Use the flip the real board had (the Flip Screen DIP switch;
   cocktail mode, the table-cabinet flip that turns the picture for the second player; a flip setting
   the game writes to the hardware; a test-menu setting) and wire it the way the board does. Most modified cores
   only make an existing board flip work: implemented where the core left it out, or repaired where
   it gave a black or broken picture.
2. **Drive the board's flip from the OSD** where the board has the flip circuit but the game only uses
   it in cocktail mode.
3. **Added flip, no delay**, only when the board has no flip at all: the core reads its picture memory
   or its line and pixel counters in reverse. These are marked *additional functionality over the
   original hardware*.
4. **Frame-buffer flip** as the last resort: the picture is sent out reversed, one frame (1/60 s) late.
   These are marked as added functionality too.

Only changes tested on a real CRT are released. When an official core gains the flip, this script
switches back to it and removes its copy.

## Current status (December 2026)

- 68 modified cores, used by 270 games (MRAs).
- 218 of those games use the board's own flip (priorities 1 and 2), 38 an added flip with no delay,
  14 a frame-buffer flip.
- 19 pull requests to core authors so far: 3 merged (Defender: Colony 7, Mr. Jong, Exerion), 14 open,
  2 closed.
- With all of them in place, about 200 games in each menu (CW and CCW) are there only through a
  modified core, MRA or game fix.

## Frame-buffer and added flips

A few boards never had a flip and the only way to add one was a **frame buffer**: the picture is stored
and sent out reversed, one frame (1/60 s) late. These are APB (9 sets), Turbo, Dirt Fox and Metal Hawk
(2 sets) in CCW, and Tank Cocktail (one field late). They are marked in `vertical_menus/cores/EXTRA.txt`
and in `games.csv` (column `flip_impl`: `framebuffer`).

Three other cores add a flip by reading picture memory that is already there (a frame store) in reverse, with no extra
buffer or lag: Atomiswave (4 games, the system's own frame buffer), Leland football (8 sets) and Asylum
(the official core's own frame store). These systems never had a flip, so it is marked as added
functionality.

## Options

All under *Modified cores and fixes*:

- *Frame-buffer flip cores* (selected unless turned off; only with *Modified core files*): not selected,
  these games are left out, so they use the stock core and go to the Other folder. Its help pages list
  the games.
- *Modified MRAs* (this project's own MRA files for games on official cores) and *Game fixes*: both
  selected unless turned off. Not selected, the official MRA is used.
