# MiSTer-TATE

**Turn a MiSTer and a rotated CRT into a plug-and-play vertical arcade.** Pick a game, press Start, play.

![TATE Arcade: the game list with a preview, the shooter tab and the letter page](docs/tate-arcade.png)

- **A tested TATE menu.** More than 3,600 entries in the CW and CCW menus were started and checked on a real
  15 kHz CRT. The games come up the right way, with no OSD changes.
- **Works like an x-in-1 board.** With TATE Arcade, the MiSTer starts straight into a list of games, like a
  Pandora's Box. Players can't reach MiSTer's menu or settings.
- **Or just the folders.** The TATE Arcade frontend is optional. Set *Mode* to *Menus only* to open MiSTer's normal main
  menu, with a CW or CCW folder where every game is already rotated.
- **Simple for players.** Pick a game with the stick, press Start to play, hold Start to come back. No keyboard needed.
- **Great for kids.** A list with pictures, one button to play, and no settings to change by accident.
- **Adult games are off by default.** A new Install leaves them out of every list. Turn them on in the setup script.
- **Shows games when nobody plays.** Turn on *Attract mode*, and the cabinet runs through its games until someone presses a button.
- **Fast and responsive.** The list and its pictures keep up with the stick.
- **The same Coin and Start buttons** in about 98% of games, without mapping each one.
  The main button is on A, and Pause, Service and cheats are on no button, so nobody stops a game by accident.
