# MiSTer-TATE

TATE (Japanese for vertical) game menus for MiSTer arcade cabinets with a rotated CRT.

This script adds a **CW** and/or **CCW** folder to the main menu (default `_[ TATE CW ]` /
`_[ TATE CCW ]`) with every vertical game known to show the right way up on that cabinet, each one
set up to start in that rotation with no OSD changes. Games that can't be shown the right way up go
to an *Other vertical games* folder, sorted by reason. The menu itself can be drawn CW, CCW or normal, so it
reads right on a rotated screen.

## Install

1. Copy [`rt-tate-setup.sh`](https://raw.githubusercontent.com/rtype-cpu/MiSTer-TATE/main/rt-tate-setup.sh)
   to `/media/fat/Scripts/`.
2. Run **rt-tate-setup** from the Scripts menu.
3. Select what you want and press **Install**.

After update_all, run it again and press **Install** to pick up new games.
**Remove** takes everything out again; official cores and MRAs are never changed.

### Before the first run

- Run update_all first. This script works from the cores and MRAs already on the MiSTer.
- ROM files are not part of this script. Games without their ROM files are listed, and don't start.
- The MiSTer needs a network connection for the first run, and for Install when *Modified core files*
  is selected (about 92 MB, once).
- The first Install takes a few minutes.

### 15 kHz CRT

- Nothing is sent to the CRT in an HDMI mode. *Scaler games* is off unless selected, and each of its
  MiSTer.ini entries names a 15 kHz video mode.
- A few cores don't send a 15 kHz picture. Their games are in *Other vertical games / Not 15 kHz*:
  don't load these on a 15 kHz CRT.

## Why this exists

Vertical games on MiSTer are usually sorted with MAME's rotation data (ROT90 / ROT270). That data
describes the original boards as MAME emulates them, not what each MiSTer core puts out, so on a real
rotated CRT many games came up upside down or sat in the wrong list. MiSTer's own screen rotation
needs the HDMI scaler, so it does nothing on an analogue CRT.

Every game was checked on a real cabinet: a MiSTer driving a CRT turned clockwise, with a webcam
photographing the screen. Each entry of both menus was loaded and photographed, CW and CCW: 3,732
loads covering 1,732 different games on 307 cores. With clones and other versions of those games, the
list (`vertical_menus/games.csv`) holds 1,959 vertical MRAs.

The menus do more than list the games: each one is set up to start the right way up, through the game's
own Flip Screen DIP switch, the core's flip option, the game's test-menu screen setting, a modified
core, or MiSTer.ini scaler lines as a last resort. Official MRAs and cores are never changed: the
menus use their own links and copies.

## Modified cores

Some games only turn the right way with a modified core. These are installed next to the official
cores and never replace them, are used only by the TATE menus, and can be turned off under
*Modified cores and fixes*. Details, credits and source: [CORES.md](CORES.md)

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

Developer notes: [DEVELOPERS.md](DEVELOPERS.md)
