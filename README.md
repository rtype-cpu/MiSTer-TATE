# MiSTer-TATE

TATE (vertical) game menus for MiSTer arcade cabinets with a rotated CRT.

Run `rt-tate-setup.sh` from the MiSTer Scripts menu. It adds a **CW** and/or **CCW** folder to the
main menu (default `_[ TATE CW ]` / `_[ TATE CCW ]`) holding every vertical game known to show the
right way up on that cabinet, each one pre-configured for that rotation:

1. the game's own Flip Screen DIP switch,
2. the board's own flip circuit (cocktail mode) through a core setting,
3. the game's test-menu flip, with the setting kept,
4. core fixes for games that would not run on a CRT,
5. last resort: a flip the board never had (marked as *additional functionality over the original
   hardware*, listed in `vertical_menus/cores/EXTRA.txt`).

Games it can't turn go to `_Organized/_9 Other vertical games`, sorted by reason. An optional MiSTer.ini
scaler block covers some of those.

The menu itself can be drawn CW, CCW or normal, so it reads right on a rotated screen.

## Why this exists

Vertical games on MiSTer are usually sorted with MAME's rotation data (ROT90 / ROT270) or the CW and
CCW folders made from it. That data describes the original boards as MAME emulates them, not what each
MiSTer core puts out. On a real rotated CRT many games came up upside down or sat in the wrong list:
some cores already turn the picture, some boards flip differently from MAME's tag, and MiSTer's own
screen rotation needs the HDMI scaler, so it does nothing on an analogue CRT.

So the games were checked on a real cabinet: a MiSTer driving a CRT turned clockwise, with a webcam
photographing the screen. Every entry of both menus was loaded and photographed, CW and CCW:
3,732 loads (1,860 CW, 1,872 CCW) covering 1,732 different games on 307 cores. The list
(`vertical_menus/games.csv`) holds 1,959 vertical MRAs.

The script doesn't only build a list from those results. It sets every game in the menu up to start
the right way up for the orientation selected, with no OSD changes needed: the game's own Flip Screen
DIP switch (664 of the 1,959 MRAs), the core's flip option (975), the game's test-menu screen setting
kept in a start-up save (126), modified cores where the board can flip but the stock core doesn't offer it, and
MiSTer.ini scaler lines as a last resort. Games that still can't be shown upright go to an
*Other vertical games* folder, sorted by reason, instead of showing upside down. Official MRAs and
cores are never changed: the menus use their own links and copies, and **Remove** takes it all out.
After update_all, Install again picks up new games and cores.

## Install

