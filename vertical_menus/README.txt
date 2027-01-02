Vertical menus for a rotated arcade CRT (MiSTer)
================================================
Run Scripts/rt-tate-setup.sh from the MiSTer Scripts menu. It builds a CW and/or CCW folder
in the main menu (default names _[ TATE CW ] and _[ TATE CCW ]) with every vertical game known
to show the right way up on that cabinet. "Remove" takes out everything it added.
Games that can't be shown upright are in each menu's _Organized/_9 Other vertical games folder,
sorted by reason (at the menu's top level when Hide organized folders is selected).
Command line: python3 vertical_menus/vm.py help. Text-only menu: VM_PLAIN=1.

Menu
  Screen                  draws this menu CW, CCW or normal (saved at once)
                          and picks the menu for that screen (CW = monitor turned clockwise; not turned: CW)
  Screen type             TATE Arcade's screen: Auto, CRT or HDMI (below, TATE Arcade). Not there in Menus only, unless it
                          decides whether TATE Arcade can run
  Mode                    what Install makes (below, Install modes)
  Options                 opens these:
    TATE Arcade           a frontend that opens in place of MiSTer's menu (below); not there in Menus only
    Games                 Only games with ROMs (games whose ROMs or CHDs aren't on this MiSTer go to Other / Missing
                          ROMs), Scan now, Show missing games, Hide adult games, 50 Hz games, alternate versions
    Cores and fixes       Modified core files, Frame-buffer flip cores, Modified MRAs, Game fixes, Scaler games,
                          Fix game buttons, Consistent controls
                          (all below)
    Extra core authors    More vertical games, and arcade cores outside the official list (below)
    Updates and status    Check for updates (shows the installed and latest versions, asks before downloading; a
                          download that was cut off goes on from there), Auto-update at start (saved at once),
                          Show status (can save a report); Scan everything again (Install remembers the
                          game files that didn't change; after this it reads all of them again, once)
    Menus                 not there in TATE Arcade only; the settings are kept:
      Folders             the CW / CCW folder names, Hide organized folders (no _Organized folder: A-Z, year,
                          decade, maker, genre, core, players, fix), New games folder
      Both CW and CCW     adds the menu for the other direction too
      Super Attract Mode  SAM plays only the TATE games
    Undo last install     there after an Install: installs with the selections of the one before. After a first Install it
                          removes what that added
  Install                 asks first, then applies the selections (they are saved only here). B cancels it while it still
                          prepares and nothing has changed: the page says "B cancel" as long as it works
  Remove                  takes out what Install added
  Exit                    leaves at once without installing; changes not installed are dropped
The button at the end of a line says what it is set to (ON, OFF) or what A does there. The menu is drawn in one of
eight art styles (fbart.py), picked at random at each start and never the last one again.

Help texts longer than their box have pages: Left/Right on an item, or PgUp/PgDn.

Install modes
  TATE Arcade only        only the TATE Arcade frontend: its game list opens in place of MiSTer's menu. No CW or CCW folder in
                          MiSTer's normal main menu: the games are in one file, tate_arcade/list.zip, and the MRA of a game is
                          made in memory (/tmp/_tate, /tmp/_tate_rt) when it starts. It has the name and the set name of the
                          folder's entry, so saves, settings and button maps are the same in every mode. One menu, the one
                          Screen names. Folders, Both CW and CCW and Super Attract Mode aren't under Options, and their
                          settings are kept for the other modes
  TATE Arcade + menus     the frontend, and folders too: its game list opens in place of MiSTer's menu, and MiSTer's normal main
                          menu has the CW or CCW folder
  Menus only              no frontend, only folders: MiSTer's normal main menu opens, with the CW or CCW folder
  A first Install starts on TATE Arcade only wherever TATE Arcade can run and ROMs are found, else on Menus only. An update keeps what is
  installed. A change of mode counts from the next Install. It finishes the new way to start the games before it takes out
  the old one, so an Install that is cut off leaves one of them; the next Install does the rest.

TATE Arcade
  A frontend: a list of the vertical games that opens at power-on in place of MiSTer's menu. Players can only pick and play;
  holding Start for 5 seconds leaves a game. It uses the buttons set up in MiSTer's own menu (Define joystick
  buttons); a standard gamepad works without that, an arcade stick or board needs it. A first Install turns it on
  wherever it can run, CW and CCW, when ROMs are found. Elsewhere, and on an update of an older version, it stays off until a
  Mode with it is picked; the Mode page says why. Without vga_scaler=1 or a setting made for a CRT, MiSTer.ini doesn't say
  whether the screen is a CRT or an HDMI one. Screen type then says Auto: the list is drawn for a CRT and shows on HDMI too,
  stretched. While an HDMI screen answers, games that the list starts stay unrotated on it, and MiSTer's messages stand upright.
  A 31 kHz screen works when MiSTer.ini already sends 31 kHz to the menu: forced_scandoubler=1, or vga_scaler=1 with a 31 kHz
  video_mode (2, 3, 6 or a modeline). It can't run on a CRT with a scaler mode that isn't 15 or 31 kHz, or with a menu.rbf
  older than 2026-10-10. With direct_video=1 the list is drawn as on a CRT; not tested on a real setup yet.
  With direct_video=2 MiSTer picks direct video or not each time it loads a core, by the HDMI device it finds, and the list
  follows it. Screen type then stands for the screen used without direct video. This can't be a CRT with a 15 kHz scaler mode
  and forced_scandoubler=1: over direct video the list would be 15 kHz and the games 31 kHz.
  On an HDMI screen turned on its side it runs in the screen's own mode, and games that it starts stay unrotated. The
  user's saved core settings stay as they are. osd_rotate is added when it isn't set, so MiSTer's messages stand upright.
  The games are those of the menus: Toobin', Tempest and Tac/Scan need Scaler games in CW, and are under Other in CCW.
  Screen type             Auto, CRT or HDMI, as MiSTer.ini has it; A steps through them, and back to what MiSTer.ini has.
                          Where TATE Arcade was on before 1.8.0 it stays on CRT until Auto is picked. HDMI by itself:
                          vga_scaler=1 with a video_mode that a 15 or 31 kHz CRT can't show, and no CRT setting
                          (forced_scandoubler, vga_sog, ypbpr, menu_pal). While Scaler games is on it says CRT, unless
                          HDMI is picked by hand. Don't connect a CRT with HDMI: the Scaler games' sections then have no
                          15 kHz mode
  Attract mode            shows the list's games when nobody is at the controls: a random one each time, none twice until all
                          were shown. Off by default. A button stops the changes and that game stays, ready to play; hold
                          Start for the list, which opens at that game. A game opened from outside the list is left alone.
                          Controllers wired to the core (SNAC) aren't seen, so leave it off with those
    Start after           how long the list has to be left alone: 1, 2, 5 (the default), 10, 15 or 30 minutes
    Change every          how long each game is shown: 1, 2, 3 (the default), 5 or 10 minutes
    Resume after          how long a game that somebody played has to be left alone: 5 (the default), 10, 15 or 30 minutes,
                          or never. A button or stick that is held down counts as playing, for up to 10 minutes
    Take over idle games  on (the default): a game that a player started from the list and left makes way too, after the same
                          time. Off: it stays up until somebody holds Start
    Game sound            off (the default): silent until a button is pressed. The volume set in MiSTer stays as it is
  Start at power-on       on by default: the MiSTer starts straight into the list. Off: it starts as a normal MiSTer, with its own
                          main program and settings, and the list is opened with TATE_Arcade in MiSTer's Scripts menu.
                          MiSTer.ini and linux/user-startup.sh have no line of this script for it then. While the list is open,
                          a copy of MiSTer.ini with the lines is laid over it in memory. Start held for 10 seconds in the
                          list, or Esc and Y, gives the normal MiSTer back; so does a restart or a power cut. A change that
                          another tool makes to MiSTer.ini meanwhile is written to the card after a few seconds, but a tool
                          that replaces the file as a whole gets an error: close the list first. Super Attract Mode is
                          stopped while the list is open, and started again after it. TATE_Arcade is in the Scripts menu
                          with the option on too: it opens the list again without a restart. It opens only while MiSTer
                          uses its main .ini file, not one of the others that its menu can switch to
  Hold Start for MiSTer   off by default. On: Start held for 10 seconds in the game list opens MiSTer's menu, with no
                          keyboard. Always on while Start at power-on is off.
                          The list tells it after 4 seconds, and letting go stays in the list.
                          Players can do it too. A game then starts when Start is let go
  Start adds a coin       off by default. On: each press of Start in a game puts a coin in first, and presses Start about
                          half a second later. It presses Start again 1 and 3 seconds after the coin, for games that are
                          slow to take it, until the player does something. Games where that would pick a player or a level
                          get fewer presses (groups.json, "starts").
                          It works on continue screens too, and Coin still works. The second player's
                          Start puts one coin in too; when a game needs a credit for each player, press it again. Games that
                          take two coins for a play get two (groups.json, "coins"). A press during play adds a credit. Games
                          without a Coin button in their list stay as they are, and so do keys of a keyboard. Only for games
                          started from the TATE Arcade list, not from MiSTer's own menu, and not in Menus only
  Even game volume        on by default, and only for games started from TATE Arcade. It takes each game's volume from a list of
                          measured games (volumes.csv): loud games down in steps of 6 dB, quiet ones up by 6 or 12 dB when
                          their core has MiSTer's volume boost. The steps leave a few dB between games, and a quiet game on a
                          core without the boost stays quiet. Games that weren't measured, and the master volume, stay as they
                          are. A game that has a volume of its own keeps it. Nothing is written to MiSTer's config folder
  Stick repeat            how fast a held stick goes on: Normal (the default, 9 games a second), Slow (5), Fast (16) or Off (one
                          step for each push). Pages repeat slower than games: 3, 2 or 5 a second. A short push is always
                          one step
  Games to show           main: the menu's own list; all: its alternate versions too. Hidden games stay out of both
  Preview pictures        a picture of each game in the list. They come after Install, in the background, from the public
                          libretro-thumbnails collection (about 15 MB and 3 minutes, once; a restart meanwhile is fine).
                          Some that it has none of come from this project's own collection of screenshots.
                          For a game without one in either, the MiSTer takes one while the game is played for the first time (from
                          one minute after its start) and saves it when the game is left
                          On HDMI the pictures are larger, and larger still for Showcase and Close-up: after a change between
                          those layouts and the others they are downloaded again, and the old ones are shown until then
  Layout                  where things go in the list: List (the default), Showcase, Letters, Numbers, Marquee or Close-up.
                          In Letters, left and right change the letter; in the others, left is the previous page and right
                          the next page, and button B changes the category. Numbers and Marquee have no pictures; Showcase
                          and Close-up need Preview pictures
                          On HDMI each has a tall version with more names, larger pictures or larger letters
  Theme                   its colours and art: Neon (the default), Sunset, Playtime, Seventies, Cellophane or Maze. Every
                          theme works in every layout
  MiSTer's own menu: press Esc on a keyboard and answer Y, or take TATE Arcade out with Remove.
  TATE_Arcade in Scripts opens the list again. While Start at power-on is on, Reboot in MiSTer's menu does it too.
  With Hold Start for MiSTer on, holding Start in the list for 10 seconds opens it too.
  With TATE Arcade only that menu has no TATE folder: pick another Mode and press Install to add one.
  Over SSH: Scripts/rt-tate-setup.sh arcade off (or on), then restart.
  Super Attract Mode's start line in linux/user-startup.sh is paused while TATE Arcade starts at power-on, and put back when
  it doesn't.
  Its files are in vertical_menus/tate_arcade. It runs its own build of the MiSTer program, so a newer MiSTer from
  update_all isn't used while it is on (with Start at power-on off: while the list is open); Show status says
  when that is so. MiSTer.ini and linux/user-startup.sh get
  marked lines, and Remove gives both files back as they were.

Modified core files
  Methods used, in order: 1. implement or fix the original DIP settings; 2. connect the board's
  own flip circuit (used for cocktail mode) to a core setting; 3. use the game's own test-menu
  flip, with the core modified so the setting is saved; 4. fix core bugs that stopped a game
  running on a CRT; 5. last resort: add a flip the board never had (listed in cores/EXTRA.txt,
  "Additional functionality over the original hardware").
  Atomiswave (4 games): added flip that reads the system's own frame buffer in reverse, with no extra
  buffer or lag. Leland football (8 sets) and Asylum: added flip that reads the official core's own
  frame store in reverse, also with no extra buffer or lag: these aren't frame-buffer flip cores.
  The modified cores are added to _Arcade/cores under their own names next to the official ones. No
  official core or MRA is replaced, and Remove deletes only its own copies. Each change is sent to
  the core's developer; when an official core supports the flip, the script switches back to it.
  The per-core list is on the help pages of "Modified core files".

Frame-buffer flip cores (selected unless turned off; only with Modified core files)
  Some boards never had a screen flip. For some of them the only way to add one was to store the
  picture in a frame buffer and send it out reversed. The picture is one frame (1/60 s) late: APB,
  Turbo, Dirt Fox and Metal Hawk in CCW; Tank Cocktail one field.
  Not selected, these games use the stock core: the Other folder (or the scaler where that works).
  The help pages list the cores and games (games.csv column flip_impl: framebuffer).

Modified MRAs (selected unless turned off)
  This project's own MRA files for games on official cores: some choose another core or setting, others patch the
  game's program as it loads so it draws its picture turned. They are extra files in the TATE folders;
  the official MRAs stay as they are. MRAs for this project's cores belong to Modified core files.
  Not selected, the official MRA is used: in the menu if it can be upright, else in the Other folder.
  Carnival and Gorf (Program 1) with added flip: the official MRAs hold the games' sound samples, so
  these two are not in the download. Install makes them from the official MRA on this MiSTer (three
  changed lines each, listed in mra/made.json) into vertical_menus/.mra_made; the made file's md5 must
  match the copy tested on a CRT. Without the official MRA, or with a changed one, the entry is left out.
  Settings from before this option existed: it starts like the old "Install modified cores" option.

Fix game buttons (selected unless turned off)
  The MiSTer starts a game with the buttons its MRA or core lists. Many lists put Coin on R, Pause on a button that is
  easily hit, or the main button on B or Y. With this on, the TATE copies list:
    Coin = Select, Start = Start
    the game's main button = A, the others after it (B, X, Y)
    Pause, Service, Test, Tilt, cheats and save states = no button
    a game button that had none = a free one; turning left and right = L and R
  These are the buttons set up in the MiSTer's own main menu (Define joystick buttons), so they follow that setup on any pad
  or panel. An input that was in the way moves to a free button. Pause and the others can still be set by hand: Define
  joystick buttons in the game's own menu. A button map saved for a game is never read or changed, and still comes first,
  unless Consistent controls is on.
  A game shown by a link to the official MRA gets a copy with the same name instead when its list changes; the official MRA
  stays as it is. Combat Hawk, Gun.Smoke, Turbo, Turbo Tag, Tutankham and Tank Cocktail keep their own layout
  (groups.json, "layout"); only Coin, Start, Pause and the like are changed there. Games whose inputs aren't known stay as they are.

Consistent controls (off unless turned on)
  All games in the menus use the main button map (Define joystick buttons in MiSTer's normal main menu). Install moves the button
  maps saved for single games from config/inputs to config/inputs/rt-tate_set_aside, unopened. Turned off, or with Remove, the
  maps go back where they were. A map saved for the same game since then stays, and the older one is kept in
  rt-tate_set_aside/older. Maps of other games, autofire settings and the maps of a controller without a main map aren't touched.
  The help pages name the games that have a map of their own.

Game fixes
  Fixes for games that don't load or run right with their MiSTer files (not flips), from
  fixes/game_fixes.json; only fixes checked on a CRT are used. The official MRA is never
  changed: the menus get a fixed copy, and Remove takes it out. Each Install checks every
  fix against the official file: still broken = the TATE copy; the official file is fixed (same
  as the TATE copy, or passes the fix's upstream test) = the menu uses it again; changed but not
  known to be fixed = the TATE copy is kept and update.log says so. The help pages list every
  fix and each game's state on this MiSTer. With this off, games that don't work on their
  official file go to Other / Doesn't start; games with only wrong colours stay in the list.
  Raiden II (easier: Germany, US set 1, US prototype 11-16; harder: Raiden DX hardware, Korea): the
  official MRAs load only two of the four program ROMs (black screen). Both menus have fixed copies.
  Raiden DX.mra: an old file that may still be on the MiSTer, made for an older core (scrambled
  picture). Both menus leave it out; Raiden DX (UK) is the same game and works.
  Music Ball: its main CPU ROM is encrypted and the core doesn't decrypt it (black screen; the
  original entry is in Other / Doesn't start). Install reads games/mame/musicbal.zip,
  checks 01.bin's crc, decrypts it (the published MAME method) and writes the two entries'
  MRAs (CCW: decrypted; CW: decrypted + added flip) only on this MiSTer, in vertical_menus/
  .gamefixes; their md5 must match the copies tested on a CRT. No ROM data comes with the
  script. Without the zip (or with another 01.bin, or a changed official MRA) the two entries
  are left out ("not on this MiSTer") and update.log says why.

Scaler games (off unless selected; for a 15 kHz CRT)
  MiSTer.ini scaler entries for games with no other way to turn. Each entry names a 15 kHz
  video_mode (the global one if it is 15 kHz, else [Menu]'s if that is, else NTSC 240p), so the
  CRT never gets the HDMI mode, whatever other sections set. Install warns about other
  MiSTer.ini sections that turn the scaler on with no 15 kHz mode.

Game notes
  Joust 2 (CW): OSD Flip Screen switches the board's own flip circuit, so it isn't an added flip; the
  core file keeps its older name, RT-Joust2-AddFlip.
  SNK Triple Z80 games on the meatcores core (Arcade-SNKTripleZ80): Ikari Warriors and Victory Road
  (CW), ASO, HAL21, Jumping Cross and T.N.K III (CCW) use the core's own OSD Rotation 180, an added
  core option and not a flip of the original board. The Ikari board has no flip; the other boards'
  Flip Screen DIP breaks the game on this core. No frame buffer.
  Sega System 16 (Action Fighter, Ace Attacker, Major League, Passing Shot, Center Court, Sonic Boom,
  Wrestle War), CW: the RT-jts16 and RT-jts16b cores use the board's own flip, no scaler.
  Sega System 18: Desert Breaker (CW) and Hammer Away (CCW) need Modified core files. The RT-jts18 core
  uses the board's own flip and also turns the Mega Drive video layer, which the board couldn't:
  additional functionality over the original hardware, no frame buffer. Up to 4 lines are cut at one end.
  Without it Desert Breaker uses the scaler (select Scaler games) and Hammer Away has no CCW flip.
  Other / Not 15 kHz: the core doesn't send a 15 kHz picture, so don't load these on a 15 kHz CRT.
  Toobin' (25 kHz; its CW entries go through the scaler at 15 kHz, select Scaler games),
  Keyboardmania (31 kHz), Barrier (vector core, no safe signal known), and in CCW Tempest and
  Tac/Scan: these two cores follow the video_mode in MiSTer.ini, which is 31 kHz or more on most
  setups. Their CW entries go through the scaler at 15 kHz, select Scaler games.
  If MiSTer.ini has another section (a game, a core, or a name with *) that turns the scaler on
  with no 15 kHz video_mode, Install names it, the games it reaches and the line to add.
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
  FixEight: runs on the official ToaplanV25 core. Until that core is on the MiSTer, both menus need
  Modified core files; there the bottom line sits just off the edge of the test cabinet's tube.
  Galmedes, Earth Joker and Maze of Flott (TaitoAsuka and rmTaitoAsuka cores), CW: these need Install
  modified cores. With the official cores' flip the text sits a few pixels off. On Galmedes's high-score
  screen the text at the bottom is 7 pixels off in CW: that's how the game itself draws it. CCW uses the
  official cores.
  Chequered Flag, the TomSVR versions: no CCW flip, the core only turns the HDMI picture. The FF version
  works in both menus. The Japan set only exists for the TomSVR core, so it has no CCW entry.
  Drift Out (Europe, Cameltry conversion), CW and CCW: needs Modified core files. On the official core
  half of the track is black.
  Megumi Rescue [Game Flip], CW and CCW: uses the RT-SMSSysE-GameFlip core, so it needs Modified core
  files. Its menu has a Game Flip option (changing it restarts the game). Off, in CW, is the original
  game. On, in CCW, the core keeps the game's own cocktail flip on, with a small ROM patch that is only
  there while it's on, and moves the picture 8 pixels so it fits (that move is additional functionality
  over the original hardware). Without modified cores, CW has the official version and CCW has the TATE
  [cocktail flip] game file on the official core. There the HI-SCORE label at the top is half off the
  edge, and the core opens its menu by itself when the game starts: close it with the menu button.
  Cosmo Police Galivan, Ufo Robo Dangar, Ninja Emaki and Youma Ninpou Chou on the rmGalivan core, CW:
  these need Modified core files. With the official core's flip the sprites stay upside down.
  Nostradamus (all versions), CW: this needs Modified core files. With the official core's flip the
  background scrolls backwards. CCW uses the official core.
  Scooter Shooter, CCW: this needs Modified core files. With the official core's flip the riders and
  shots don't show. On the test cabinet a faint copy of the score line shows at the edge of the screen. It is
  probably a reflection in the bezel and still has to be checked in person.
  Minefield, Rescue and Apocaljpse Now, CCW: these need Modified core files. The official core's flip
  leaves the background shading unturned, so the sky and the ground or sea are shaded wrong. The
  RT-Scramble-Shade core turns the shading too. Whether the original board did that isn't proven. CW
  uses the official core.
  Dr. Micro, CW: the flip puts the score row at the top just off the edge of the tube.
  Super Qix: the RT-TomSVRSqixMcuFix core stops the game giving itself credits and counting coins double.
  CCW uses it for every version, where it also turns the picture. CW uses it for V1.0, V1.1, V1.2 and US;
  the bootlegs and Perestroika Girls stay on the official core in CW.
  Jr. Pac-Man and its Speedup Hack, CCW: these need Modified core files. The stock core's Flip Screen
  scrambles the background.
  Sky Smasher: the flip uses DIP SW1 no. 8. The board reads it and has the flip register, but the
  maker's manual prints that switch as NOT IN USE.
  Slap Fight (A76, A77), Tiger-Heli (US, Japan) and Alcon (US), the Jotego versions: these need Modified
  core files. Jotego doesn't release his core for MiSTer, so RT-jtslap is a build of his public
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
  the game doesn't start (Other / Doesn't start). The [fixed] copy works in both menus. This version's
  only known ROM dump has 21 damaged sprite bytes, so set 1 is the better choice.
  Road Fighter (set 3, unencrypted), Legendary Wings (US set 2) and Avengers (US, rev. C): these need
  Game fixes. Their official MRAs don't start or scramble the background; without the fix they are in
  Other / Doesn't start.
  Avengers (US, rev. C and D), CCW: with Modified core files the RT-jttrojan core turns the logo with the
  rest of the picture. The other versions use the official core.
  Traverse USA (2 versions), MotoTour and Shot Rider: on the official core the picture rolls on a CRT.
  With Modified core files and Game fixes the RT-TraverseUSA core draws 282 lines at 55 Hz, as in the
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
  place with the Flip Screen DIP on; the RT-jtf1gpr2 core corrects it. CW uses the official core.
  Solar Fox: needs Game fixes. The official MRA starts it with empty settings: green background and
  garbage tiles in play. Without the fix it is in Other / Doesn't start. CCW also needs Modified core
  files.
  Turbo Tag: needs Game fixes. With the official MRA most of each car is missing. Without the fix
  it is in Other / Doesn't start.
  Kick and Kick-Man: upright in CW as they are. CCW needs Modified core files: with the official
  core's Flip Screen option the picture sits about 16 pixels low and loses the bottom line. The RT-MCR1
  core moves the flipped picture back into place (additional functionality over the original hardware).
  Kick (cocktail): the official core mirrors it left to right. Both menus use the RT-MCR1 core, which
  doesn't, so it needs Modified core files.
  Argus and Valtric: the RT-Argus core also moves the picture 30 pixels, in CW and CCW, so the score and
  status lines aren't cut off on a CRT (additional functionality over the original hardware).
  Kingdom Grandprix and Shippu Mahou Daisakusen on the kingdmgp_mister core: no CW flip, its Screen
  Flip DIP breaks the picture. Use the [MD] versions in CW. CCW is fine.
  Mega Force: the official MRAs have the pad buttons in the wrong order, so Coin and Start don't
  work from a pad. The CCW copies have the right order.
  Karate Champ (all 10 versions): the official core starts with a black screen on about 1 load in 7. With
  Modified core files on, the RT-jtkchamp-NmiFix core keeps the NMI off at reset, as the board does. Not a flip.
  Tokio / Scramble Formation (not the bootleg): freezes a few seconds into the demo with the jtbubl
  core releases from 25 October 2026 on. It's a fault in the core, not the flip. Both menus use the
  RT-jtbubl-McuFix core, which doesn't freeze, so it needs Modified core files. Without it, the 12
  October release (jtbubl_20261012.rbf) runs.
  Monaco GP, CW: Rodimus's core draws the road white and the land green. With Modified core files on, the
  RT-Sega82-MonacoGP core uses the colours of Sega's circuit drawings: a grey road with a green belt and a
  yellow line on each side, and yellow land with green trees. Not a flip. Without it, Rodimus's core runs.
  Polaris, CW: needs Modified core files. The official core's flip swaps the colours of the sky and the
  sea; the RT-SpaceInvaders-PolarisBg core turns them with the picture. CCW uses the official core.
  Time Pilot (3 versions), Space Pilot, Time Pilot '84 (3 sets) and Mega Zone (6 versions), CCW: the
  [CCW] copies keep the board's own cocktail flip on, on the official cores. Mega Zone's copies skip
  the game's ROM test at power-on.
  Ganbare! Gonta!! 2 (Japan), CCW: needs Modified core files. The game's own test-menu setting SCREEN MODE:
  REVERSE turns the board's picture; the RT-Deco156Simple core does what the board does with it, and the [CCW]
  copy starts with that setting. The World version (Party Time) has no such flip.
  Kyros, Kyros no Yakata and Super Stingray (CCW), Lady Bug (3 versions) and Dorodon (2 versions) (CW),
  Exerion (Taito) (CCW): the [added flip] copies keep the board's own cocktail flip on, on the official
  cores. On the original it only turns the picture for player 2: additional functionality over the
  original hardware. Three Lady Bug / Dorodon versions use the [fixed] copy in CCW, because their official
  game files lack the colour PROMs.
  19XX (High Scores) and Dimahoo / Great Mahou Daisakusen (4 versions), CCW: the [CCW flip] copies start
  with the game's own test-menu flip setting in their save. A save you already have is never replaced.
  Reaktor, CCW: the [added flip] copy sets the board's flip latch, which the game never does, and turns
  the scroll and sprites to match. Additional functionality over the original hardware.
  Super Basketball (4 versions), CCW: needs Modified core files. The RT-jtsbaskt core turns the picture
  with the board's own flip, the players too.
  Space Pilot, Time Pilot (Atari) and Time Pilot (Centuri), CW: these need Game fixes. The
  official game files don't load the colour PROMs, so the screen stays black.
  Tutankham II: a 2026 version that needs its own ROM zip, tutankhm2.zip, next to tutankhm.zip. Without
  it the screen stays black, so each Install checks for the ROMs, also with Only games with ROMs
  not selected: not there = Other / Missing ROMs, there = back in both menus.
  Paddle Mania [MD]: sometimes stops at "ROM ERROR!" when it loads, with the official core as well as
  with the CCW flip core, so it isn't the flip. Load it again.
  Phelios (FF): the official MRA stops at a setup screen (EXIT = 1P START) on every load. With Game
  fixes it goes straight to the game; without, press P1 Start. The CCW entry of the other Phelios
  starts by itself.
  Assault, Cosmo Gang the Video, Dragon Saber and Phelios (Namco System 2, all versions) in CW: the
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
  from the MRA's defaults. Once an entry has its own copy it keeps it (with the options saved in
  it), and options saved in a linked entry don't make it a copy later. The list is in
  own_copies_cw.txt / own_copies_ccw.txt and update.log. Saves stay as they are, with one
  exception: when the flip a game needs changes (newer game data, or Modified core files
  switched), Install updates only the flip bits in a .CFG it wrote and keeps every other option.
  Flipped menu copies use the core's default buttons, not maps saved for the original game.

Remove
  A red screen of parts to select: TATE menus (selected at the start), Settings and saves (the changed ones),
  Core author files, The script (takes everything else with it), or Everything. It lists what goes and what
  stays, and asks once more before it removes anything.
  TATE menus: deletes both menu folders with their copies, the RT- cores Install added, the settings files (.CFG) and
  start-up saves (.nvm), and the script's block in MiSTer.ini (with the copy of MiSTer.ini Install kept, once the
  block is out). Games an older version had hidden show again.
  Only files Install made, and only while they are still what Install wrote. A .CFG or .nvm file that
  was there before Install is never deleted, also when it is identical to the TATE one. Files that changed since
  (core options you saved, saves from playing) stay unless Settings and saves is selected; kept
  ones can be removed by a later Remove (the line shows while there are any). Saves put in by a version before 14 December 2026 have no such record and always stay (update.log
  lists them). Unselecting one menu and pressing Install does the same for that menu and deletes its changed files
  too, without asking (the window after Install says how many). Deleted changed .CFG and .nvm
  files are backed up to vertical_menus/backups/ (last 5 backups kept). The next Install asks whether to
  put changed settings back; played saves come back by themselves.
  Stays: official games, cores and ROMs, all other files and MiSTer.ini lines, the DIP settings and
  button maps the MiSTer saved for the TATE copies, and this script with its downloaded cores, log and
  backups (unless The script is selected: its save backups then move to config/vertical_menus-backups).

