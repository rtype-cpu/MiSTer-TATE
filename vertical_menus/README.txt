Vertical menus for a rotated arcade CRT (MiSTer)
================================================
Run Scripts/rt-tate-setup.sh from the MiSTer Scripts menu. It builds a CW and/or CCW folder
in the main menu (default names _[ TATE CW ] and _[ TATE CCW ]) with every vertical game known
to show the right way up on that cabinet. "Remove" takes out everything it added.
Games that can't be shown upright are in each menu's _Organized/_9 Other vertical games folder,
sorted by reason (at the menu's top level when Hide organized folders is selected).
Command line: python3 vertical_menus/vm.py help. Text-only menu: VM_PLAIN=1.

Menu
  Rotate this menu        draws this menu CW, CCW or normal (saved at once)
  Vertical CW / CCW menu  the two menus (CW = monitor turned clockwise). First run: CW ticked
  (Advanced options) Hide organized folders: no _Organized folder (A-Z, year, decade, maker, genre, core, players, fix)
  Install modified cores  opens a screen with four ticks (below): Modified core files, Frame-buffer
                          flip cores, Modified MRAs, Game fixes. Its box on the main menu: tick = all
                          on, orange bar ([-]) = some on, empty = none
  Only games with ROMs    games whose ROMs or CHDs aren't on this MiSTer go to Other / Missing ROMs
  Scaler ini (optional)   MiSTer.ini scaler entries for games with no other way to turn. Unless your
                          global video_mode is 15 kHz, each entry gets a 15 kHz one ([Menu]'s if that
                          is 15 kHz), so the CRT never gets the HDMI mode
  Update handling         what Install does after update_all (below)
  Advanced options        the CW / CCW folder names, Hide adult games, auto-update, Extra core authors
  Check for updates       asks GitHub for a newer script and game data; asks before downloading
  Install                 shows the changes, asks, then applies the ticks (they are saved only here)
  Exit                    with changes not installed: Yes = Install, No = leave unchanged

Help texts longer than their box have pages: Left/Right on an item, or PgUp/PgDn.

Install modified cores: Modified core files
  Methods used, in order: 1. implement or fix the original DIP settings; 2. connect the board's
  own flip circuit (used for cocktail mode) to a core setting; 3. use the game's own test-menu
  flip, with the core modified so the setting is saved; 4. fix core bugs that stopped a game
  running on a CRT; 5. last resort: add a flip the board never had (listed in cores/EXTRA.txt,
  "Additional functionality over the original hardware").
  Atomiswave (4 games): added flip that reads the system's own frame buffer in reverse, with no extra
  buffer or lag. Leland football (8 sets) and Asylum: added flip that reads the official core's own
  frame store in reverse, also with no extra buffer or lag. So these aren't frame-buffer flip cores.
  Our cores are added to _Arcade/cores under their own names next to the official ones. No
  official core or MRA is replaced, and Remove deletes only our copies. Each change is sent to
  the core's developer; when an official core supports the flip, the script switches back to it.
  The per-core list is on the help pages of "Modified core files".

Frame-buffer flip cores (on unless unticked; only with Modified core files)
  Some boards never had a screen flip. For some of them the only way to add one was to store the
  picture in a frame buffer and send it out reversed. The picture is one frame (1/60 s) late: APB,
  Turbo, Dirt Fox and Metal Hawk in CCW; Tank Cocktail one field.
  Unticked, these games use the stock core: the Other folder (or the scaler where that works).
  The help pages list the cores and games (games.csv column flip_impl: framebuffer).

Modified MRAs (on unless unticked)
  Our own MRA files for games on official cores: some choose another core or setting, others patch the
  game's program as it loads so it draws its picture turned. They are extra files in the TATE folders;
  the official MRAs stay as they are. MRAs for our own cores belong to Modified core files.
  Unticked, the official MRA is used: in the menu if it can be upright, else in the Other folder.
  Settings from before this tick existed: it starts like the old "Install modified cores" tick.

Game fixes
  Fixes for games that don't load or run right with their MiSTer files (not flips), from
  fixes/game_fixes.json; only fixes checked on a CRT are used. The official MRA is never
  changed: the menus get a fixed copy, and Remove takes it out. Each Install checks every
  fix against the official file: still broken = our copy; the official file is fixed (same
  as ours, or passes the fix's upstream test) = the menu uses it again; changed but not
  known to be fixed = our copy is kept and update.log says so. The help pages list every
  fix and each game's state on this MiSTer. With this off, games that don't work on their
  official file go to Other / Doesn't start; games with only wrong colours stay in the list.
  Raiden II (easier: Germany, US set 1, US prototype 11-16; harder: Raiden DX hardware, Korea): the
  official MRAs load only two of the four program ROMs (black screen). Both menus have fixed copies.
  Raiden DX.mra: an old file that may still be on the card, made for an older core (scrambled
  picture). Both menus leave it out; Raiden DX (UK) is the same game and works.
  Music Ball: its main CPU ROM is encrypted and the core doesn't decrypt it (black screen; the
  original entry is in Other / Doesn't start). Install reads your own games/mame/musicbal.zip,
  checks 01.bin's crc, decrypts it (the published MAME method) and writes the two entries'
  MRAs (CCW: decrypted; CW: decrypted + added flip) only on this MiSTer, in vertical_menus/
  .gamefixes; their md5 must match the copies tested on a CRT. No ROM data comes with the
  script. Without the zip (or with another 01.bin, or a changed official MRA) the two entries
  are left out ("not on this MiSTer") and update.log says why.

Game notes
  Joust 2 (CW): OSD Flip Screen switches the board's own flip circuit, so it isn't an added flip; the
  core file keeps its older name, RT-Joust2-AddFlip.
  SNK Triple Z80 games on the meatcores core (Arcade-SNKTripleZ80): Ikari Warriors and Victory Road
  (CW), ASO, HAL21, Jumping Cross and T.N.K III (CCW) use the core's own OSD Rotation 180, an added
  core option and not a flip of the original board. The Ikari board has no flip; the other boards'
  Flip Screen DIP breaks the game on this core. No frame buffer.
  Sega System 16 (Action Fighter, Ace Attacker, Major League, Passing Shot, Center Court, Sonic Boom,
  Wrestle War), CW: our RT-jts16 and RT-jts16b cores use the board's own flip, no scaler.
  Sega System 18: Desert Breaker (CW) and Hammer Away (CCW) need Modified core files. Our RT-jts18 core
  uses the board's own flip and also turns the Mega Drive video layer, which the board couldn't:
  additional functionality over the original hardware, no frame buffer. Up to 4 lines are cut at one end.
  Without it Desert Breaker uses the scaler (tick Scaler ini) and Hammer Away has no CCW flip.
  Other / Not 15 kHz: the core doesn't send a 15 kHz picture, so don't load these on a 15 kHz CRT.
  Toobin' (25 kHz; its CW entries go through the scaler at 15 kHz and are fine, tick Scaler ini),
  Keyboardmania (31 kHz), Barrier (vector core, no safe signal known).
  If your own MiSTer.ini has a game's section that turns the scaler on with no 15 kHz video_mode,
  Install names it and the line to add. Our entries don't use that section; the official file does.
  Scaler games, CW: their copies set the core's Aspect ratio so the picture fills the tube: Toobin',
  and with Modified core files off Gunbird 2, Change Air Blade, Desert War, Sky Smasher,
  Asylum and the others on those cores. Tetris (set 2, bootleg set 1) is a horizontal game: it shows
  lying on its side at its own 4:3 shape (about 3:2 on the tube), letterboxed. Tempest is fine.
  Still squashed to about half the height: Air Gallet and the other Cave/Banpresto games, and Action
  Fighter / Desert Breaker (System 16/18) with Modified core files off; not checked on a CRT yet.
  Arbalester and Meta Fox, the meatcores versions (Arcade-Arbalester core), CW: the Flip Screen DIP
  puts the ground layer far off on this core, so these copies use the core's own Rotation 180 setting
  instead. They are under Alternatives in both menus; the main CW entry is the other version, which
  turns with the board's own Flip Screen DIP.
  HeliFire: no CW flip. The core's own flip turns the game but not the sky and sea colours. CCW is fine.
  FixEight: needs Modified core files in both menus. Our RT-FixEight core keeps the game's own REVERSE
  SCREEN setting and puts the text in the right place when it is on (CW). On our cabinet the bottom
  line sits just off the edge of the tube.
  Galmedes, Earth Joker and Maze of Flott (TaitoAsuka and rmTaitoAsuka cores), CW: these need Install
  modified cores. With the official cores' flip the text sits a few pixels off. On Galmedes's high-score
  screen the text at the bottom is 7 pixels off in CW: that's how the game itself draws it. CCW uses the
  official cores.
  Chequered Flag, the TomSVR versions: no CCW flip, the core only turns the HDMI picture. The FF version
  works in both menus. The Japan set only exists for the TomSVR core, so it has no CCW entry.
  Drift Out (Europe, Cameltry conversion), CW and CCW: needs Modified core files. On the official core
  half of the track is black.
  Megumi Rescue [Game Flip], CW and CCW: uses our RT-SMSSysE-GameFlip core, so it needs Modified core
  files. Its menu has a Game Flip option (changing it restarts the game). Off, in CW, is the original
  game. On, in CCW, the core keeps the game's own cocktail flip on, with a small ROM patch that is only
  there while it's on, and moves the picture 8 pixels so it fits (that move is additional functionality
  over the original hardware). Without modified cores, CW has the official version and CCW has our
  [cocktail flip] game file on the official core. There the HI-SCORE label at the top is half off the
  edge, and the core opens its menu by itself when the game starts: close it with the menu button.
  Cosmo Police Galivan, Ufo Robo Dangar, Ninja Emaki and Youma Ninpou Chou on the rmGalivan core, CW:
  these need Modified core files. With the official core's flip the sprites stay upside down.
  Nostradamus (all versions), CW: this needs Modified core files. With the official core's flip the
  background scrolls backwards. CCW uses the official core.
  Scooter Shooter, CCW: this needs Modified core files. With the official core's flip the riders and
  shots don't show. On our cabinet a faint copy of the score line shows at the edge of the screen. It is
  probably a reflection in the bezel and still has to be checked in person.
  Minefield, Rescue and Apocaljpse Now, CCW: these need Modified core files. The official core's flip
  leaves the background shading unturned, so the sky and the ground or sea are shaded wrong. Our
  RT-Scramble-Shade core turns the shading too. Whether the original board did that isn't proven. CW
  uses the official core.
  Dr. Micro, CW: the flip puts the score row at the top just off the edge of the tube.
  Super Qix: our RT-TomSVRSqixMcuFix core stops the game giving itself credits and counting coins double.
  CCW uses it for every version, where it also turns the picture. CW uses it for V1.0, V1.1, V1.2 and US;
  the bootlegs and Perestroika Girls stay on the official core in CW.
  Jr. Pac-Man and its Speedup Hack, CCW: these need Modified core files. The stock core's Flip Screen
  scrambles the background.
  Sky Smasher: the flip uses DIP SW1 no. 8. The board reads it and has the flip register, but the
  maker's manual prints that switch as NOT IN USE.
  Slap Fight (A76, A77), Tiger-Heli (US, Japan) and Alcon (US), the Jotego versions: these need Modified
  core files. Jotego doesn't release his core for MiSTer, so RT-jtslap is our build of his public
  source. Without it they are in Other / Doesn't start. The bootlegs run on another, official core.
  Time Soldiers (2 versions) and Battle Field: the old alpha68k core garbles the title logo. With Game
  fixes the menus show only the [MD] versions, as long as those are on this MiSTer.
  Xevious versions without DIP switch settings (Gaous, Xevious 2002, 2003, 2004, 2005, Black,
  Battles, Xevios): the official MRAs stay on the test grid, so these need Game fixes. All
  eight have a fixed copy in CW and CCW.
  Mustache Boy (Japan): its core shows the picture in landscape, so it is in neither menu.
  Labyrinth Runner (Japan) and Flak Attack (Japan, PWB 450593 sub-board): these need Game
  fixes. The official MRAs load graphics ROMs with their bytes swapped, which scrambles the graphics;
  without the fix they are in Other / Doesn't start. The other versions of both games load normally.
  Shao-lin's Road (set 2): its official MRA is for an older ROM layout, so the picture is garbled and
  the game doesn't start (Other / Doesn't start). Our [fixed] copy works in both menus. This version's
  only known ROM dump has 21 damaged sprite bytes, so set 1 is the better choice.
  Road Fighter (set 3, unencrypted), Legendary Wings (US set 2) and Avengers (US, rev. C): these need
  Game fixes. Their official MRAs don't start or scramble the background; without the fix they are in
  Other / Doesn't start.
  Avengers (US, rev. C and D), CCW: with Modified core files our RT-jttrojan core turns the logo with the
  rest of the picture. The other versions use the official core.
  Traverse USA (2 versions), MotoTour and Shot Rider: on the official core the picture rolls on a CRT.
  With Modified core files and Game fixes our RT-TraverseUSA core draws 282 lines at 55 Hz, as in the
  board's schematics, and it holds still. On Traverse USA and MotoTour the end of HI-SCORE and the map
  labels are still off the edge of the screen.
  Gundhara (2 versions), CW: the core's CRT adjust option moves the picture up so the CREDIT line shows.
  Gundhara, CCW, and Block Carnival, Thunder & Lightning (2 versions) and Zing Zing Zip, CW: the same
  option, and for the last three a smaller picture too, so the top and bottom lines both show.
  Bomb Jack (4 versions), CCW: the core's own *Flip fix option is on as well, so the sprites line up with
  the background when the picture is flipped.
  Tank Cocktail in CCW: the picture is moved with the core's CRT Adjust / V-Shift so both walls show on
  a CRT. On HDMI it may wrap around; set CRT Adjust to Off there.
  F-1 Grand Prix Part II, CCW: needs Modified core files. The official core puts the text in the wrong
  place with the Flip Screen DIP on; our RT-jtf1gpr2 core corrects it. CW uses the official core.
  Solar Fox: needs Game fixes. The official MRA starts it with empty settings: green background and
  garbage tiles in play. Without the fix it is in Other / Doesn't start. CCW also needs Modified core
  files.
  Turbo Tag: needs Game fixes. With the official MRA most of each car is missing. Without the fix
  it is in Other / Doesn't start.
  Kick and Kick-Man: upright in CW as they are. CCW needs Modified core files: with the official
  core's Flip Screen option the picture sits about 16 pixels low and loses the bottom line. Our RT-MCR1
  core moves the flipped picture back into place (additional functionality over the original hardware).
  Kick (cocktail): the official core mirrors it left to right. Both menus use our RT-MCR1 core, which
  doesn't, so it needs Modified core files.
  Argus and Valtric: our RT-Argus core also moves the picture 30 pixels, in CW and CCW, so the score and
  status lines aren't cut off on a CRT (additional functionality over the original hardware).
  Kingdom Grandprix and Shippu Mahou Daisakusen on the kingdmgp_mister core: no CW flip, its Screen
  Flip DIP breaks the picture. Use the [MD] versions in CW. CCW is fine.
  Mega Force: the official MRAs have the pad buttons in the wrong order, so Coin and Start don't
  work from a pad. Our CCW copies have the right order.
  Karate Champ (all 10 versions): the official core starts with a black screen on about 1 load in 7. With
  Modified core files on, our RT-jtkchamp-NmiFix core keeps the NMI off at reset, as the board does. Not a flip.
  Tokio / Scramble Formation (not the bootleg): freezes a few seconds into the demo with the jtbubl
  core releases from 25 October 2026 on. It's a fault in the core, not the flip. Both menus use our
  RT-jtbubl-McuFix core, which doesn't freeze, so it needs Modified core files. Without it, the 12
  October release (jtbubl_20261012.rbf) runs.
  Polaris, CW: needs Modified core files. The official core's flip swaps the colours of the sky and the
  sea; our RT-SpaceInvaders-PolarisBg core turns them with the picture. CCW uses the official core.
  Time Pilot (3 versions), Space Pilot, Time Pilot '84 (3 sets) and Mega Zone (6 versions), CCW: our
  [CCW] copies keep the board's own cocktail flip on, on the official cores. Mega Zone's copies skip
  the game's ROM test at power-on.
  Ganbare! Gonta!! 2 (Japan), CCW: needs Modified core files. The game's own test-menu setting SCREEN MODE:
  REVERSE turns the board's picture; our RT-Deco156Simple core does what the board does with it, and our [CCW]
  copy starts with that setting. The World version (Party Time) has no such flip.
  Kyros, Kyros no Yakata and Super Stingray (CCW), Lady Bug (3 versions) and Dorodon (2 versions) (CW),
  Exerion (Taito) (CCW): our [added flip] copies keep the board's own cocktail flip on, on the official
  cores. On the original it only turns the picture for player 2: additional functionality over the
  original hardware. Three Lady Bug / Dorodon versions use our [fixed] copy in CCW, because their official
  game files lack the colour PROMs.
  19XX (High Scores) and Dimahoo / Great Mahou Daisakusen (4 versions), CCW: our [CCW flip] copies start
  with the game's own test-menu flip setting in their save. A save you already have is never replaced.
  Reaktor, CCW: our [added flip] copy sets the board's flip latch, which the game never does, and turns
  the scroll and sprites to match. Additional functionality over the original hardware.
  Super Basketball (4 versions), CCW: needs Modified core files. Our RT-jtsbaskt core turns the picture
  with the board's own flip, the players too.
  Space Pilot, Time Pilot (Atari) and Time Pilot (Centuri), CW: these need Game fixes. The
  official game files don't load the colour PROMs, so the screen stays black.
  Tutankham II: a 2026 version that needs its own ROM zip, tutankhm2.zip, next to tutankhm.zip. Without
  it the screen stays black, so each Install checks for the ROMs, also with Only games with ROMs
  unticked: not there = Other / Missing ROMs, there = back in both menus.
  Paddle Mania [MD]: sometimes stops at "ROM ERROR!" when it loads, with the official core as well as
  with our CCW flip core, so it isn't the flip. Load it again.
  Phelios (FF): the official MRA stops at a setup screen (EXIT = 1P START) on every load. With Game
  fixes it goes straight to the game; without, press P1 Start. The CCW entry of the other Phelios
  starts by itself.
  Assault, Cosmo Gang the Video, Dragon Saber and Phelios (Namco System 2, all versions) in CW: our
  [CW] copies come with a start-up save (flip off), so they start by themselves instead of stopping at
  a TIP or WARNING screen. A save you already have is never replaced.
  Altair, Altair II, Draco, Destroyer (FF, Cidelsa): left out of both menus. Their signal
  measures 15.63 kHz / 50 Hz: a 60 Hz-only (NTSC) arcade monitor such as the Egret II doesn't hold
  it, and the core and the games have no 60 Hz setting. A monitor that takes 50 Hz should show them.
  The originals stay in _Arcade.

