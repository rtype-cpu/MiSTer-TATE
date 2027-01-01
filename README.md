# MiSTer-TATE

**Turn a MiSTer and a rotated screen into a plug-and-play vertical arcade.** Pick a game, press Start, play.

![TATE Arcade: the game list with a preview, the shooter tab and the letter page](docs/tate-arcade.png)

This script finds the vertical games on a MiSTer, turns each one the right way up, and puts them in **TATE Arcade**, a
list with pictures that works with a stick and buttons. Folders in MiSTer's normal main menu are there too, for those who
prefer them.

- **A tested TATE menu.** More than 3,600 entries in the CW and CCW menus were started and checked on a real
  15 kHz CRT. The games come up the right way, with no OSD changes.
- **Works like an x-in-1 board.** The MiSTer starts straight into the list, like a Pandora's Box. Players can't reach
  MiSTer's menu or settings.
- **Simple for players, and great for kids.** Pick a game with the stick, press Start to play, hold Start to come back.
  No keyboard needed, and no settings to change by accident.
- **Adult games are off by default.** Turn them on in the setup script.
- **The same Coin and Start buttons** in about 98% of games, without mapping each one.
- **126 brand new arcade cores.** [RT-Cores](#rt-cores), made in this project, add 202 vertical games.
- **Fast and responsive.** The list and its pictures keep up with the stick.
- **One script** to install, update and remove it all. Official cores and MRAs are never changed.

[What you need](#what-you-need) · [Install](#install) · [TATE Arcade](#tate-arcade) · [Install modes](#install-modes) ·
[RT-Cores](#rt-cores) · [CW and CCW menus](#the-cw-and-ccw-menus) · [Hardware](#recommended-hardware-for-an-arcade-machine) ·
[HDMI](#hdmi-screens-and-direct-video) · [What was tested](#what-was-tested) · [Known issues](KNOWN_ISSUES.md)

## What you need

- **A MiSTer set up with update_all.** This script works from the cores and MRAs already on the MiSTer.
- **A screen turned on its side,** CW (clockwise) or CCW (counterclockwise). A 15 kHz CRT is what this script is made for
  and tested on. 31 kHz, HDMI and direct video are new, and please report how they work: see
  [HDMI screens and direct video](#hdmi-screens-and-direct-video).
- **The ROMs of the games.** They are not included, and games without them don't start.
- **Controls set up in MiSTer.** An arcade stick or control board has to be set up once in MiSTer's own menu, with
  *Define joystick buttons*. Standard gamepads work without that.

For an arcade machine, see the [recommended hardware](#recommended-hardware-for-an-arcade-machine).

## Install

1. Run update_all.
2. Download [`rt-tate-setup.sh`](https://github.com/rtype-cpu/MiSTer-TATE/releases/latest/download/rt-tate-setup.sh)
   and copy it to `/media/fat/Scripts/`.
3. Run **rt-tate-setup** from the Scripts menu, with the MiSTer online.
4. Set **Screen** to match the monitor, CW or CCW. The setup turns with it: when its text is the right way up, the setting is right.
5. Check **Mode** ([below](#install-modes)), and press **Install**. It shows what it will install and asks first.
6. For the games of [RT-Cores](#rt-cores), run update_all again, then this script, and press **Install** once more.

![The setup script's main page](docs/setup.png)

The first Install downloads about 107 MB, most of it modified cores. It takes a few minutes, depending on the connection,
and longer with the CW and CCW folders.

- **New games:** after update_all, run this script again and press **Install**.
- **A game is missing?** *Show missing games*, under *Options*, *Games*, shows the ROM files each game needs, the MAME set they are in and
  the folder they go in.
- **Changed your mind?** *Undo last install*, under *Options*, goes back to the selections of the Install before the last one.
- **Remove** takes everything out again.

## TATE Arcade

TATE Arcade is a frontend that opens in place of MiSTer's menu.

| Control | In the list | In a game |
| --- | --- | --- |
| Stick up / down | Pick a game | |
| Stick left / right | Previous page / next page | |
| Button B | Next category: all games, shooters, action, puzzle | |
| Button A | Open the A-Z screen | |
| Start | Play | Hold 5 seconds to leave |

On the A-Z screen, pick a letter to jump to its games, or push the stick up to the top row to pick a category. A is the
button for *Menu: OK* in MiSTer's *Define joystick buttons*, and B the one for *Menu: Back*.

### Options

These are under *Options*, *TATE Arcade*, in the setup script. Press **Install** to apply a change.

| Option | What it does | Default |
| --- | --- | --- |
| *Layout* and *Theme* | How the list looks: six layouts, each in six themes. Players can't change them from the list | |
| *Even game volume* | Loud games are turned down, and quiet ones up when their core can do that. A volume you set for a game stays | On |
| *Start at power-on* | The MiSTer starts straight into the list. Off: it starts as a normal MiSTer | On |
| *Attract mode* | Shows the games one after the other while nobody plays | Off |
| *Start adds a coin* | Start puts a coin in first, for machines without a Coin button | Off |
| *Hold Start for MiSTer* | Holding Start for 10 seconds in the list opens MiSTer's menu | Off |
| *Stick repeat* | How fast a held stick runs through the list. A short push is always one step | Normal |

![The six layouts, each in the six themes](docs/tate-arcade-themes.png)

In the *Letters* layout, left and right go to the previous and the next letter, and there are no categories.

<details>
<summary><b>More about Attract mode</b></summary>

- It starts after 5 minutes at the list, and changes the game every 3 minutes, in random order. The page has other times to pick from.
- **To play,** press a button: the changes stop and that game stays. Hold Start to get back to the list, which opens at that game.
- The games are silent until a button is pressed. *Game sound* turns the sound on.
- A game that a player started and left makes way after a while too. *Take over idle games* turns that off.
- It shows only games that Install put in the list and that have their ROMs. Adult games show only when they are turned on.
- Controllers wired to the core (SNAC or DB15) can't be seen, so the games go on changing while someone plays on one. Leave
  *Attract mode* off with those.

</details>

<details>
<summary><b>More about Start adds a coin</b></summary>

Each press of Start in a game puts a coin in first, also on continue screens. It works in games started from the TATE Arcade
list, not from MiSTer's own menu.

- For two players: when nothing starts, press Start for player 2 again. That adds the second credit.
- A press of Start during play adds a credit.
- It works with a stick or gamepad, not with the keys of a keyboard.

</details>

<details>
<summary><b>More about sound, pictures and MiSTer's program</b></summary>

- *Even game volume* only affects games started from TATE Arcade. MiSTer has steps of 6 dB, which leaves small differences.
- The preview pictures come after Install, in the background: up to 15 MB from the public
  [libretro thumbnails](https://github.com/libretro-thumbnails) collection and, for games it doesn't have, from this project's
  [own collection](https://github.com/rtype-cpu/MiSTer-TATE-pictures). The list works without them. For the few games that
  are in neither, the MiSTer takes a picture itself the first time it is played for longer than a minute.
- MiSTer runs a modified copy of its main program, because the official one can't lock its menu. The official file stays in
  place. *Show status*, under *Options*, *Updates and status*, says when MiSTer has a newer version than the copy.
- Super Attract Mode is paused, and comes back when TATE Arcade or *Start at power-on* is turned off. *Attract mode* does the
  same job in the list.

</details>

### Getting back to MiSTer's menu

- **With a keyboard:** press **Esc** while the list is showing, then **Y**.
- **Without one:** turn on *Hold Start for MiSTer* first, then hold Start for 10 seconds in the list. It is off by default,
  because players can use it as well.

**To open the list again,** run **TATE_Arcade** from Scripts. While *Start at power-on* is on, *Reboot* in MiSTer's menu does it too.

**For a MiSTer that plays more than vertical games,** turn off *Start at power-on*. The MiSTer then starts as a normal one, with
its own menu and settings. Run **TATE_Arcade** from Scripts to open the list, and hold Start for 10 seconds in the list to get
the normal MiSTer back.

**To take TATE Arcade out for good,** open MiSTer's menu, run **rt-tate-setup** from Scripts and press **Remove**. Without a
keyboard, use SSH and restart the MiSTer after it:

```
/media/fat/Scripts/rt-tate-setup.sh arcade off
```

## Install modes

*Mode*, on the main page of the setup script, picks what Install puts on the MiSTer:

| Mode | When the MiSTer starts | CW or CCW folder in MiSTer's normal main menu |
| --- | --- | --- |
| *TATE Arcade only* | The TATE Arcade frontend | No |
| *TATE Arcade + menus* | The TATE Arcade frontend | Yes |
| *Menus only* | MiSTer's normal main menu, no frontend | Yes |

- *TATE Arcade only* suits a cabinet, and writes far fewer files. *Folders*, *Both CW and CCW* and *Super Attract Mode*
  are for the other two modes. Their settings are kept for a change of mode.
- *Menus only* works with every screen and with Super Attract Mode.
- **To change the mode,** pick another one and press Install. High scores, saves, changed settings and button maps stay.
- **A new Install** starts on *TATE Arcade only*. It starts on *Menus only* where TATE Arcade can't run, or when there are no
  ROMs on the MiSTer. The *Install mode* page says why.
- **An update** keeps what is installed, and never turns TATE Arcade on by itself.

## RT-Cores

[RT-Cores](https://github.com/rtype-cpu/MiSTer-RT-Cores) are brand new cores for MiSTer, made in this project. As far as is
known, no other core developer has released them for MiSTer yet. There are 126 of them, with 202 vertical games. That page lists the
games and the ROMs they need.

They are on by default: Install adds them to update_all, which then downloads them. To leave them out, turn RT-Cores off under
*Options*, *Extra core authors*. That page has the cores of 15 other authors too, which are off by default.

18 more games have known faults, such as missing sound. They come with *RT-Cores Beta*, a separate line there that is off by
default.

## More vertical games

*More vertical games*, under *Options*, *Extra core authors*, adds 26 games whose cores update_all doesn't have, such as
Raiden Fighters, Mushihime-Sama, Nebulas Ray and Speed Race. Most of them aren't in any known downloader list and would
normally have to be copied to the SD card by hand. It is off by default. Install downloads the cores and MRA files from
their authors' GitHub pages and checks each file. The cores for Fire Trap and the four Taito B games come from this project,
because the released ones have faults. The ROMs aren't included. A merged MAME 0.289 ROM set has them all, and
*Show missing games* says which are needed.

Monaco GP runs on [pippazzu's core](https://github.com/pippazzu/Arcade-MonacoGP_MiSTer), with this on or off.

## The CW and CCW menus

With *TATE Arcade + menus* or *Menus only*, this script adds a folder to MiSTer's main menu, `_[ TATE CW ]` or
`_[ TATE CCW ]`, with every vertical game known to show the right way up on that cabinet. *Both CW and CCW*, under *Options*,
adds both. The games can be sorted into folders by A-Z, year and more, with one for the games new since the last Install, and
Super Attract Mode can be set to play only these games.

Each game is turned with its own Flip Screen DIP switch, the core's flip option, the game's test-menu setting, a modified
core, or MiSTer.ini scaler lines as a last resort. Games that can't be shown the right way up are in *Other vertical games*,
sorted by reason.

### Games and buttons

These options are for the folders and for TATE Arcade.

| Option | What it does | Default |
| --- | --- | --- |
| *Only games with ROMs* | Leaves out the games with missing ROMs. Add the ROMs and press Install, and they come back | On for a new Install |
| *Hide adult games* | Leaves adult games out of every list | On for a new Install |
| *Fix game buttons* | Coin on Select, the main button on A, and none for Pause, Service, Test, cheats and save states. A button map saved for a game comes first | On |
| *Consistent controls* | All games in these menus use the button map made in MiSTer's normal main menu. Maps saved for single games are set aside, and come back when it is turned off | Off |

The first two are under *Options*, *Games*, the other two under *Options*, *Cores and fixes*. If a ROM drive or network share
is disconnected during Install, the games it found there before stay in. When it finds no ROMs at all, every game stays in
the list. There are fixes for games that don't load, reset or show the wrong colours too, and an option to hide 50 Hz games.

### Why not update_all's rotation folders?

Their rotation data follows MAME, not what each MiSTer core puts out, so many games come up upside down on a
rotated CRT. With the default settings they also list only about a quarter of the vertical games. MiSTer's
own screen rotation needs the HDMI scaler, so it does nothing on an analogue CRT.

## Recommended hardware for an arcade machine

These boards connect a MiSTer to an arcade machine with a JAMMA connector. The machine's own 15 kHz monitor, sticks and
buttons are used.

- **[MiSTercade](https://misteraddons.com/products/mistercade)** by MiSTer Addons: a JAMMA board for a MiSTer with a
  DE10-Nano. The V1 was tested.
- **[Multisystem2 Arcade system (JAMMA)](https://heber.co.uk/multisystem2-arcade-system/)** by Heber: a complete MiSTer
  on one JAMMA board, with no DE10-Nano needed.

Both were used extensively in real cabinets to test this project, most of all the MiSTercade. Other JAMMA boards for the
MiSTer may work too, but weren't tested.

## HDMI screens and direct video

This script is made for a turned CRT, and that is where the games were tested. HDMI and direct
video are new: please test and [report any issues](https://github.com/rtype-cpu/MiSTer-TATE/issues).

| Setup | What to do |
| --- | --- |
| 31 kHz CRT | Works when `MiSTer.ini` already sends 31 kHz to the MiSTer's menu. A 15 kHz setup always stays at 15 kHz |
| HDMI into a turned screen | Set *Screen* to CW or CCW, pick a *Mode* with TATE Arcade, and set *Screen type* to HDMI |
| Direct video into a scaler, turned screen | Set *Screen* to CW or CCW |
| Direct video into a scaler, screen not turned | Set *Screen* to CW and let the scaler turn the picture 90° clockwise |
| HDMI into a screen that isn't turned | Use MiSTer's normal menus. This script isn't needed |

<details>
<summary><b>More about HDMI, direct video and scalers</b></summary>

- **Direct video** (`direct_video=1`) skips MiSTer's scaler. *Scaler games* can't be turned that way, and go to
  *Other vertical games*. Install doesn't change the `direct_video` line. TATE Arcade should work with it in theory.
- **`direct_video=2`:** MiSTer uses direct video when it finds an HDMI to VGA converter, and a normal picture for any other
  screen. TATE Arcade follows what MiSTer picks. Set *Screen type* to the screen used without the converter. *Scaler games*
  go to *Other vertical games* here too.
- **Screen type** is on *Auto* when `MiSTer.ini` doesn't say whether the screen is a CRT or HDMI. The list is then drawn for a
  CRT, and looks stretched on HDMI. Set *Screen type* to HDMI to fix that, but only when no CRT
  is connected.
- **Turning the picture in the scaler:** the RT4K Pro can do it, and the Morph 4K from firmware v4. The RT4K CE can't, and
  needs a turned screen. With a turned screen, switch off any automatic rotation in the scaler.
- **HDMI without direct video:** some cores rotate the picture themselves. TATE Arcade switches that off for the games it
  starts, and saved core settings stay as they are. In the CW and CCW folders, change it in the core's own menu if a
  game comes up sideways. *Scaler games* can't be turned on with HDMI. Don't connect a 15 kHz CRT at the same time.

</details>

## What was tested

The entries of both menus were loaded on a MiSTer driving a 15 kHz CRT, and a webcam photographed the screen:
3,732 loads covering 1,732 different games on 307 cores. Games that don't output 15 kHz are in
*Other vertical games*, *Not 15 kHz*.

These came later, all from the *Extra core authors* page:

| Games | From | Seen on a CRT |
| --- | --- | --- |
| 333, counting alternate versions | RT-Cores | At least one game per core was checked on a real CRT in both CW and CCW, for 110 of the 126 cores. The other versions use the same setting |
| 143 | Rodimus | 31 so far, 23 of those in CW only. All were started on a MiSTer |
| 26 | *More vertical games* | 24 in at least one direction. The other two were started on a MiSTer |
| 22 | rmonic79 (BurgerTime core), smojeFPGA, Rodimus (Flying Shark bootlegs) | All in CW, 17 of them in CCW as well |

## Modified cores

Some games only turn the right way, or run without faults, with a modified core. These are installed next to the official cores,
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