Extra core authors (Options)
  Arcade cores outside the official list. Install writes one file per selected author,
  /media/fat/downloader/rt-tate_<author>.ini (the folder is made if it isn't there); Downloader and
  update_all read every .ini in that folder. Then run update_all, and Install again for their games.
  RT-Cores, the new arcade cores of this project, is selected by default. Install adds it once; taken off
  the list or removed, it stays off.
  RT-Cores Beta is off by default: 18 more games on those cores with known faults, such as missing
  sound. Taken off again, Install removes these games.
  An author already set up in downloader.ini or any other downloader .ini (same db_id or db_url) shows
  as already set up and is never touched. Remove deletes only the rt-tate_*.ini files, and the folder only
  if Install made it and it is empty.

More vertical games (Options, Extra core authors; off by default)
  Vertical games whose cores aren't in update_all. Install downloads the cores and their .mra files from the
  authors' GitHub pages, always the tested version, and checks each file before using it. You add the ROMs yourself;
  games without them are in Show missing games, and in the folders in Other / Missing ROMs.
  The cores go to _Arcade/cores, the .mra files stay in vertical_menus/more. A core you already have there is never
  replaced or changed. When the date in its name is older, the tested one goes next to it, and MiSTer uses the newer
  one. What can't be downloaded is left out, and the next Install tries again: Show status has the count,
  vertical_menus/update.log the reason.
  Off and Install, or Remove, deletes the downloaded files; one you changed stays.
  Monaco GP on pippazzu's core comes with this off too: it takes the place of the version on a modified core once its
  core and ROMs are here. While they aren't, the version on the modified core stays in the menus.
  Raiden Fighters 1, 2 and Jet run at 57 Hz on a CRT and at the core's own 54 Hz on HDMI. Install sets this by
  Screen type; the games' other options stay. A rate you pick in the core's own menu and save stays until
  Screen type changes. On a CRT the top edge can cut off the score line. How much depends on the
  monitor: the picture can be moved in the core's own menu, then saved there.

After update_all (no boot check and no option: Install does these each time)
  Add new vertical games  new vertical MRAs get the fix of the same set or of their core,
                          else they go to Other / Not tested yet
  Clean up changes        games update_all removed, renamed or replaced: rebuild their entries
  Use official cores      when an official core gains the flip, use it and remove the TATE copy
  Restore flip settings   puts back the script's MiSTer.ini scaler block and flip .CFG / .nvm files if they
                          were deleted (never overwrites ones you changed); takes a game's scaler
                          lines out once it no longer needs the scaler (only those lines)
  Game saves (.nvm, test-menu flips): written only for sets tested on a CRT on that core, and
                          never over a save already there. Before one of these is replaced or
                          removed, config/nvram files are backed up to vertical_menus/backups/
                          nvram-<time>.tgz (last 5 kept); a later Install puts played saves
                          back, or run: python3 vm.py nvrestore (never overwrites a file).
  Everything is logged in vertical_menus/update.log (Log button). Older versions added a line to
  linux/user-startup.sh; Install takes it out.

Folder names (Options, Folders)
  Start with _, up to 24 characters, none of / \ : * ? " < > |, not a MiSTer folder name.
  Install renames an installed folder; the name is recorded, so Remove still finds it.

Only games with ROMs (Options, Games; a first Install selects it; an existing install keeps its setting)
  Games whose ROMs or CHDs aren't on this MiSTer go to Other / Missing ROMs. The first start looks for them, with a
  progress bar; after that only new and changed files are read again. Show missing games lists the ones that would
  be in your list or menus with their ROMs, the same games Install counts; A on one shows the zip files it looks in,
  the MAME release and set types that hold them, the folder they go in and what is wrong now. missing_roms_cw.txt /
  missing_roms_ccw.txt in vertical_menus hold the same by zip file, to read on a PC. Once the ROMs are there,
  Install puts the games back in the list. When not one game has its ROMs (none copied yet, or their drive isn't
  connected), every game stays in the list and Install says so.

Hide adult games (Options, Games; a first Install selects it; an existing install keeps its setting)
  Leaves out games tagged as adults only (nudity): the menus, Organized folders and Other folder
  skip them; the MRAs stay on the MiSTer. The tags are the games.csv column adult, from the
  "* Mature *" tag of catver.ini (MAME 0.289, by setname or parent set), the Mature category of
  the Arcade Organizer data, the MRA's own Adult category, Nude/Explicit in the name and this project's own
  list. Install applies the choice.

Files kept across updates: settings.json, manifest.json, update.log, learned.csv, learned-data.txt, seen.json,
romcheck_cache.json, restart_log.txt (when TATE Arcade found that its list didn't reach the
screen, and whether it restarted the MiSTer for that; "Save report" in the setup copies it into the report).
