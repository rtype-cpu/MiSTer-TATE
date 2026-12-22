# MiSTer-TATE

TATE (Japanese for vertical) game menus for MiSTer arcade cabinets with a rotated CRT.

This script adds a **CW** and/or **CCW** folder to the main menu (default `_[ TATE CW ]` /
`_[ TATE CCW ]`) with every vertical game known to show the right way up on that cabinet, each one
set up to start in that rotation with no OSD changes. Games that can't be shown the right way up go
to an *Other vertical games* folder, sorted by reason. The menu itself can be drawn CW, CCW or normal, so it
reads right on a rotated screen.

The menus do more than list the games: each one is set up to start the right way up, through the game's
own Flip Screen DIP switch, the core's flip option, the game's test-menu screen setting, a modified
core, or MiSTer.ini scaler lines as a last resort. Official MRAs and cores are never changed: the
menus use their own links and copies.

The menus also put Coin on Select and Start on Start in most games, so the buttons set up in the MiSTer's
main menu work without mapping each game. A button map you saved for a game still comes first. This is
*Fix Coin and Start buttons* under *Options*, *Cores and fixes*, and it can be turned off.

## Install

1. Download [`rt-tate-setup.sh`](https://github.com/rtype-cpu/MiSTer-TATE/releases/latest/download/rt-tate-setup.sh)
   and copy it to `/media/fat/Scripts/`.
2. Run **rt-tate-setup** from the Scripts menu.
3. Select what you want and press **Install**.

After update_all, run it again and press **Install** to pick up new games.
**Remove** takes everything out again.

### Before the first run

- Run update_all first. This script works from the cores and MRAs already on the MiSTer.
- ROM files are not part of this script, and games without their ROM files don't start. This script can check
  for them: its *Only games with ROMs* option moves games with missing ROMs out of the menus into
  *Other vertical games / Missing ROMs*, and its *Show missing games* report lists each game and what it lacks.
- This script can also set up more core authors for update_all. Its *Extra core authors* option, under
  *Options*, *Extras*, adds a downloader .ini file for each author selected.
- The MiSTer needs a network connection for the first run, and for Install when *Modified core files*
  is selected (about 90 MB, once).
- The first Install takes about 6 minutes.

### 15 kHz CRT

All tests were done on a 15 kHz CRT. Games that won't output at 15 kHz are in
*Other vertical games / Not 15 kHz*.

## Why this exists

update_all's Arcade Organizer sorts vertical games into its `_Organized` rotation folders,
*Vertical (CW)* and *Vertical (CCW)*, with rotation data that follows MAME (ROT90 / ROT270). That data
describes the original boards as MAME emulates them, not what each MiSTer core puts out, so on a real
rotated CRT many games in those folders come up upside down or sit in the wrong list. MiSTer's own
screen rotation needs the HDMI scaler, so it does nothing on an analogue CRT.

Those folders are also incomplete. With the default settings they list only about a quarter of the
vertical games: alternative versions are left out, and many games on newer cores and on cores from
other authors are not in the Organizer's database, so it files them as horizontal.

Putting this right by hand means going through every game and changing its settings until it rotates
the correct way, a huge task across more than 1,700 games. This script handles it for you.

Every game was checked on a real cabinet: a MiSTer driving a CRT turned clockwise, with a webcam
photographing the screen. Each entry of both menus was loaded and photographed, CW and CCW: 3,732
loads covering 1,732 different games on 307 cores. With clones and other versions of those games, the
list (`vertical_menus/games.csv`) holds 2,041 vertical MRAs.

## Modified cores

Some games only turn the right way with a modified core. These are installed next to the official
cores and never replace them, are used only by the TATE menus, and can be turned off under
*Options*, *Cores and fixes*. Details, credits and source: [CORES.md](CORES.md)

## Licence

This script and its game data: MIT, see [LICENSE](LICENSE). Copyright (c) 2026 rtype-cpu.

Each modified core is a separate work under the licence of the core it is built from. [CORES.md](CORES.md)
lists the author, licence and source of each one; the changes can be read at
https://github.com/rtype-cpu/MiSTer-TATE-cores. The MRA files and saved settings keep their authors' terms,
and the menu font comes from Pillow: see [THIRD-PARTY.md](THIRD-PARTY.md). ROM files are not included.

## Known issues

[KNOWN_ISSUES.md](KNOWN_ISSUES.md)

## Report a problem

[Open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues) on GitHub.
