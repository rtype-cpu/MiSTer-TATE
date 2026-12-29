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

- 70 modified cores, used by 276 games (MRAs), all in the cores pack.
- 218 of those games use the board's own flip (priorities 1 and 2), 38 an added flip with no delay,
  14 a frame-buffer flip. One is a colour fix with no flip (Monaco GP).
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

## Credits, licences and source

This script and its game data are under the MIT licence. Each modified core is a separate work: it is built from
its author's public source with a small change, and it stays under that core's own licence, as listed below. The
change is released under the core's own licence. The complete source of each file is in the release, next to the cores pack, as
`<core file name>-source.tar.gz`. The source notes and the change for each core can also be read at
https://github.com/rtype-cpu/MiSTer-TATE-cores.

Where the Licence column says "none stated", the author's repository gives no licence. Those cores are included with
credit to their authors, who keep all rights; anyone who wants to reuse them should ask the author.

✅ The author's own released core now does what the change was for, and this script uses that core. The modified core is only used until the author's release is on the MiSTer.

⏳ The change is in the author's source, but this script still uses the modified core until the author's release has it and is tested.

| Core file | Based on | Author | Licence | Change |
|---|---|---|---|---|
| RT-1945kIII_20261229 | [shmupfan/Arcade-1945kIII_MiSTer](https://github.com/shmupfan/Arcade-1945kIII_MiSTer) @ aec2ab8 | shmupfan | GPL-3.0 | memory timing only: the SDRAM clock runs 1.3 ns earlier and each data pin has its own output enable register, against freezes on some MiSTers, not a flip |
| RT-Argus_20261213b | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; some file headers: GPL-3.0-or-later | 15.23 kHz retime, terrain right while flipped, added 30 pixel sync adjust |
| RT-AtariTetris-AddFlip_20261210 | [MiSTer-devel/Arcade-ATetris_MiSTer](https://github.com/MiSTer-devel/Arcade-ATetris_MiSTer) @ e40df87 | see the repository | GPL-3.0 | added flip (OSD Flip 180, mirrored playfield fetch counters) |
| ✅ RT-AtomiswaveDV1-AddFlip_20261210 | [decoryah/Arcade-Atomiswave_MiSTer](https://github.com/decoryah/Arcade-Atomiswave_MiSTer) @ 94df16f | decoryah | GPL-3.0 | **This script now uses the author's own core, AtomiswaveDV1.** Added flip (OSD Flip 180, reads the core's own scan-out frame buffer in reverse) |
| RT-CaveBanpresto_20261210 | [MiSTer-devel/Arcade-CaveBanpresto_MiSTer](https://github.com/MiSTer-devel/Arcade-CaveBanpresto_MiSTer) @ e0a4762 | TheJesusFish | GPL-3.0 | power-on second CPU reset for the older Air Gallet sets |
| RT-CrazyKong_20261211 | [MiSTer-devel/Arcade-CrazyKong_MiSTer](https://github.com/MiSTer-devel/Arcade-CrazyKong_MiSTer) @ cb5ebe4 | see the repository | GPL-2.0-or-later | board flip latches wired, XOR new OSD Flip Screen; Cabinet DIP polarity fix |
| RT-Daikaiju_20261211 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; some file headers: GPL-3.0-or-later | retime to 15.625 kHz + fix of the board-flip background row order |
| RT-DataEastLiberation-BW_20261211 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-2.0-or-later | B-Wings cocktail flip bit XOR the OSD Flip Screen (board); includes the Liberation changes |
| RT-DataEastLiberation_20261210 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-2.0-or-later | OSD Flip Screen (board) XOR the board flip latch + text-layer double-flip fix |
| RT-Deco156Simple_20261211 | [MiSTer-devel/Arcade-Deco156Simple_Mister](https://github.com/MiSTer-devel/Arcade-Deco156Simple_Mister) @ 2a5bdc7 | see the repository | GPL-3.0 | the game's own test-menu flip bit honoured (tile counters and sprites reversed) |
| ⏳ RT-Defender_20261209 | [MiSTer-devel/Arcade-Defender_MiSTer](https://github.com/MiSTer-devel/Arcade-Defender_MiSTer) @ 041e62c | see the repository | GPL-2.0-or-later | **Merged by the author, not released yet.** Colony 7 gets the board flip; Flip Screen shown in the OSD |
| RT-DoCastle_20261214 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated upstream | OSD Flip Screen (board) toggles the board flip latch + sprite line-buffer fix |
| ✅ RT-FixEight_20261212 | [TheJesusFish/Arcade-FixEight_MiSTer](https://github.com/TheJesusFish/Arcade-FixEight_MiSTer) @ e7e4604 | TheJesusFish | GPL-2.0-or-later | **This script now uses the official core, ToaplanV25.** EEPROM (test-menu settings incl. screen reverse) saved in NVRAM + reversed text position fix. |
| RT-IremM62_20261213b | [MiSTer-devel/Arcade-IremM62_MiSTer](https://github.com/MiSTer-devel/Arcade-IremM62_MiSTer) @ 8324124 | see the repository | GPL-2.0-or-later | board flip (game flip register XOR Flip Screen DIP) with sprite and scroll offsets |
| RT-JalecoMS32_20261219 | [ppriest/Arcade-JalecoMS32_MiSTer](https://github.com/ppriest/Arcade-JalecoMS32_MiSTer) @ 0d0613d | ppriest | GPL-3.0 | V60 ROTC write fix + Flip Screen implemented |
| RT-Joust2-AddFlip_20261210 | [MiSTer-devel/Arcade-Joust2_MiSTer](https://github.com/MiSTer-devel/Arcade-Joust2_MiSTer) @ dd09dfa | see the repository | GPL-2.0 | new OSD Flip Screen XOR the board flip latch (scanner reads backwards) |
| RT-Leland-AddFlip_20261210 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-3.0-or-later | added flip (OSD Flip 180, CRT retimer reads its frame store backwards) |
| RT-MCR1_20261213b | [MiSTer-devel/Arcade-MCR1_MiSTer](https://github.com/MiSTer-devel/Arcade-MCR1_MiSTer) @ 1621677 | see the repository | GPL-2.0-or-later | flipped sprites aligned, Kick (cocktail) unmirrored, added 17 pixel sync move while flipped |
| RT-MCR2_20261211 | [MiSTer-devel/Arcade-MCR2_MiSTer](https://github.com/MiSTer-devel/Arcade-MCR2_MiSTer) @ 6a8c78f | see the repository | GPL-2.0-or-later | board cocktail flip latch wired to video, XOR OSD Flip Screen |
| RT-MCR3Scroll-AddFlip_20261211 | [MiSTer-devel/Arcade-MCR3Scroll_MiSTer](https://github.com/MiSTer-devel/Arcade-MCR3Scroll_MiSTer) @ 7256848 | see the repository | GPL-2.0-or-later | added flip (OSD Flip 180, whole picture turned in the core) |
| RT-Metro_20261211 | [decoryah/Arcade-Metro_MiSTer](https://github.com/decoryah/Arcade-Metro_MiSTer) @ 59bd175 | decoryah | GPL-3.0 | Varia Metal follows the game's own flip bit (1 line, plus core name) |
| ⏳ RT-MrJong-HAdjust_20261209 | [MiSTer-devel/Arcade-MrJong_MiSTer](https://github.com/MiSTer-devel/Arcade-MrJong_MiSTer) @ d99e9c7 | see the repository | GPL-2.0 | **Board flip merged by the author, not released yet.** Added OSD Flip Screen and Flip H Adjust: 180 flip in the video renderer and an offset for the flipped picture |
| RT-NamcoS2MH_20261211 | [kuzearcade/Arcade-NamcoSystem2_MiSTer](https://github.com/kuzearcade/Arcade-NamcoSystem2_MiSTer) @ 23e0ae7 | kuzearcade | GPL-3.0 | OSD flip black screen fixed (flip buffer moved off the DDR ROM-load address); Metal Hawk bitstream (NamcoS2_MH.qsf) |
| RT-NamcoS2STD_20261211 | [kuzearcade/Arcade-NamcoSystem2_MiSTer](https://github.com/kuzearcade/Arcade-NamcoSystem2_MiSTer) @ 23e0ae7 | kuzearcade | GPL-3.0 | OSD flip black screen fixed (flip buffer moved off the DDR ROM-load address); standard bitstream, seed 704 |
| RT-NextSpaceMD-AddFlip_20261211 | [MiSTer-devel/Arcade-NextSpace_MiSTer](https://github.com/MiSTer-devel/Arcade-NextSpace_MiSTer) @ 70f89d5 | va7deo | GPL-2.0 | added flip (OSD Flip 180 XOR the core's flip register in the sprite renderer) |
| RT-PWB351024A_20261214 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-3.0-or-later | 16 pixel offset for tiles and sprites with the Flip Screen DIP on (Devastators) |
| RT-Pacman-JrFlip_20261213 | [MiSTer-devel/Arcade-Pacman_MiSTer](https://github.com/MiSTer-devel/Arcade-Pacman_MiSTer) @ 6b5ccb0 | see the repository | GPL-2.0-or-later | Flip Screen turns the Jr. Pac-Man background layout and scroll too |
| RT-PsikyoSH2_20261210 | [MiSTer-devel/Arcade-PsikyoSH2_MiSTer](https://github.com/MiSTer-devel/Arcade-PsikyoSH2_MiSTer) @ c0d6144 | see the repository | GPL-2.0-or-later | game's test-menu Screen = Reverse honoured (register 0x0C flip bits) |
| RT-QBert-Krull_20261211 | [MiSTer-devel/Arcade-QBert_MiSTer](https://github.com/MiSTer-devel/Arcade-QBert_MiSTer) @ 1003036 | see the repository | GPL-2.0 | Krull made to run on the Q*bert core (tile RAM writes, inputs, ROM offsets, sound ROM); no flip change |
| RT-RingKing_20261211 | [MiSTer-devel/Arcade-RingKing_MiSTer](https://github.com/MiSTer-devel/Arcade-RingKing_MiSTer) @ cbd3223 | see the repository | GPL-2.0 | board flip latch (D800 bit 7) wired, XOR new OSD flip; mirrored render coordinates |
| RT-Robotron_20261210 | [MiSTer-devel/Arcade-Robotron_MiSTer](https://github.com/MiSTer-devel/Arcade-Robotron_MiSTer) @ a83916f | see the repository | GPL-2.0-or-later | board screen-flip line driven from the OSD, pixel pair swapped while flipped |
| RT-SMSSysE-AddFlip_20261212 | [MiSTer-devel/SMS_MiSTer](https://github.com/MiSTer-devel/SMS_MiSTer) @ bb77fbd | see the repository | GPL-2.0-or-later | added flip for System E (lines drawn in reverse order + one-line buffer) |
| RT-SMSSysE-GameFlip_20261213b | [MiSTer-devel/SMS_MiSTer](https://github.com/MiSTer-devel/SMS_MiSTer) @ bb77fbd | see the repository | GPL-2.0-or-later | OSD Game Flip: the game's own cocktail flip enabled by substituting 40 program bytes on ROM reads, plus 8 pixel sync move |
| RT-SSV_20261210 | [zakk4223/SVV](https://github.com/zakk4223/SVV) @ 6e83ce5 | zakk4223 | GPL-3.0 | Flip Screen DIP turns the whole picture (tilemaps mirrored, sprites repositioned) |
| RT-ScooterShooter_20261213b | [MiSTer-devel/Arcade-ScooterShooter_MiSTer](https://github.com/MiSTer-devel/Arcade-ScooterShooter_MiSTer) @ 8f8b9a9 | see the repository | GPL-3.0 | sprites mirrored by the 005849 when its flip bit is set; picture blanked outside the window |
| RT-Scramble-Shade_20261213 | [MiSTer-devel/Arcade-Scramble_MiSTer](https://github.com/MiSTer-devel/Arcade-Scramble_MiSTer) @ 52b7b50 | MikeJ | GPL-2.0-or-later | background shading follows the core's own Flip Vertical (15 added, 2 removed) |
| RT-Sega82-MonacoGP_20261225 | [RodimusFVC/Arcade-Sega82_MiSTer](https://github.com/RodimusFVC/Arcade-Sega82_MiSTer) @ 1a6afc4 | Rodimus | none stated for the repository | Monaco GP drawn in the colours of Sega's circuit drawings: grey road, green belts and yellow lines beside it, yellow land, shrubs and houses on black (37 added, 26 removed), not a flip |
| RT-SegaVCO-AddFlip_20261210 | [MiSTer-devel/Arcade-SegaVCO_MiSTer](https://github.com/MiSTer-devel/Arcade-SegaVCO_MiSTer) @ a7536fc | see the repository | GPL-3.0 | added flip: frame buffer, one frame late (Turbo), OSD Flip 180 (added) |
| RT-SegaVICZ80-AddFlip_20261210 | [MiSTer-devel/Arcade-SegaVICZ80_MiSTer](https://github.com/MiSTer-devel/Arcade-SegaVICZ80_MiSTer) @ 16386ff | JimmyStones | GPL-3.0-or-later | added flip: video RAM read mirrored, no buffer (Pulsar), OSD Flip 180 (added) |
| RT-SkySmasher_20261212 | [rmonic79/Arcade_SkySmasher_MiSTer](https://github.com/rmonic79/Arcade_SkySmasher_MiSTer) @ 30caa1a | rmonic79 | GPL-3.0 | board flip made to work, CW text position fixed |
| RT-SpaceInvaders-PolarisBg_20261213 | [MiSTer-devel/Arcade-SpaceInvaders_MiSTer](https://github.com/MiSTer-devel/Arcade-SpaceInvaders_MiSTer) @ db34f40 | three original authors named in the README credits | GPL-2.0-or-later | Polaris sky/sea split and clouds follow the flip (3 lines) |
| RT-Starforce_20261212c | [MiSTer-devel/Arcade-StarForce_MiSTer](https://github.com/MiSTer-devel/Arcade-StarForce_MiSTer) @ 0075f46 | madoov | GPL-2.0 | stock OSD Flip Screen wired to the board flip line, scroll and sprite offsets adjusted (29 added, 6 removed) |
| RT-Suna8bit_20261214 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated upstream | Brick Zone: Flip Screen DIP no longer black, whole picture turned (5 code lines) |
| RT-SuperBreakout-AddFlip_20261212b | [MiSTer-devel/Arcade-SuperBreakout_MiSTer](https://github.com/MiSTer-devel/Arcade-SuperBreakout_MiSTer) @ ec08090 | see the repository | GPL-3.0 | added flip: video counters mirrored, no buffer (OSD Flip 180 (added)) |
| RT-TaitoAsuka_20261213 | [MiSTer-devel/Arcade-TaitoAsuka_MiSTer](https://github.com/MiSTer-devel/Arcade-TaitoAsuka_MiSTer) @ 747a777 | rmonic79 | GPL-2.0 | flipped text layer 7 px offset fixed (2 lines) |
| RT-TaitoF2_20261213 | [MiSTer-devel/Arcade-TaitoF2_MiSTer](https://github.com/MiSTer-devel/Arcade-TaitoF2_MiSTer) @ 664dbb7 | see the repository | GPL-2.0 | Drift Out (Cameltry conversion): program ROM map 256 KB to 512 KB (1 line), not a flip |
| RT-Tank-AddFlip_20261212 | [MiSTer-devel/Arcade-Tank_MiSTer](https://github.com/MiSTer-devel/Arcade-Tank_MiSTer) @ 7a29460 | RetroShrimp | GPL-3.0-or-later | added flip: field store read backwards, one field late (OSD Flip 180 (added)) |
| RT-TankBattalion-AddFlip_20261212b | [MiSTer-devel/Arcade-TankBattalion_MiSTer](https://github.com/MiSTer-devel/Arcade-TankBattalion_MiSTer) @ d176dad | MiSTerRetroWolf | none stated upstream | added flip: video counters mirrored, no buffer (OSD Flip Screen (added)) |
| RT-TomSVRGalpin-AddFlip_20261212 | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: bitmap, tilemap and sprites read mirrored, no buffer (22 added, 5 removed) |
| RT-TomSVRGumbo-AddFlip_20261212 | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: tile line and line buffer read mirrored, no buffer (11 added, 4 removed) |
| RT-TomSVRLeland-AddFlip_20261210 | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: reads the core's own retimer frame store in reverse, no extra buffer |
| RT-TomSVRSqixMcuFix_20261213 | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | board flip latch implemented + MCU bit-write fix (6 lines from upstream jtcores) |
| RT-TomSVRYs16-AddFlip_20261210 | [TomSVR-Mister/TomSVR-Arcade-Cores](https://github.com/TomSVR-Mister/TomSVR-Arcade-Cores) @ 1a7b8c6 | TomSVR | GPL-3.0 | added flip: scroll layers and sprites read mirrored via line buffer, no frame buffer (Paparazzi) |
| RT-TraverseUSA_20261213 | [MiSTer-devel/Arcade-TraverseUSA_MiSTer](https://github.com/MiSTer-devel/Arcade-TraverseUSA_MiSTer) @ b119f65 | Dar | GPL-2.0-or-later | timing fix: 282 lines at 55.41 Hz instead of 312 at 50.08 Hz (2 lines), not a flip |
| RT-Zaccaria_20261214 | [meathax/meatsauce](https://github.com/meathax/meatsauce) @ 00383ea | meathax | none stated for the repository; file headers: GPL-3.0-or-later | flip column fix: per-column scroll and colour read in reverse while the core's flip switch is on (3 lines + 4 wiring) |
| RT-atarisys2-AddFlip_20261210 | [MiSTer-devel/Arcade-AtariSystem2_MiSTer](https://github.com/MiSTer-devel/Arcade-AtariSystem2_MiSTer) @ 7419172 | see the repository | GPL-3.0-or-later | added flip: full-frame DDRAM frame buffer, one frame late (APB), OSD Flip 180 (added) |
| RT-freeze_20261210 | [MiSTer-devel/Arcade-Freeze_MiSTer](https://github.com/MiSTer-devel/Arcade-Freeze_MiSTer) @ 5ce17bd | see the repository | GPL-2.0 | OSD Flip Screen drives the board's own flip latch outputs |
| ⏳ RT-jtbubl-McuFix_20261212 | [jotego/jtcores](https://github.com/jotego/jtcores) @ e379464 | jotego | GPL-3.0 | **The author's own core has the same fix since 2026-12-27. The script still uses this one.** MCU fix: Tokio demo freeze (4 lines in jtkunio_mcu.v) |
| RT-jtf1gpr2_20261212 | [jotego/jtcores](https://github.com/jotego/jtcores) @ f58e096 | asturur | GPL-3.0-or-later | flipped text layer offsets fixed (2 values) |
| RT-jtkchamp-NmiFix_20261212 | [jotego/jtcores](https://github.com/jotego/jtcores) @ e379464 | jotego | GPL-3.0 | load fix: NMI enable cleared at reset (1 line) |
| RT-jts16_20261212 | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | board flip wired to OSD (Board flip, status bit 15) |
| RT-jts16b_20261212 | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | board flip wired to OSD (Board flip, status bit 15) |
| RT-jts18_20261212b | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | board flip wired to OSD + added flip of the Mega Drive VDP layer (reversed line order, 1-line buffer) |
| RT-jtsbaskt_20261212b | [jotego/jtcores](https://github.com/jotego/jtcores) @ e379464 | jotego | GPL-3.0 | board flip wired to OSD with the sprites turned too (13 added, 6 changed) |
| RT-jtslap_20261213 | [jotego/jtcores](https://github.com/jotego/jtcores) @ bfced64 | jotego | GPL-3.0 | no functional change: JTFRAME_SKIP line removed so the core builds for MiSTer, plus the generated jtslap_header.v |
| RT-jttrojan_20261213b | [jotego/jtcores](https://github.com/jotego/jtcores) @ 3cd25f8 | jotego | GPL-3.0 | Avengers logo layer offsets follow the Flip Screen DIP (2 lines) |
| RT-jtttnose_20261214 | [jotego/jtcores](https://github.com/jotego/jtcores) @ 9acfbc7 | asturur | GPL-3.0-or-later | flipped text mirrored around the visible width, 8-line offset negated (3 lines) |
| RT-mcatadv_20261213 | [decoryah/Arcade-MagicalCatAdventure_Nostradamus_MiSTer](https://github.com/decoryah/Arcade-MagicalCatAdventure_Nostradamus_MiSTer) @ 21d1c8b | decoryah | GPL-3.0 | flipped background scroll fixed (adds the game's constants instead of negating), sprites 2 px |
| RT-rmGalivan_20261213 | [rmonic79/rm-Galivan_MiSTer](https://github.com/rmonic79/rm-Galivan_MiSTer) @ 479ecb9 | rmonic79 | GPL-2.0 | flipped sprites no longer turned twice (4 lines) |
| RT-rmTaitoAsuka_20261213 | [rmonic79/rm-TaitoAsuka_MiSTer](https://github.com/rmonic79/rm-TaitoAsuka_MiSTer) @ 9f09620 | rmonic79 | GPL-2.0 | flipped text layer 7 px offset fixed (2 lines) |