Saved settings of the original games
  An as-is entry is a link to the original MRA, so it would share the original's saved DIPs
  (config/dips), core settings (<setname>.CFG) and, for games whose flip is a test-menu save,
  its EEPROM (config/nvram). When one of those would turn the picture (a saved Flip DIP, a core
  flip option on), the entry becomes its own copy "<name> [CW].mra" / "[CCW].mra", which starts
  from the MRA's defaults. Checked at every Install: when the save is gone or back to stock, it
  is a link again. The list is in own_copies_cw.txt / own_copies_ccw.txt and update.log. Your
  saves are never touched.
  Flipped menu copies use the core's default buttons, not maps saved for the original game.

Remove
  A window of parts to select: TATE menus (selected at the start), Changed settings and saves,
  Core author .inis, The script itself (takes everything else with it), or Remove everything.
  TATE menus: deletes both menu folders with our copies, the RT- cores we added, our settings files (.CFG) and
  start-up saves (.nvm), and our block in MiSTer.ini. Games an older version had hidden show again.
  Only files Install made, and only while they are still what Install wrote. A .CFG or .nvm file that
  was there before Install is never deleted, also when it is identical to ours. Files that changed since
  (core options you saved, saves from playing): it asks whether to keep them (the default) or delete
  them. Saves put in by a version before 14 December 2026 have no such record and always stay (update.log
  lists them). Unticking one menu and pressing Install does the same for that menu. Deleted .CFG and .nvm
  files are backed up to vertical_menus/backups/ (last 5 backups kept). The next Install asks whether to
  put changed settings back; played saves come back by themselves.
  Stays: official games, cores and ROMs, your own files and MiSTer.ini lines, the DIP settings and
  button maps the MiSTer saved for our copies, and this script with its downloaded cores, log and
  backups (unless The script itself is selected: its save backups then move to config/vertical_menus-backups).