Copy the one file [`rt-tate-setup.sh`](https://raw.githubusercontent.com/rtype-cpu/MiSTer-TATE/main/rt-tate-setup.sh)
to `/media/fat/Scripts/` and run **rt-tate-setup** from the Scripts menu. The first run downloads the
script (~40 KB) and the game data (~900 KB), checks their sha256 and opens the menu; if the download
fails, nothing is changed. Press **Install**: it shows what it will change and asks first.
The modified cores (~78 MB) are downloaded at Install, only when *Modified core files* (in *Modified cores and fixes*) is selected.
**Remove** takes out what it added; it never replaces an official core or MRA.

Each start checks for a newer script or game data (a few seconds at most; *Advanced options* turns it off).
The script, the game data and the cores have their own versions; see [RELEASE.md](RELEASE.md).

After update_all, run it again and press Install: it adds new games, tidies removed ones, switches to
official cores that gained a flip and puts back deleted flip settings. Nothing runs at boot.

**Check for updates** in the menu does the same on request and asks first.

## The menu

- **The look**: ANSI-art style: a half-block TATE logo on the turned main menu, shaded blue title
  strips and section strips, a shaded left edge.
- **Setup** (main menu): *Installed* (green) or *Not installed* under the logo. Rotate this menu,
  Vertical CW / CCW menu, Modified cores and fixes, Only games with ROMs, Super Attract Mode,
  Advanced options, Check for updates. Changes wait for **Install**; **Exit** leaves without installing.
- **Install** shows a meter per job (CORES, CW, CCW, CFG, MODS, INI, ORG, CLEAN, SAM, AUTH, LIST;
  a menu being taken out in red, e.g. -CCW), what it is doing now, a TOTAL meter, the elapsed time and
  a live log of the games and links as they go. **Remove** and the **Check for updates** download use
  the same screen. Settings and saves of a menu that is unselected go with it (a backup is kept, and the
  next Install can put them back); the window after Install says how many. It also shows per menu: games
  already upright, games now upright by settings, games via modified cores, and the total.
- **Remove** asks what to take out: the TATE menus, changed settings and saves, the core author .inis
  the script added, or the script itself (everything).
- **Advanced options**: folder names, Hide alternate versions, Hide organized folders, Hide adult games,
  Hide 50 Hz games, New games folder, Auto-update at start, Show status, and **Extra core authors**.
- **Extra core authors** adds a downloader .ini per selected author (`downloader/rt-tate_<author>.ini`);
  run update_all, then Install again for their games. Authors already set up in another downloader .ini
  show a grey tick (*detected as installed*) and are left alone.

Each menu folder holds the games, `_Alternatives` (other versions of a game) and `_Organized` (By A-Z,
Year, Decade, Manufacturer, System, Genre, Core, Players, Fix, then `_9 Other vertical games`). With
*Hide organized folders* there is no `_Organized` and the Other folder sits at the menu's top level.

## Modified cores

Some games only turn with a modified core. These are named `RT-<official core>[-AddFlip]_<date>.rbf`,
installed next to the official cores (which are never changed) only when *Modified core files* is
selected, and used only by the TATE menu entries. The core files are in the release zips, not in git.

### Priorities, in order

1. **Match the original board.** Use the flip the real board had (Flip Screen DIP switch, cocktail
   latch, flip register, test-menu setting) and wire it the way the board does. Most modified cores
   only make an existing board flip work: implemented where the core left it out, or repaired where
   it gave a black or broken picture.
2. **Drive the board's flip from the OSD** where the board has the flip circuit but the game only uses
   it in cocktail mode.
3. **Added flip, no delay**, only when the board has no flip at all: the core reads its picture store or
   video counters in reverse. Marked *additional functionality over the original hardware*.
4. **Frame-buffer flip** as the last resort: the picture is stored and sent out reversed, one frame
   (1/60 s) late. Also marked as added.

Only changes checked on the cabinet's CRT ship. When an official core gains the flip, the script
switches back to it and removes its copy.

### Where it ended up

- 68 modified cores, used by 270 games (MRAs).
- 218 of those games use the board's own flip (priorities 1 and 2), 38 an added flip with no delay,
  14 a frame-buffer flip.
- 19 pull requests to core authors so far: 3 merged (Defender: Colony 7, Mr. Jong, Exerion), 14 open,
  2 closed.
- With all of them in place, about 200 games in each menu (CW and CCW) are there only through a
  modified core, MRA or game fix.

A few boards never had a flip and the only way to add one was a **frame buffer**: the picture is stored
and sent out reversed, one frame (1/60 s) late. These are APB (9 sets), Turbo, Dirt Fox and Metal Hawk
(2 sets) in CCW, and Tank Cocktail (one field late). They are marked in `vertical_menus/cores/EXTRA.txt`
and in `games.csv` (column `flip_impl`: `framebuffer`).

Three other cores add a flip by reading a picture store that is already there in reverse, with no extra
buffer or lag: Atomiswave (4 games, the system's own frame buffer), Leland football (8 sets) and Asylum (the
official core's own frame store). The flip is still additional functionality, these systems have none.

The menu option *Frame-buffer flip cores* (under *Install modified cores*, on unless unticked) leaves
these games out: they then use the stock core and go to the Other folder. Its help pages list the games.

The same screen has *Modified MRAs* (our own MRA files for games on official cores) and *Game fixes*, both on
unless unticked. Unticked, the official MRA is used.

## Other TATE tools

If [mister-tate-tools](https://github.com/RowanUnderwood/mister-tate-tools) is found on the card, the
script warns: that tool flips the original games, which our as-is entries share. It never changes that
tool's files.

## Report a problem

Open an issue at [github.com/rtype-cpu/MiSTer-TATE/issues](https://github.com/rtype-cpu/MiSTer-TATE/issues):

1. In the script, open Advanced options > Show status and press A (Save report). It writes
   `Scripts/vertical_menus/report_<date>.txt`. After an Install or Remove with errors, the whole log is
   also in `Scripts/vertical_menus/last_install.txt` (or `last_remove.txt`).
2. Copy the file to a PC: over the network (SMB/FTP/SCP) or from the MiSTer's SD card or USB drive.
3. Open a new issue (the form, or a blank issue) and attach the file.

The report holds the status page (game counts per menu, modified cores, scaler mode), the script's
settings and the last Install log: file paths on the MiSTer, nothing personal.

## Files

| Path | What |
|---|---|
| `rt-tate-setup.sh` | the Scripts-menu launcher |
| `vertical_menus/ui.py` | the menu (framebuffer, rotated; `VM_PLAIN=1` for text) |
| `vertical_menus/vm.py` | the engine; `python3 vm.py help` |
| `vertical_menus/games.csv` | game data: rotation, fix, DIP / core bits per game |
| `vertical_menus/official_flips.csv` | official core releases that gained a flip |
| `vertical_menus/mra/`, `nvram/`, `switches/` | our MRAs, test-menu flip saves, DIP definitions |
| `updates.json` | the latest script, game data and cores pack (written by make_release.py) |
| `CHANGELOG.md` | script, game data (added / changed / removed games) and cores pack changes |
| `tools/make_release.py` | builds the changed parts and updates.json (see RELEASE.md) |
