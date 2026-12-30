# Cores

This page lists the two kinds of cores that come from this project:

- [Modified cores](#modified-cores): other authors' cores with a small change, mostly so that a game can be turned the right way
  up. [Go to the list](#list-of-modified-cores).
- [RT-Cores](#rt-cores): brand new cores, with a link for every game.

## Modified cores

Some games can only be shown the right way up with a modified core. These are named `RT-<official core>[-AddFlip]_<date>.rbf`,
installed next to the official cores (which are never changed) only when *Modified core files* is
selected, and used only by the TATE menu entries. The core files are in the release zips, not in git.

### Priorities, in order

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

### Current status (December 2026)

- 70 modified cores, used by 276 games (MRAs), all in the cores pack.
- 218 of those games use the board's own flip (priorities 1 and 2), 38 an added flip with no delay,
  14 a frame-buffer flip. One is a colour fix with no flip (Monaco GP).
- 19 pull requests to core authors so far: 3 merged (Defender: Colony 7, Mr. Jong, Exerion), 14 open,
  2 closed.
- With all of them in place, about 200 games in each menu (CW and CCW) are there only through a
  modified core, MRA or game fix.

### Frame-buffer and added flips

A few boards never had a flip and the only way to add one was a **frame buffer**: the picture is stored
and sent out reversed, one frame (1/60 s) late. These are APB (9 sets), Turbo, Dirt Fox and Metal Hawk
(2 sets) in CCW, and Tank Cocktail (one field late). They are marked in `vertical_menus/cores/EXTRA.txt`
and in `games.csv` (column `flip_impl`: `framebuffer`).

Three other cores add a flip by reading picture memory that is already there (a frame store) in reverse, with no extra
buffer or lag: Atomiswave (4 games, the system's own frame buffer), Leland football (8 sets) and Asylum
(the official core's own frame store). These systems never had a flip, so it is marked as added
functionality.

### Options

All under *Modified cores and fixes*:

- *Frame-buffer flip cores* (selected unless turned off; only with *Modified core files*): not selected,
  these games are left out, so they use the stock core and go to the Other folder. Its help pages list
  the games.
- *Modified MRAs* (this project's own MRA files for games on official cores) and *Game fixes*: both
  selected unless turned off. Not selected, the official MRA is used.

### Credits, licences and source

This script and its game data are under the MIT licence. Each modified core is a separate work: it is built from
its author's public source with a small change, and it stays under that core's own licence, as listed below. The
change is released under the core's own licence. The complete source of each file is in the release, next to the cores pack, as
`<core file name>-source.tar.gz`. The source notes and the change for each core can also be read at
https://github.com/rtype-cpu/MiSTer-TATE-cores.

Where the Licence column says "none stated", the author's repository gives no licence. Those cores are included with
credit to their authors, who keep all rights; anyone who wants to reuse them should ask the author.

✅ The author's own released core now does what the change was for, and this script uses that core. The modified core is only used until the author's release is on the MiSTer.

⏳ The change is in the author's source, but this script still uses the modified core until the author's release has it and is tested.

### List of modified cores

Each core file name links to its source notes and the change.

| Core file | Based on | Author | Licence | Change |
|---|---|---|---|---|
| [RT-1945kIII_20261229](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-1945kIII_20261229) | [shmupfan/Arcade-1945kIII_MiSTer](https://github.com/shmupfan/Arcade-1945kIII_MiSTer) @ aec2ab8 | shmupfan | GPL-3.0 | memory timing only: the SDRAM clock runs 1.3 ns earlier and each data pin has its own output enable register, against freezes on some MiSTers, not a flip |
| [RT-Argus_20261213b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Argus_20261213b) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; some file headers: GPL-3.0-or-later | 15.23 kHz retime, terrain right while flipped, added 30 pixel sync adjust |
| [RT-AtariTetris-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-AtariTetris-AddFlip_20261210) | [MiSTer-devel/Arcade-ATetris_MiSTer](https://github.com/MiSTer-devel/Arcade-ATetris_MiSTer) @ e40df87 | see the repository | GPL-3.0 | added flip (OSD Flip 180, mirrored playfield fetch counters) |
| ✅ [RT-AtomiswaveDV1-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-AtomiswaveDV1-AddFlip_20261210) | [decoryah/Arcade-Atomiswave_MiSTer](https://github.com/decoryah/Arcade-Atomiswave_MiSTer) @ 94df16f | decoryah | GPL-3.0 | **This script now uses the author's own core, AtomiswaveDV1.** Added flip (OSD Flip 180, reads the core's own scan-out frame buffer in reverse) |
| [RT-CaveBanpresto_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-CaveBanpresto_20261210) | [MiSTer-devel/Arcade-CaveBanpresto_MiSTer](https://github.com/MiSTer-devel/Arcade-CaveBanpresto_MiSTer) @ e0a4762 | TheJesusFish | GPL-3.0 | power-on second CPU reset for the older Air Gallet sets |
| [RT-CrazyKong_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-CrazyKong_20261211) | [MiSTer-devel/Arcade-CrazyKong_MiSTer](https://github.com/MiSTer-devel/Arcade-CrazyKong_MiSTer) @ cb5ebe4 | see the repository | GPL-2.0-or-later | board flip latches wired, XOR new OSD Flip Screen; Cabinet DIP polarity fix |
| [RT-Daikaiju_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Daikaiju_20261211) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; some file headers: GPL-3.0-or-later | retime to 15.625 kHz + fix of the board-flip background row order |
| [RT-DataEastLiberation-BW_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-DataEastLiberation-BW_20261211) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-2.0-or-later | B-Wings cocktail flip bit XOR the OSD Flip Screen (board); includes the Liberation changes |
| [RT-DataEastLiberation_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-DataEastLiberation_20261210) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-2.0-or-later | OSD Flip Screen (board) XOR the board flip latch + text-layer double-flip fix |
| [RT-Deco156Simple_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Deco156Simple_20261211) | [MiSTer-devel/Arcade-Deco156Simple_Mister](https://github.com/MiSTer-devel/Arcade-Deco156Simple_Mister) @ 2a5bdc7 | see the repository | GPL-3.0 | the game's own test-menu flip bit honoured (tile counters and sprites reversed) |
| ⏳ [RT-Defender_20261209](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Defender_20261209) | [MiSTer-devel/Arcade-Defender_MiSTer](https://github.com/MiSTer-devel/Arcade-Defender_MiSTer) @ 041e62c | see the repository | GPL-2.0-or-later | **Merged by the author, not released yet.** Colony 7 gets the board flip; Flip Screen shown in the OSD |
| [RT-DoCastle_20261214](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-DoCastle_20261214) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated upstream | OSD Flip Screen (board) toggles the board flip latch + sprite line-buffer fix |
| ✅ [RT-FixEight_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-FixEight_20261212) | [TheJesusFish/Arcade-FixEight_MiSTer](https://github.com/TheJesusFish/Arcade-FixEight_MiSTer) @ e7e4604 | TheJesusFish | GPL-2.0-or-later | **This script now uses the official core, ToaplanV25.** EEPROM (test-menu settings incl. screen reverse) saved in NVRAM + reversed text position fix. |
| [RT-IremM62_20261213b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-IremM62_20261213b) | [MiSTer-devel/Arcade-IremM62_MiSTer](https://github.com/MiSTer-devel/Arcade-IremM62_MiSTer) @ 8324124 | see the repository | GPL-2.0-or-later | board flip (game flip register XOR Flip Screen DIP) with sprite and scroll offsets |
| [RT-JalecoMS32_20261219](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-JalecoMS32_20261219) | [ppriest/Arcade-JalecoMS32_MiSTer](https://github.com/ppriest/Arcade-JalecoMS32_MiSTer) @ 0d0613d | ppriest | GPL-3.0 | V60 ROTC write fix + Flip Screen implemented |
| [RT-Joust2-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Joust2-AddFlip_20261210) | [MiSTer-devel/Arcade-Joust2_MiSTer](https://github.com/MiSTer-devel/Arcade-Joust2_MiSTer) @ dd09dfa | see the repository | GPL-2.0 | new OSD Flip Screen XOR the board flip latch (scanner reads backwards) |
| [RT-Leland-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Leland-AddFlip_20261210) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-3.0-or-later | added flip (OSD Flip 180, CRT retimer reads its frame store backwards) |
| [RT-MCR1_20261213b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-MCR1_20261213b) | [MiSTer-devel/Arcade-MCR1_MiSTer](https://github.com/MiSTer-devel/Arcade-MCR1_MiSTer) @ 1621677 | see the repository | GPL-2.0-or-later | flipped sprites aligned, Kick (cocktail) unmirrored, added 17 pixel sync move while flipped |
| [RT-MCR2_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-MCR2_20261211) | [MiSTer-devel/Arcade-MCR2_MiSTer](https://github.com/MiSTer-devel/Arcade-MCR2_MiSTer) @ 6a8c78f | see the repository | GPL-2.0-or-later | board cocktail flip latch wired to video, XOR OSD Flip Screen |
| [RT-MCR3Scroll-AddFlip_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-MCR3Scroll-AddFlip_20261211) | [MiSTer-devel/Arcade-MCR3Scroll_MiSTer](https://github.com/MiSTer-devel/Arcade-MCR3Scroll_MiSTer) @ 7256848 | see the repository | GPL-2.0-or-later | added flip (OSD Flip 180, whole picture turned in the core) |
| [RT-Metro_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Metro_20261211) | [decoryah/Arcade-Metro_MiSTer](https://github.com/decoryah/Arcade-Metro_MiSTer) @ 59bd175 | decoryah | GPL-3.0 | Varia Metal follows the game's own flip bit (1 line, plus core name) |
| ⏳ [RT-MrJong-HAdjust_20261209](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-MrJong-HAdjust_20261209) | [MiSTer-devel/Arcade-MrJong_MiSTer](https://github.com/MiSTer-devel/Arcade-MrJong_MiSTer) @ d99e9c7 | see the repository | GPL-2.0 | **Board flip merged by the author, not released yet.** Added OSD Flip Screen and Flip H Adjust: 180 flip in the video renderer and an offset for the flipped picture |
| [RT-NamcoS2MH_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-NamcoS2MH_20261211) | [kuzearcade/Arcade-NamcoSystem2_MiSTer](https://github.com/kuzearcade/Arcade-NamcoSystem2_MiSTer) @ 23e0ae7 | kuzearcade | GPL-3.0 | OSD flip black screen fixed (flip buffer moved off the DDR ROM-load address); Metal Hawk bitstream (NamcoS2_MH.qsf) |
| [RT-NamcoS2STD_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-NamcoS2STD_20261211) | [kuzearcade/Arcade-NamcoSystem2_MiSTer](https://github.com/kuzearcade/Arcade-NamcoSystem2_MiSTer) @ 23e0ae7 | kuzearcade | GPL-3.0 | OSD flip black screen fixed (flip buffer moved off the DDR ROM-load address); standard bitstream, seed 704 |
| [RT-NextSpaceMD-AddFlip_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-NextSpaceMD-AddFlip_20261211) | [MiSTer-devel/Arcade-NextSpace_MiSTer](https://github.com/MiSTer-devel/Arcade-NextSpace_MiSTer) @ 70f89d5 | va7deo | GPL-2.0 | added flip (OSD Flip 180 XOR the core's flip register in the sprite renderer) |
| [RT-PWB351024A_20261214](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-PWB351024A_20261214) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-3.0-or-later | 16 pixel offset for tiles and sprites with the Flip Screen DIP on (Devastators) |
| [RT-Pacman-JrFlip_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Pacman-JrFlip_20261213) | [MiSTer-devel/Arcade-Pacman_MiSTer](https://github.com/MiSTer-devel/Arcade-Pacman_MiSTer) @ 6b5ccb0 | see the repository | GPL-2.0-or-later | Flip Screen turns the Jr. Pac-Man background layout and scroll too |
| [RT-PsikyoSH2_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-PsikyoSH2_20261210) | [MiSTer-devel/Arcade-PsikyoSH2_MiSTer](https://github.com/MiSTer-devel/Arcade-PsikyoSH2_MiSTer) @ c0d6144 | see the repository | GPL-2.0-or-later | game's test-menu Screen = Reverse honoured (register 0x0C flip bits) |
| [RT-QBert-Krull_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-QBert-Krull_20261211) | [MiSTer-devel/Arcade-QBert_MiSTer](https://github.com/MiSTer-devel/Arcade-QBert_MiSTer) @ 1003036 | see the repository | GPL-2.0 | Krull made to run on the Q*bert core (tile RAM writes, inputs, ROM offsets, sound ROM); no flip change |
| [RT-RingKing_20261211](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-RingKing_20261211) | [MiSTer-devel/Arcade-RingKing_MiSTer](https://github.com/MiSTer-devel/Arcade-RingKing_MiSTer) @ cbd3223 | see the repository | GPL-2.0 | board flip latch (D800 bit 7) wired, XOR new OSD flip; mirrored render coordinates |
| [RT-Robotron_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Robotron_20261210) | [MiSTer-devel/Arcade-Robotron_MiSTer](https://github.com/MiSTer-devel/Arcade-Robotron_MiSTer) @ a83916f | see the repository | GPL-2.0-or-later | board screen-flip line driven from the OSD, pixel pair swapped while flipped |
| [RT-SMSSysE-AddFlip_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SMSSysE-AddFlip_20261212) | [MiSTer-devel/SMS_MiSTer](https://github.com/MiSTer-devel/SMS_MiSTer) @ bb77fbd | see the repository | GPL-2.0-or-later | added flip for System E (lines drawn in reverse order + one-line buffer) |
| [RT-SMSSysE-GameFlip_20261213b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SMSSysE-GameFlip_20261213b) | [MiSTer-devel/SMS_MiSTer](https://github.com/MiSTer-devel/SMS_MiSTer) @ bb77fbd | see the repository | GPL-2.0-or-later | OSD Game Flip: the game's own cocktail flip enabled by substituting 40 program bytes on ROM reads, plus 8 pixel sync move |
| [RT-SSV_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SSV_20261210) | [zakk4223/SVV](https://github.com/zakk4223/SVV) @ 6e83ce5 | zakk4223 | GPL-3.0 | Flip Screen DIP turns the whole picture (tilemaps mirrored, sprites repositioned) |
| [RT-ScooterShooter_20261213b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-ScooterShooter_20261213b) | [MiSTer-devel/Arcade-ScooterShooter_MiSTer](https://github.com/MiSTer-devel/Arcade-ScooterShooter_MiSTer) @ 8f8b9a9 | see the repository | GPL-3.0 | sprites mirrored by the 005849 when its flip bit is set; picture blanked outside the window |
| [RT-Scramble-Shade_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Scramble-Shade_20261213) | [MiSTer-devel/Arcade-Scramble_MiSTer](https://github.com/MiSTer-devel/Arcade-Scramble_MiSTer) @ 52b7b50 | MikeJ | GPL-2.0-or-later | background shading follows the core's own Flip Vertical (15 added, 2 removed) |
| [RT-Sega82-MonacoGP_20261225](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Sega82-MonacoGP_20261225) | [RodimusFVC/Arcade-Sega82_MiSTer](https://github.com/RodimusFVC/Arcade-Sega82_MiSTer) @ 1a6afc4 | Rodimus | none stated for the repository | Monaco GP drawn in the colours of Sega's circuit drawings: grey road, green belts and yellow lines beside it, yellow land, shrubs and houses on black (37 added, 26 removed), not a flip |
| [RT-SegaVCO-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SegaVCO-AddFlip_20261210) | [MiSTer-devel/Arcade-SegaVCO_MiSTer](https://github.com/MiSTer-devel/Arcade-SegaVCO_MiSTer) @ a7536fc | see the repository | GPL-3.0 | added flip: frame buffer, one frame late (Turbo), OSD Flip 180 (added) |
| [RT-SegaVICZ80-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SegaVICZ80-AddFlip_20261210) | [MiSTer-devel/Arcade-SegaVICZ80_MiSTer](https://github.com/MiSTer-devel/Arcade-SegaVICZ80_MiSTer) @ 16386ff | JimmyStones | GPL-3.0-or-later | added flip: video RAM read mirrored, no buffer (Pulsar), OSD Flip 180 (added) |
| [RT-SkySmasher_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SkySmasher_20261212) | [rmonic79/Arcade_SkySmasher_MiSTer](https://github.com/rmonic79/Arcade_SkySmasher_MiSTer) @ 30caa1a | rmonic79 | GPL-3.0 | board flip made to work, CW text position fixed |
| [RT-SpaceInvaders-PolarisBg_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SpaceInvaders-PolarisBg_20261213) | [MiSTer-devel/Arcade-SpaceInvaders_MiSTer](https://github.com/MiSTer-devel/Arcade-SpaceInvaders_MiSTer) @ db34f40 | three original authors named in the README credits | GPL-2.0-or-later | Polaris sky/sea split and clouds follow the flip (3 lines) |
| [RT-Starforce_20261212c](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Starforce_20261212c) | [MiSTer-devel/Arcade-StarForce_MiSTer](https://github.com/MiSTer-devel/Arcade-StarForce_MiSTer) @ 0075f46 | madoov | GPL-2.0 | stock OSD Flip Screen wired to the board flip line, scroll and sprite offsets adjusted (29 added, 6 removed) |
| [RT-Suna8bit_20261214](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Suna8bit_20261214) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated upstream | Brick Zone: Flip Screen DIP no longer black, whole picture turned (5 code lines) |
| [RT-SuperBreakout-AddFlip_20261212b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-SuperBreakout-AddFlip_20261212b) | [MiSTer-devel/Arcade-SuperBreakout_MiSTer](https://github.com/MiSTer-devel/Arcade-SuperBreakout_MiSTer) @ ec08090 | see the repository | GPL-3.0 | added flip: video counters mirrored, no buffer (OSD Flip 180 (added)) |
| [RT-TaitoAsuka_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TaitoAsuka_20261213) | [MiSTer-devel/Arcade-TaitoAsuka_MiSTer](https://github.com/MiSTer-devel/Arcade-TaitoAsuka_MiSTer) @ 747a777 | rmonic79 | GPL-2.0 | flipped text layer 7 px offset fixed (2 lines) |
| [RT-TaitoF2_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TaitoF2_20261213) | [MiSTer-devel/Arcade-TaitoF2_MiSTer](https://github.com/MiSTer-devel/Arcade-TaitoF2_MiSTer) @ 664dbb7 | see the repository | GPL-2.0 | Drift Out (Cameltry conversion): program ROM map 256 KB to 512 KB (1 line), not a flip |
| [RT-Tank-AddFlip_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Tank-AddFlip_20261212) | [MiSTer-devel/Arcade-Tank_MiSTer](https://github.com/MiSTer-devel/Arcade-Tank_MiSTer) @ 7a29460 | RetroShrimp | GPL-3.0-or-later | added flip: field store read backwards, one field late (OSD Flip 180 (added)) |
| [RT-TankBattalion-AddFlip_20261212b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TankBattalion-AddFlip_20261212b) | [MiSTer-devel/Arcade-TankBattalion_MiSTer](https://github.com/MiSTer-devel/Arcade-TankBattalion_MiSTer) @ d176dad | MiSTerRetroWolf | none stated upstream | added flip: video counters mirrored, no buffer (OSD Flip Screen (added)) |
| [RT-TomSVRGalpin-AddFlip_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TomSVRGalpin-AddFlip_20261212) | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: bitmap, tilemap and sprites read mirrored, no buffer (22 added, 5 removed) |
| [RT-TomSVRGumbo-AddFlip_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TomSVRGumbo-AddFlip_20261212) | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: tile line and line buffer read mirrored, no buffer (11 added, 4 removed) |
| [RT-TomSVRLeland-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TomSVRLeland-AddFlip_20261210) | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: reads the core's own retimer frame store in reverse, no extra buffer |
| [RT-TomSVRSqixMcuFix_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TomSVRSqixMcuFix_20261213) | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | board flip latch implemented + MCU bit-write fix (6 lines from upstream jtcores) |
| [RT-TomSVRYs16-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TomSVRYs16-AddFlip_20261210) | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: scroll layers and sprites read mirrored via line buffer, no frame buffer (Paparazzi) |
| [RT-TraverseUSA_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-TraverseUSA_20261213) | [MiSTer-devel/Arcade-TraverseUSA_MiSTer](https://github.com/MiSTer-devel/Arcade-TraverseUSA_MiSTer) @ b119f65 | Dar | GPL-2.0-or-later | timing fix: 282 lines at 55.41 Hz instead of 312 at 50.08 Hz (2 lines), not a flip |
| [RT-Zaccaria_20261214](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-Zaccaria_20261214) | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-3.0-or-later | flip column fix: per-column scroll and colour read in reverse while the core's flip switch is on (3 lines + 4 wiring) |
| [RT-atarisys2-AddFlip_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-atarisys2-AddFlip_20261210) | [MiSTer-devel/Arcade-AtariSystem2_MiSTer](https://github.com/MiSTer-devel/Arcade-AtariSystem2_MiSTer) @ 7419172 | see the repository | GPL-3.0-or-later | added flip: full-frame DDRAM frame buffer, one frame late (APB), OSD Flip 180 (added) |
| [RT-freeze_20261210](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-freeze_20261210) | [MiSTer-devel/Arcade-Freeze_MiSTer](https://github.com/MiSTer-devel/Arcade-Freeze_MiSTer) @ 5ce17bd | see the repository | GPL-2.0 | OSD Flip Screen drives the board's own flip latch outputs |
| ⏳ [RT-jtbubl-McuFix_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jtbubl-McuFix_20261212) | [jotego/jtcores](https://github.com/jotego/jtcores) @ e379464 | jotego | GPL-3.0 | **The author's own core has the same fix since 2026-12-27. The script still uses this one.** MCU fix: Tokio demo freeze (4 lines in jtkunio_mcu.v) |
| [RT-jtf1gpr2_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jtf1gpr2_20261212) | [jotego/jtcores](https://github.com/jotego/jtcores) @ f58e096 | asturur | GPL-3.0-or-later | flipped text layer offsets fixed (2 values) |
| [RT-jtkchamp-NmiFix_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jtkchamp-NmiFix_20261212) | [jotego/jtcores](https://github.com/jotego/jtcores) @ e379464 | jotego | GPL-3.0 | load fix: NMI enable cleared at reset (1 line) |
| [RT-jts16_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jts16_20261212) | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | board flip wired to OSD (Board flip, status bit 15) |
| [RT-jts16b_20261212](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jts16b_20261212) | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | board flip wired to OSD (Board flip, status bit 15) |
| [RT-jts18_20261212b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jts18_20261212b) | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | board flip wired to OSD + added flip of the Mega Drive VDP layer (reversed line order, 1-line buffer) |
| [RT-jtsbaskt_20261212b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jtsbaskt_20261212b) | [jotego/jtcores](https://github.com/jotego/jtcores) @ e379464 | jotego | GPL-3.0 | board flip wired to OSD with the sprites turned too (13 added, 6 changed) |
| [RT-jtslap_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jtslap_20261213) | [jotego/jtcores](https://github.com/jotego/jtcores) @ bfced64 | jotego | GPL-3.0 | no functional change: JTFRAME_SKIP line removed so the core builds for MiSTer, plus the generated jtslap_header.v |
| [RT-jttrojan_20261213b](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jttrojan_20261213b) | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | Avengers logo layer offsets follow the Flip Screen DIP (2 lines) |
| [RT-jtttnose_20261214](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-jtttnose_20261214) | [jotego/jtcores](https://github.com/jotego/jtcores) @ 9acfbc7 | asturur | GPL-3.0-or-later | flipped text mirrored around the visible width, 8-line offset negated (3 lines) |
| [RT-mcatadv_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-mcatadv_20261213) | [decoryah/Arcade-MagicalCatAdventure_Nostradamus_MiSTer](https://github.com/decoryah/Arcade-MagicalCatAdventure_Nostradamus_MiSTer) @ 21d1c8b | decoryah | GPL-3.0 | flipped background scroll fixed (adds the game's constants instead of negating), sprites 2 px |
| [RT-rmGalivan_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-rmGalivan_20261213) | [rmonic79/rm-Galivan_MiSTer](https://github.com/rmonic79/rm-Galivan_MiSTer) @ 479ecb9 | rmonic79 | GPL-2.0 | flipped sprites no longer turned twice (4 lines) |
| [RT-rmTaitoAsuka_20261213](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/cores/RT-rmTaitoAsuka_20261213) | [rmonic79/rm-TaitoAsuka_MiSTer](https://github.com/rmonic79/rm-TaitoAsuka_MiSTer) @ 9f09620 | rmonic79 | GPL-2.0 | flipped text layer 7 px offset fixed (2 lines) |

## RT-Cores

[RT-Cores](https://github.com/rtype-cpu/MiSTer-RT-Cores) are brand new cores for MiSTer, made in this project. Each link opens the
core's folder, with its screenshots, controls, known issues and source. Alternate versions of a game share its row.

- *RT-Cores Beta*: the game has known faults, such as missing sound, and is only in RT-Cores Beta, which is off unless turned on.
- *Horizontal*: the game comes with the core, but isn't in the TATE menus.

| Game | Core | Note |
|---|---|---|
| 18 Holes Pro Golf | [ProGolf](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ProGolf) |  |
| The 26th Z | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| 3-D Bowling | [3DBowling](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/3DBowling) | RT-Cores Beta |
| 4nin-uchi Mahjong Jantotsu | [Jantotsu](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Jantotsu) |  |
| Alien Invaders | [AlienInvaders](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AlienInvaders) | RT-Cores Beta |
| Alley Master | [UpYourAlley](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/UpYourAlley) |  |
| Alone Shettle Crew | [Wiping](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Wiping) |  |
| The Alphax Z | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Android | [Himeshikibu](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Himeshikibu) |  |
| Asterion | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Astro Battle | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Astro Combat | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Astro Fighter | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Astro Fire | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Astro Invader | [AstroInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroInvader) |  |
| Astro Wars | [Galaxia](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Galaxia) |  |
| Attack UFO | [AttackUFO](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AttackUFO) |  |
| Bandit | [Bandit](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Bandit) |  |
| Beam Invader | [BeamInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BeamInvader) | RT-Cores Beta |
| Beastie Feastie | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| Beta Force | [AstroInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroInvader) |  |
| Birdie King | [BirdieKing](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BirdieKing) |  |
| Birdie King 2 | [BirdieKing](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BirdieKing) |  |
| Birdie King 3 | [BirdieKing](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BirdieKing) |  |
| Black Hole (EFG Sanremo) | [BlackHoleEFG](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BlackHoleEFG) | RT-Cores Beta |
| Block Fever | [BlockFever](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BlockFever) |  |
| Bomb Bee | [WarpWarp](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/WarpWarp) |  |
| Bull Fighter | [Equites](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Equites) |  |
| Car Jamboree | [CarJamboree](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CarJamboree) |  |
| Cat and Mouse | [CatAndMouse](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CatAndMouse) |  |
| Championship Bowling | [ChampionshipBowling](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ChampionshipBowling) |  |
| Chanbara | [Chanbara](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Chanbara) |  |
| Chicken Farm | [ChickenFarm](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ChickenFarm) |  |
| Chinese Hero | [ChineseHero](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ChineseHero) |  |
| Chinese Heroe | [ChineseHero](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ChineseHero) |  |
| City Bomber | [CityBomber](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CityBomber) |  |
| Coco Doble | [CocoLoco](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CocoLoco) |  |
| Coco Loco | [CocoLoco](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CocoLoco) |  |
| Commando (Sega) | [CommandoSega](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CommandoSega) |  |
| Cosmic Chasm | [CosmicChasm](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CosmicChasm) |  |
| Counter Run | [Gigas](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gigas) | Horizontal |
| Counter Steer | [CounterSteer](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CounterSteer) |  |
| CTA Invader | [BeamInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BeamInvader) | RT-Cores Beta |
| Cutie Q | [WarpWarp](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/WarpWarp) |  |
| D-Day (Jaleco) | [DDay](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/DDay) |  |
| Dai 3 Wakusei | [Dai3Wakusei](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Dai3Wakusei) |  |
| Daifugo | [Daifugo](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Daifugo) |  |
| Darwin 4078 | [Darwin4078](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Darwin4078) |  |
| A Day In Space | [CedarMagnet](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CedarMagnet) |  |
| The Dealer | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| The Deep | [TheDeep](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TheDeep) |  |
| Disco Boy | [DiscoBoy](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/DiscoBoy) |  |
| DJ Girl | [DiscoBoy](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/DiscoBoy) |  |
| Dora-chan | [BeamInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BeamInvader) | RT-Cores Beta |
| Dynamic Ski | [ChineseHero](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ChineseHero) |  |
| Dynamic Trial 7 | [DynamicTrial7](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/DynamicTrial7) |  |
| Eeekk! | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| El Fin Del Tiempo | [ElFinDelTiempo](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ElFinDelTiempo) |  |
| Equites | [Equites](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Equites) |  |
| Exerizer | [SkyFox](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SkyFox) |  |
| Fail Gate | [FailGate](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FailGate) |  |
| Fast Invaders | [FastInvaders](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FastInvaders) |  |
| Field Combat | [FieldCombat](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FieldCombat) |  |
| Field Goal | [FieldGoal](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FieldGoal) |  |
| Fighting Roller | [FightingRoller](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FightingRoller) |  |
| Fire Battle | [Wiping](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Wiping) |  |
| Five a Side Soccer | [FiveASide](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FiveASide) |  |
| Flipper Jack | [FlipperJack](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FlipperJack) |  |
| Free Kick | [Gigas](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gigas) |  |
| Frog & Spiders | [JollyJogger](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/JollyJogger) |  |
| Futari Mahjong Ron II | [Ron2](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Ron2) |  |
| Future Flash | [FutureFlash](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FutureFlash) |  |
| G.T. Block Challenger | [BlockChallenger](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BlockChallenger) | RT-Cores Beta |
| Galaxia | [Galaxia](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Galaxia) |  |
| Galaxy Game | [GalaxyGame](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/GalaxyGame) |  |
| Galaxy Gunners | [GalaxyGunners](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/GalaxyGunners) |  |
| Gals Panic 3 | [GalsPanic3](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/GalsPanic3) |  |
| Gee Bee | [WarpWarp](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/WarpWarp) |  |
| Gekisou | [Equites](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Equites) |  |
| Gemcrush | [Gemcrush](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gemcrush) |  |
| Gigas | [Gigas](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gigas) |  |
| Gigas Mark II | [Gigas](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gigas) |  |
| The Glob | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| Go Go Mr. Yamaguchi | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Gomoku Narabe Renju | [Gomoku](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gomoku) |  |
| Got-Ya | [TheHand](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TheHand) |  |
| Grand Champion | [GrandChampion](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/GrandChampion) |  |
| Grand Cross | [GrandCross](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/GrandCross) |  |
| Gun Dealer | [GunDealer](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/GunDealer) |  |
| Halley's Comet | [HalleysComet](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/HalleysComet) |  |
| Halley's Comet '87 | [HalleysComet](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/HalleysComet) |  |
| The Hand | [TheHand](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TheHand) |  |
| Hayaoshi Taisen Quiz Hyhoo | [Hyhoo](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Hyhoo) |  |
| Hayaoshi Taisen Quiz Hyhoo 2 | [Hyhoo](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Hyhoo) |  |
| Hec's Spinkick | [SuperFreeKick](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperFreeKick) |  |
| Himeshikibu | [Himeshikibu](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Himeshikibu) |  |
| IGMO | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| Imola Grand Prix | [ImolaGP](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ImolaGP) |  |
| Indy 800 | [Indy800](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Indy800) |  |
| Joinem | [Joinem](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Joinem) |  |
| Jolly Jogger | [JollyJogger](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/JollyJogger) |  |
| Joshi Volleyball | [JoshiVolleyball](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/JoshiVolleyball) |  |
| Joyful Road | [JoyfulRoad](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/JoyfulRoad) |  |
| Kaitei Takara Sagashi | [WarpWarp](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/WarpWarp) |  |
| Kamikaze | [AstroInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroInvader) |  |
| Koi Koi | [KoiKoi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/KoiKoi) |  |
| Koi Koi Part 2 | [KoiKoi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/KoiKoi) |  |
| Kosmo Killer | [AstroInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroInvader) |  |
| The Koukou Yakyuu | [Equites](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Equites) | Horizontal |
| Kyuukoukabakugekitai - Dive Bomber Squad | [DiveBomber](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/DiveBomber) | RT-Cores Beta |
| Lady Frog | [LadyFrog](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/LadyFrog) |  |
| Lady Master of Kung Fu | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Laser Base | [FutureFlash](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FutureFlash) |  |
| Lasso | [Pinbo](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Pinbo) |  |
| Looping | [Looping](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Looping) |  |
| Lover Boy | [Joinem](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Joinem) |  |
| Mad Alien | [MadAlien](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MadAlien) |  |
| Mahjong Block Jongbou | [Jongbou](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Jongbou) |  |
| Mahjong Block Jongbou 2 | [Jongbou](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Jongbou) |  |
| Mahjong Satsujin Jiken | [MahjongSatsujinJiken](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MahjongSatsujinJiken) |  |
| Marine Date | [MarineDate](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MarineDate) | RT-Cores Beta |
| Megadon | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| Merlin's Money Maze | [MerlinsMoneyMaze](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MerlinsMoneyMaze) |  |
| Metal Freezer | [MetalFreezer](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MetalFreezer) |  |
| Meteoroids | [SpaceForce](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpaceForce) |  |
| Meteors | [SpaceForce](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpaceForce) | Horizontal |
| Micon-Kit Part II | [MiconKit](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MiconKit) |  |
| Mighty Guy | [MightyGuy](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MightyGuy) |  |
| Mini Golf (Atari) | [MiniGolf](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MiniGolf) | RT-Cores Beta |
| Mission 660 | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Monkey Magic | [MonkeyMagic](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MonkeyMagic) |  |
| Mouser | [Mouser](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Mouser) |  |
| Munch Mobile | [JoyfulRoad](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/JoyfulRoad) |  |
| Navarone | [WarpWarp](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/WarpWarp) |  |
| Night Mare | [NightMare](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/NightMare) |  |
| Nunchackun | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Oh! Paipee | [OhPaipee](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/OhPaipee) |  |
| Oigas | [Gigas](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gigas) |  |
| Omega | [Gigas](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gigas) |  |
| Pacom Invader | [BeamInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BeamInvader) | RT-Cores Beta |
| Panic Road | [PanicRoad](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/PanicRoad) |  |
| Parallel Turn | [ParallelTurn](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ParallelTurn) |  |
| Perfect Billiard | [Gigas](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Gigas) | Horizontal |
| Pinbo | [Pinbo](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Pinbo) |  |
| Ping-Pong King | [PingPongKing](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/PingPongKing) |  |
| Popper | [Popper](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Popper) |  |
| Power Flipper Pinball Shooting | [GrandCross](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/GrandCross) |  |
| The Predators | [ThePredators](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ThePredators) |  |
| Pro Baseball Skill Tryout | [Tryout](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Tryout) |  |
| Progress | [TimeLimit](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TimeLimit) |  |
| Progressive Music Trivia | [ProgressiveMusicTrivia](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ProgressiveMusicTrivia) |  |
| Puzzle Star | [PuzzleStar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/PuzzleStar) |  |
| Quantum | [Quantum](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Quantum) |  |
| Quasar | [Quasar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Quasar) |  |
| Quiz Punch | [QuizPunch](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/QuizPunch) |  |
| Quiz Punch 2 | [QuizPunch](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/QuizPunch) |  |
| R2D Tank | [R2DTank](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/R2DTank) |  |
| Redline Racer | [RedlineRacer](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RedlineRacer) |  |
| Revenger '84 | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| Ring Fighter | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Rock'n 3 | [RocknTread](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RocknTread) |  |
| Rock'n 4 | [RocknTread](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RocknTread) |  |
| Rock'n Tread | [RocknTread](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RocknTread) |  |
| Rock'n Tread 2 | [RocknTread](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RocknTread) |  |
| Roller Aces | [FightingRoller](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/FightingRoller) |  |
| Rotary Fighter | [RotaryFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RotaryFighter) |  |
| Route 16 | [Route16](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Route16) |  |
| Route X | [Route16](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Route16) |  |
| Rug Rats | [Wiping](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Wiping) |  |
| Run Deep | [TheDeep](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TheDeep) |  |
| Runaway | [Dai3Wakusei](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Dai3Wakusei) |  |
| Safari Rally | [SafariRally](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SafariRally) |  |
| Samurai Nihon-Ichi | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Saturn: Space Fighter 3D | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) | RT-Cores Beta |
| Sexy Boom | [PuzzleStar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/PuzzleStar) |  |
| Sky Army | [SkyArmy](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SkyArmy) |  |
| Sky Bumper | [Looping](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Looping) |  |
| Sky Fox | [SkyFox](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SkyFox) |  |
| Solar War | [VideoPinball](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/VideoPinball) |  |
| SOS | [WarpWarp](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/WarpWarp) |  |
| Space Bugger | [SpaceBugger](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpaceBugger) |  |
| Space Cyclone | [SpaceCyclone](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpaceCyclone) |  |
| Space Echo | [Route16](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Route16) |  |
| Space Fighter Mark II | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) | RT-Cores Beta |
| Space Force | [SpaceForce](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpaceForce) |  |
| Space Guerrilla | [SpaceGuerrilla](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpaceGuerrilla) |  |
| Space Intruder | [AstroInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroInvader) |  |
| Space King 2 | [AstroInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroInvader) |  |
| Space Micon Kit | [MiconKit](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MiconKit) |  |
| Space Stranger | [RotaryFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RotaryFighter) |  |
| Space Stranger 2 | [RotaryFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/RotaryFighter) |  |
| Speak & Help | [Route16](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Route16) |  |
| Speak & Rescue | [Route16](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Route16) |  |
| Special Forces - Kung Fu Commando | [SpecialForces](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpecialForces) |  |
| Special Forces II | [SpecialForces](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SpecialForces) |  |
| Star Fighter | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Stratovox | [Route16](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Route16) |  |
| Strike Bowling | [StrikeBowling](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/StrikeBowling) | RT-Cores Beta |
| Stunt Air | [StuntAir](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/StuntAir) |  |
| Submarine (Sigma) | [Submarine](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Submarine) |  |
| Super Free Kick | [SuperFreeKick](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperFreeKick) |  |
| Super Glob | [EposTristar](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/EposTristar) |  |
| Super Paint 'N Puzzle | [SuperPaintNPuzzle](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperPaintNPuzzle) |  |
| Super Pinball Action | [SuperPinballAction](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperPinballAction) |  |
| Super Rider | [SuperRider](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperRider) |  |
| Super Speed Race | [SuperSpeedRace](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperSpeedRace) |  |
| Super Star Battle | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Super Tank | [SuperTank](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperTank) |  |
| Super Triv | [Joinem](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Joinem) |  |
| Super Trivia Master | [ProgressiveMusicTrivia](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/ProgressiveMusicTrivia) |  |
| Super Wing | [SuperWing](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SuperWing) |  |
| Swinging Singles | [SwingingSingles](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SwingingSingles) |  |
| Tank Busters | [TankBusters](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TankBusters) |  |
| Taxi Driver | [TaxiDriver](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TaxiDriver) |  |
| Telephone Mahjong | [MahjongSatsujinJiken](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/MahjongSatsujinJiken) |  |
| Ten Spot | [TenSpot](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TenSpot) |  |
| Time Attacker | [TimeAttacker](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TimeAttacker) |  |
| Time Limit | [TimeLimit](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TimeLimit) |  |
| Tomahawk 777 | [AstroFighter](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/AstroFighter) |  |
| Touche Me | [LadyFrog](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/LadyFrog) |  |
| Tournament Arkanoid | [TournamentArkanoid](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TournamentArkanoid) |  |
| Tri-Sports | [TriSports](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TriSports) |  |
| Trivia Genius | [TriviaMaster](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TriviaMaster) |  |
| Trivia Master | [TriviaMaster](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TriviaMaster) |  |
| Trivia Whiz | [TriviaWhiz](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TriviaWhiz) |  |
| Trivia Whiz Edition 2 | [TriviaWhiz](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TriviaWhiz) |  |
| Trivia Whiz Edition 3 | [TriviaWhiz](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TriviaWhiz) |  |
| Tunnel Hunt | [TunnelHunt](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/TunnelHunt) |  |
| TV Game 8080 | [BlockChallenger](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BlockChallenger) | RT-Cores Beta |
| Uncle Poo | [Joinem](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Joinem) |  |
| Up Your Alley | [UpYourAlley](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/UpYourAlley) |  |
| Vampire | [Vampire](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Vampire) |  |
| Vega | [Vega](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Vega) |  |
| Video Pinball | [VideoPinball](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/VideoPinball) |  |
| VS Gong Fight | [SamuraiNihonIchi](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/SamuraiNihonIchi) |  |
| Vs. Hot Smash | [HotSmash](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/HotSmash) |  |
| War Mission | [CedarMagnet](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/CedarMagnet) |  |
| Warp & Warp | [WarpWarp](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/WarpWarp) |  |
| Warp-1 | [Dai3Wakusei](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Dai3Wakusei) |  |
| Wiping | [Wiping](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/Wiping) |  |
| World Invader | [BeamInvader](https://github.com/rtype-cpu/MiSTer-RT-Cores/tree/main/BeamInvader) | RT-Cores Beta |
