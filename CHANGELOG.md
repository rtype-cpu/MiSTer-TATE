# Changelog

## Script 1.6.0 (2026-12-24)

Press Install once after this update. TATE Arcade has six layouts and six themes, and every theme works in every layout: pick them under Options, TATE Arcade. The list looks as before until you do. 33 more games have a preview picture. Remove everything no longer leaves a folder behind.

## Script 1.5.0 (2026-12-24)

Press Install once after this update. A new install lists only the games whose ROMs are on the MiSTer (Only games with ROMs, under Options, Games). The others are in Other vertical games, Missing ROMs, and come back when their ROMs are there and Install is pressed. When no ROMs are found at all, every game stays in the list, TATE Arcade stays off on a new install, and Install says so. An update keeps the settings as they are. Fix Coin and Start buttons is now Fix game buttons and does more in the TATE menus: the game's main button is on A and the others follow it. Pause, Service, Test, cheats and save states are on no button, so nobody stops a game by accident. Game buttons that had no button get one, for example the second button of Tiger Heli and Exerion, and turning left in Gondomania. Saved button maps are not changed. DECO Test Tape is out of the menus: it shows no picture, and it isn't a game.

## Game data 2026.12.24.2 (2026-12-24)

DECO Test Tape is left out of both menus.

Changed (1):
- DECO Test Tape (DECO)

## Script 1.4.1 (2026-12-24)

Press Install once after this update. Coin and Start now work as they should in Tank Cocktail, Gorf (Program 1) and Juno First (Gottlieb); in Tank Cocktail they had been wrong since 1.2.0. TATE Arcade also runs on 31 kHz screens, when MiSTer.ini already sends 31 kHz to the menu; a 15 kHz setup stays at 15 kHz. 135 more games have a preview picture, and for a game that still has none the MiSTer takes one the first time it is played for longer than a minute. A power cut during Install no longer leaves TATE Arcade with a damaged program, and damaged pictures or a full storage no longer stop its list. After Remove, Install says how many changed settings were put back and how many wait for their games. Tempest in CCW and Tac/Scan in both menus could send more than 15 kHz to a CRT: in CW both now go through the scaler at 15 kHz (select Scaler games), in CCW they are under Other, Not 15 kHz. After an update the script asks for Install only when there is something to install.

## Game data 2026.12.24.1 (2026-12-24)

The Amazing Adventures of Mr. F. Lea is now in both menus. It comes with Rodimus, one of the *Extra core authors*. Tempest and Tac/Scan follow the video mode in MiSTer.ini, so on many setups they sent 31 kHz or more: in CW they now need *Scaler games*, which gives them 15 kHz, and in CCW they are in *Other vertical games*, *Not 15 kHz*.

Added (1):
- The Amazing Adventures Of Mr. F. Lea

Changed (2):
- Tac/Scan
- Tempest

## Script 1.4.0 (2026-12-23)

Install adds TATE Arcade, a front end that replaces MiSTer's menu: it lists the vertical games at power-on, and players can only pick and play. Hold Start for 5 seconds to leave a game. A new install turns it on where the MiSTer menu is on a 15 kHz CRT turned CW; an update leaves it off until it is turned on under Options, TATE Arcade. The main menu is shorter: Screen and Options. Hide adult games is on for a new install.

## Game data 2026.12.23.2 (2026-12-23)

Bombjack Twin (prototype) now counts as an adult game: *Hide adult games* takes it out of the menus.

## Game data 2026.12.23.1 (2026-12-23)

Fire Shark, Out Zone, Rally Bike, Truxton and Vimana now run on the official Toaplan1 core, in both menus. Run update_all, then Install. Without the new core on the MiSTer nothing changes. The older versions of these games leave the menus where the new one is there. The older cores never saved high scores; the new core can: turn on Autosave Scores in its menu.

Added (19):
- Fire Shark [MD]
- Out Zone [MD]
- Rally Bike - Dash Yarou [MD]
- Truxton - Tatsujin [MD]
- Vimana (World, Set 1) [MD]
- Fire Shark (Earlier) [MD]
- Fire Shark (Korea, Set 1, Easier) [MD]
- Fire Shark (Korea, Set 2, Harder) [MD]
- Jiao! Jiao! Jiao! (Hong Kong, 2P set) [MD]
- Same! Same! Same! (1P Set) [MD]
- Same! Same! Same! (1P Set, New Ver.) [MD]
- Same! Same! Same! (2P Set) [MD]
- Out Zone (Harder) [MD]
- Out Zone (Old Set) [MD]
- Out Zone (Older Set) [MD]
- Out Zone (Oldest Set) [MD]
- Out Zone (Zero Wing TP-015 PCB Conversion) [MD]
- Vimana (Japan) [MD]
- Vimana (World, Set 2) [MD]