- **Quality of life extras:**
  - Fixes for games that don't load, reset or show the wrong colours
  - Move games with missing ROMs out of the list, and show what each one lacks
  - Hide adult games, 50 Hz games and alternate versions
  - Folders by A-Z, year and more, plus a folder of games new since the last Install
  - Play only TATE games in Super Attract Mode
  - Add more core authors to update_all. [RT-Cores](https://github.com/rtype-cpu/MiSTer-RT-Cores), the new arcade cores of
    this project, is on by default; turn it off under *Options*, *Extra core authors*
- **One script** to install, update and remove it all. Official cores and MRAs are never changed.

![The setup script's main page](docs/setup.png)

## Recommended hardware for an arcade machine

These boards connect a MiSTer to an arcade machine with a JAMMA connector. The machine's own 15 kHz monitor, sticks and
buttons are used.

- **[MiSTercade](https://misteraddons.com/products/mistercade)** by MiSTer Addons: a JAMMA board for a MiSTer with a
  DE10-Nano. The V1 was tested.
- **[Multisystem2 Arcade system (JAMMA)](https://heber.co.uk/multisystem2-arcade-system/)** by Heber: a complete MiSTer
  on one JAMMA board, with no DE10-Nano needed.

Both were used extensively in real cabinets to test this project, most of all the MiSTercade. Other JAMMA boards for the
MiSTer may work too, but weren't tested.

## Install

1. Run update_all. This script works from the cores and MRAs already on the MiSTer.
2. Download [`rt-tate-setup.sh`](https://github.com/rtype-cpu/MiSTer-TATE/releases/latest/download/rt-tate-setup.sh)
   and copy it to `/media/fat/Scripts/`.
3. Run **rt-tate-setup** from the Scripts menu, with the MiSTer online.
4. Set **Screen** to match the monitor, CW or CCW.
5. Check **Mode** ([below](#install-modes)), and press **Install**. It shows what it will install and asks first.

The first Install downloads about 98 MB, most of it modified cores. It takes a few minutes, depending on the connection,
and longer with the CW and CCW folders. After
update_all, run this script again and press **Install** to pick up new games. **Remove** takes everything out again.

ROM files are not included, and games without them don't start. *Show missing games*, under *Options*,
*Games*, lists what each game lacks.

## Install modes

*Mode*, on the main page, picks what Install puts on the MiSTer:

| Mode | When the MiSTer starts | CW or CCW folder in MiSTer's normal main menu |
| --- | --- | --- |
| *TATE Arcade only* | The TATE Arcade frontend: a list of the vertical games | No |
| *TATE Arcade + menus* | The TATE Arcade frontend: a list of the vertical games | Yes |
| *Menus only* | MiSTer's normal main menu, no frontend | Yes |

- *TATE Arcade only* suits a cabinet. It writes far fewer files. *Folders*, *Both CW and CCW* and *Super Attract Mode*
  are for the other two modes. Their settings are kept for a change of mode.
- *Menus only* works with every screen and with Super Attract Mode.
- **To change the mode,** pick another one and press Install. High scores, saves, changed settings and button maps stay.
- **A new Install** starts on *TATE Arcade only* on every screen TATE Arcade can run on. It starts on *Menus only* where
  TATE Arcade can't run, or when there are no ROMs on the MiSTer.
- **An update** keeps what is installed.

## TATE Arcade

TATE Arcade is a frontend that opens in place of MiSTer's menu. The MiSTer starts straight into a list of the
vertical games.

| Control | In the list | In a game |
| --- | --- | --- |
| Stick up / down | Pick a game | |
| Stick left / right | Previous page / next page | |
| Button B | Next category: all games, shooters, action, puzzle | |
| Button A | Open the A-Z screen | |
| Start | Play | Hold 5 seconds to leave |

On the A-Z screen, pick a letter to jump to its games, or push the stick up to the top row to pick a category. A is the
button for *Menu: OK* in MiSTer's *Define joystick buttons*, and B the one for *Menu: Back*.

A held stick repeats. If it runs past the game you want, set *Stick repeat*, under *Options*, *TATE Arcade*, to *Slow* or
*Off*, and press Install. A short push is always one step.

Where it can't run, the *Install mode* page says why. Updating this script never turns it on by itself.

A 31 kHz screen works too, when `MiSTer.ini` already sends 31 kHz to the MiSTer's menu. Pick a *Mode* with
TATE Arcade. A 15 kHz setup always stays at 15 kHz.
HDMI screens and direct video: see [below](#hdmi-screens-and-direct-video).

The preview pictures come after Install, in the background: up to 15 MB from the public
[libretro thumbnails](https://github.com/libretro-thumbnails) collection and, for games it doesn't have, from this project's
[own collection](https://github.com/rtype-cpu/MiSTer-TATE-pictures). The list works without them.
For the few games that are in neither, the MiSTer takes a picture itself the first time it is played for longer than a minute.

*Layout* and *Theme*, under *Options*, *TATE Arcade*, change how the list looks. There are six of each, and every
theme works in every layout. In the *Letters* layout, left and right go to the previous and the next letter, and there are no categories.
Press Install to apply a change. Players can't change either from the list.

![The six layouts, each in the six themes](docs/tate-arcade-themes.png)

*Even game volume*, on the same page, brings loud and quiet games close together. It is on by default, and only affects games
started from TATE Arcade. Loud games are turned down, and quiet ones are turned up when their core can do that. MiSTer has steps
of 6 dB, which leaves small differences. A volume you set for a game stays.

**Set up the controls first.** An arcade stick or control board has to be set up in MiSTer's own menu
(*Define joystick buttons*) before TATE Arcade can use it. Standard gamepads work without that.

### Attract mode

*Attract mode*, under *Options*, *TATE Arcade*, shows the games one after the other, in random order, while nobody is at the
controls. It is off by default.

- It starts after 5 minutes at the list, and changes the game every 3 minutes. The page has other times to pick from.
- **To play,** press a button: the changes stop and that game stays. Hold Start to get back to the list, which opens at that game.
- The games are silent until a button is pressed. *Game sound* turns the sound on.
- A game that a player started and left makes way after a while too. *Take over idle games* turns that off.
- It shows only games that Install put in the list and that have their ROMs. Adult games show only when they are turned on.
- Controllers wired to the core (SNAC or DB15) can't be seen, so the games go on changing while someone plays on one. Leave
  *Attract mode* off with those.

### Starting it only when you want it

For a MiSTer that plays more than vertical games, turn off *Start at power-on*, under *Options*, *TATE Arcade*, and press
Install. The MiSTer then starts as a normal one, with its own menu and settings. To open the game list, run **TATE_Arcade** from Scripts.
Hold Start for 10 seconds in the list to get the normal MiSTer back. A restart does that too.

It is on by default. **TATE_Arcade** is in Scripts either way, so it also brings the list back after you left it.

### Getting back to MiSTer's menu

Press **Esc** on a keyboard while the list is showing, then **Y**. MiSTer's menu stays until the next restart, or until
you run **TATE_Arcade** from Scripts. With *TATE Arcade only* it has no CW or CCW folder: to add one, pick another *Mode* and press Install.

No keyboard? Turn on *Hold Start for MiSTer*, under *Options*, *TATE Arcade*, and press Install. Holding Start for 10 seconds
in the list then opens MiSTer's menu too, also until the next restart. It is off by default, because players can do it as well.

To take TATE Arcade out for good, open MiSTer's menu that way, run **rt-tate-setup** from Scripts and press
**Remove**. Without a keyboard, use SSH:

```
/media/fat/Scripts/rt-tate-setup.sh arcade off
```

Then restart the MiSTer. With *TATE Arcade only* there is still no CW or CCW folder until another *Mode* is installed.

### Playing without the Coin button

Turn on *Start adds a coin*, under *Options*, *TATE Arcade*, and press Install. Each press of Start in a game then puts a coin
in first, also on continue screens. It is off by default. It works in games started from the
TATE Arcade list, not from MiSTer's own menu, and not with *Menus only*.

- For two players: when nothing starts, press Start for player 2 again. That adds the second credit.
- A press of Start during play adds a credit.
- It works with a stick or gamepad, not with the keys of a keyboard.

### While it is on

- MiSTer runs a modified copy of its main program, because the official one can't lock its menu. The
  official file stays in place. *Show status*, under *Options*, *Updates and status*, says when MiSTer has
  a newer version than the copy.
- Super Attract Mode is paused, and comes back when TATE Arcade or *Start at power-on* is turned off. *Attract mode* does the same job
  in the list.

## HDMI screens and direct video

This script is made for a turned CRT, and that is where the games were tested. HDMI and direct
video are new: please test and report any issues.

| Setup | What to do |
| --- | --- |
| HDMI into a turned screen | Set *Screen* to CW or CCW, pick a *Mode* with TATE Arcade, and set *Screen type* to HDMI |
| Direct video into a scaler, turned screen | Set *Screen* to CW or CCW |
| Direct video into a scaler, screen not turned | Set *Screen* to CW and let the scaler turn the picture 90° clockwise |
| HDMI into a screen that isn't turned | Use MiSTer's normal menus. This script isn't needed |

- **Direct video** (`direct_video=1`) skips MiSTer's scaler. *Scaler games* can't be turned that way, and go to
  *Other vertical games*. Install doesn't change the `direct_video` line. TATE Arcade should work with it in theory:
  please test and report.
- **`direct_video=2`:** MiSTer uses direct video when it finds an HDMI to VGA converter, and a normal picture for any other
  screen. TATE Arcade follows what MiSTer picks. Set *Screen type* to the screen used without the converter. *Scaler games*
  go to *Other vertical games* here too. This is new: please test and report.
- **Screen type** is on *Auto* when `MiSTer.ini` doesn't say whether the screen is a CRT or HDMI. The list is then drawn for a
  CRT, and looks stretched on HDMI. Set *Screen type* to HDMI to fix that, but only when no CRT
  is connected.
- **Turning the picture in the scaler:** the RT4K Pro can do it, and the Morph 4K from firmware v4. The RT4K CE can't, and
  needs a turned screen. With a turned screen, switch off any automatic rotation in the scaler.
- **HDMI without direct video:** some cores rotate the picture themselves. TATE Arcade switches that off for the games it
  starts, and saved core settings stay as they are. In the CW and CCW folders, change it in the core's own menu if a
  game comes up sideways. *Scaler games* can't be turned on with HDMI. Don't connect a 15 kHz CRT at the same time.

If you use an RT4K Pro, RT4K CE, Morph 4K, OSSC Pro or a similar scaler with a MiSTer, or a turned HDMI screen, please test
it and [report any issues](https://github.com/rtype-cpu/MiSTer-TATE/issues).

## The CW and CCW menus

With *TATE Arcade + menus* or *Menus only*, this script adds a folder to MiSTer's main menu, `_[ TATE CW ]` or `_[ TATE CCW ]`, with every vertical game
known to show the right way up on that cabinet. *Both CW and CCW*, under *Options*, adds both.

Each game is turned with its own Flip Screen DIP switch, the core's flip option, the game's test-menu
setting, a modified core, or MiSTer.ini scaler lines as a last resort. Games that can't be shown the right
way up are in *Other vertical games*, sorted by reason.

A new Install lists only the games whose ROMs are on the MiSTer and hides adult games. The games with missing ROMs are in
*Other vertical games*, *Missing ROMs*: add the ROMs and press Install, and they come back. If a ROM drive or network share is
disconnected during Install, the games it found there before stay in. When it finds no ROMs at all, every game stays in the
list. Both can be changed under *Options*, *Games*.

*Fix game buttons*, under *Options*, *Cores and fixes*, sets the buttons of the games in these menus: Coin on Select,
the main button on A, and none for Pause, Service, Test, cheats and save states. A button map saved for a game still
comes first. It can be turned off.

*One button layout*, on the same page, is off by default. With it on, Install sets the button maps saved for single games
aside, and all games in these menus use the button map made in MiSTer's normal main menu. Turn it off and press Install, or use
*Remove*, and the saved maps are back as they were.

*Undo last install*, under *Options*, goes back to the selections of the Install before the last one.

### Tested on a real cabinet

The entries of both menus were loaded on a MiSTer driving a 15 kHz CRT, and a webcam photographed the screen:
3,732 loads covering 1,732 different games on 307 cores. Games that don't output 15 kHz are in
*Other vertical games*, *Not 15 kHz*.

140 newer games come with Rodimus, one of the *Extra core authors*. All were started on a MiSTer. 28 of them were seen on
the CRT so far, 23 of those in CW only.

22 more came after that, all from *Extra core authors*: 15 on the new BurgerTime core of rmonic79, three with smojeFPGA and
four Flying Shark bootlegs with Rodimus. All 22 were seen on the CRT in CW, and 17 of them in CCW as well.

Three more came with Rodimus after that: Digger, Wanted and Cannon Ball. All three were seen on the CRT in CW and CCW.

The newest 333 come with RT-Cores, counting alternate versions. At least one game on 110 of its 126 cores was seen on a CRT
in both CW and CCW. The other versions use the same setting on the same core.

18 more RT-Cores games have known faults, such as missing sound. They come with *RT-Cores Beta*, a separate line under
*Extra core authors* that is off by default.

### Why not update_all's rotation folders?

Their rotation data follows MAME, not what each MiSTer core puts out, so many games come up upside down on a
rotated CRT. With the default settings they also list only about a quarter of the vertical games. MiSTer's
own screen rotation needs the HDMI scaler, so it does nothing on an analogue CRT.

## Modified cores

Some games only turn the right way with a modified core. These are installed next to the official cores,
never replace them, and are used only by the TATE menus. Turn them off under *Options*, *Cores and fixes*.
Details, credits and source: [CORES.md](CORES.md)

## Known issues and problems

See [KNOWN_ISSUES.md](KNOWN_ISSUES.md), or [open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues).

## Licence

This script and its game data: MIT, see [LICENSE](LICENSE). Copyright (c) 2026 rtype-cpu.

Each modified core keeps the licence of the core it is built from: [CORES.md](CORES.md). The modified MiSTer
program is GPL-3.0, like the original. The source of both is at
https://github.com/rtype-cpu/MiSTer-TATE-cores.

MRA files, saved settings, the fonts and the preview pictures keep their authors' terms:
[THIRD-PARTY.md](THIRD-PARTY.md).
