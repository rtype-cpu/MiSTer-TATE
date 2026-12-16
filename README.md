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
*Modified cores and fixes*. Details: [CORES.md](CORES.md)

## Report a problem

[Open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues) on GitHub.

Developer notes: [DEVELOPERS.md](DEVELOPERS.md)
