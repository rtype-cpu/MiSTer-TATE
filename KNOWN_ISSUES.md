# Known issues

- **A new official core with its own flip is used from the next Install.** When an official core gains
  the flip, this script switches the game to it and removes its copy of the modified core. The switch
  happens when Install is pressed, not when update_all brings the core.
- **Menu folders moved by hand.** A TATE menu folder that was moved or renamed outside this script may
  not be recognised at the next Install. Change the folder names in this script (*Options*, *Folders*).
- **TATE Arcade keeps its own MiSTer version.** While it is on, a newer MiSTer from update_all isn't used. *Show status*
  says when that is so. A later release of this script brings a newer one.
- **On a CRT, TATE Arcade needs a 15 or 31 kHz picture from the MiSTer menu.** It follows what `MiSTer.ini` already sends: a 15 kHz
  setup stays at 15 kHz. Any other scaler mode is refused, and its page under *Options* says why. 31 kHz was measured on a
  MiSTer, but not seen on a 31 kHz CRT yet.
- **`direct_video` is new in TATE Arcade.** It was tested on a PC only, not with a RetroTINK 4K or an HDMI to VGA converter.
  `direct_video=1` works, `2` is refused: there the MiSTer decides by the HDMI device it finds.
- **No Scaler games with `direct_video=1`.** It sends the game past the MiSTer's scaler, which turns them. They stay in
  *Other vertical games*.
- **HDMI screens are new in TATE Arcade.** The screen has to be turned on its side. This was tested on a PC only. A few cores
  have no option to leave the picture unrotated, so their games can lie on their side when started from the list.
- **Some games have no preview picture at first.** The public collection has none for them. The MiSTer takes one itself when
  such a game is played for longer than a minute. Four Atomiswave games stay without one.

Found something else? [Open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues).