## Script 1.3.0 (2026-12-23)

All the other screens now match the menu: start, updates, Install, Remove, ROM scan, status and problems. Each result says what was done, and each problem says what happened, what changed and what to do, with Try again. Remove shows what goes and what stays before it asks. Updating shows each part and its progress.

## Script 1.2.0 (2026-12-23)

New look: a shorter main menu, with everything else under Options. Every line has a button that shows its setting. The menu is drawn in one of eight art styles, picked at random at each start. New option, on by default: Fix Coin and Start buttons puts Coin on Select and Start on Start in the TATE menus; saved button maps are not changed. Press Install once after the update to apply it.

## Game data 2026.12.22.2 (2026-12-22)

FixEight, Batsugun, Dogyuun, Ghox, Grind Stormer, V-Five and Truxton II now run on the official ToaplanV25 and Toaplan2 cores, in both menus. Run update_all, then Install. Until the new cores are on the MiSTer, FixEight stays on the modified core. The older versions of these games leave the menus where the new one is there. FixEight high scores saved on the older core don't carry over. The Dogyuun location test isn't in the new core.

Added (29):
- Batsugun [MD]
- Dogyuun [MD]
- FixEight [MD]
- Ghox (spinner) [MD]
- Grind Stormer [MD]
- Truxton II - Tatsujin Oh [MD]
- Batsugun (Korean PCB) [MD]
- Batsugun (Special Version) [MD]
- Batsugun (older, set 1) [MD]
- Batsugun (older, set 2) [MD]
- Dogyuun (older set) [MD]
- Dogyuun (oldest set) [MD]
- FixEight (Europe, Taito license) [MD]
- FixEight (Hong Kong) [MD]
- FixEight (Hong Kong, Taito license) [MD]
- FixEight (Japan) [MD]
- FixEight (Japan, Taito license) [MD]
- FixEight (Korea) [MD]
- FixEight (Korea, Taito license) [MD]
- FixEight (Southeast Asia) [MD]
- FixEight (Southeast Asia, Taito license) [MD]
- FixEight (Taiwan) [MD]
- FixEight (Taiwan, Taito license) [MD]
- FixEight (USA) [MD]
- FixEight (USA, Taito license) [MD]
- Ghox (joystick) [MD]
- Ghox (joystick, older) [MD]
- Grind Stormer (older set) [MD]
- V-Five [MD]

## Script 1.1.0 (2026-12-22)

Extra core authors: Rodimus added. Rodimus puts its games in a folder of its own (_RodimusCores); Install now links the cores those games need into _Arcade/cores, and Remove takes the links out. Only the Rodimus games in the game list go into the menus. The Rodimus downloader file downloads all of its files, also when downloader.ini has a filter.

## Game data 2026.12.22.1 (2026-12-22)

Added (13):
- Dyger (Rodimus)
- Last Duel (Rodimus)
- Led Storm Rally 2011 (Rodimus)
- Mad Gear (Rodimus)
- Senjyo (Rodimus)
- Dyger (Korea, Set 2) (Rodimus)
- Last Duel (Bootleg) (Rodimus)
- Last Duel (Japan) (Rodimus)
- Last Duel (US Old Ver.) (Rodimus)
- Led Storm Rally 2011 (US) (Rodimus)
- Led Storm Rally 2011 (US, Prototype 12) (Rodimus)
- Led Storm (US) (Rodimus)
- Mad Gear (Japan) (Rodimus)

## Script 1.0.3 (2026-12-19)

Super Attract Mode: with the option on, SAM plays only the TATE games. Before, it also picked games from consoles and computers. Switching the option off puts SAM's earlier systems back.

## Script 1.0.2 (2026-12-19)

Install and Remove are faster: the storage is switched to its faster write mode for the job and put back when it ends. A first Install takes about 6 minutes.

## Script 1.0.0 (2026-12-19)

First release.

## Game data 2026.12.19.1 (2026-12-19)

First release: 1999 game rows.

## Cores pack 2026.12.19.1 (2026-12-19)

68 cores.