Extra core authors (Advanced options)
  Arcade cores outside the official list. Install writes one file per selected author,
  /media/fat/downloader/rt-tate_<author>.ini (the folder is made if it isn't there); Downloader and
  update_all read every .ini in that folder. Then run update_all, and Install again for their games.
  An author already set up in downloader.ini or any other downloader .ini (same db_id or db_url) shows
  as already set up and is never touched. Remove deletes only the rt-tate_*.ini files, and the folder only
  if Install made it and it is empty.

Update handling (no boot check: the jobs run when you press Install)
  Add new vertical games  new vertical MRAs get the fix of the same set or of their core,
                          else they go to Other / Not tested yet
  Clean up changes        games update_all removed, renamed or replaced: rebuild their entries
  Use official cores      when an official core gains the flip, use it and remove our copy
  Restore our settings    puts back our MiSTer.ini scaler block and flip .CFG / .nvm files if they
                          were deleted (never overwrites ones you changed); takes a game's scaler
                          lines out once it no longer needs the scaler (only those lines)
  Game saves (.nvm, test-menu flips): written only for sets tested on a CRT on that core, and
                          never over a save already there. Before one of ours is replaced or
                          removed, config/nvram files are backed up to vertical_menus/backups/
                          nvram-<time>.tgz (last 5 kept); a later Install puts your played saves
                          back, or run: python3 vm.py nvrestore (never overwrites a file).
  Everything is logged in vertical_menus/update.log (Log button). Older versions added a line to
  linux/user-startup.sh; Install takes it out.

Folder names (Advanced options)
  Start with _, up to 24 characters, none of / \ : * ? " < > |, not a MiSTer folder name.
  Install renames an installed folder; the name is recorded, so Remove still finds it.

Hide adult games (Advanced options, off unless ticked)
  Leaves out games tagged as adults only (nudity): the menus, Organized folders and Other folder
  skip them; the MRAs stay on the SD card. The tags are the games.csv column adult, from the
  "* Mature *" tag of catver.ini (MAME 0.289, by setname or parent set), the Mature category of
  the Arcade Organizer data, the MRA's own Adult category, Nude/Explicit in the name and our own
  list. Install applies the tick.

Other TATE tools
  mister-tate-tools (tate_flip_cw/ccw/restore.sh) sets flips on the original games (DIP files
  under the original MRA name, OSD bits in the setname's .CFG). Our flipped copies have their own
  MRA names and setnames, but our as-is entries link to the original MRA and so share those files.
  If it is found, the script warns at start and at Install, and lists the games that share files
  in vertical_menus/other_tool_games.txt. It never changes that tool's files: run its restore
  script if games show upside down.

Files kept across updates: settings.json, manifest.json, update.log, learned.csv, seen.json,
romcheck_cache.json.
