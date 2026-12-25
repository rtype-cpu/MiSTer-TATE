# Known issues

- **A new official core with its own flip is used from the next Install.** When an official core gains
  the flip, this script switches the game to it and removes its copy of the modified core. The switch
  happens when Install is pressed, not when update_all brings the core.
- **Menu folders moved by hand.** A TATE menu folder that was moved or renamed outside this script may
  not be recognised at the next Install. Change the folder names in this script (*Options*, *Folders*).
- **TATE Arcade keeps its own MiSTer version.** While it is on, a newer MiSTer from update_all isn't used. *Show status*
  says when that is so. A later release of this script brings a newer one.
- **On a CRT, TATE Arcade needs a 15 or 31 kHz picture from the MiSTer menu.** It follows what `MiSTer.ini` already sends: a 15 kHz
  setup stays at 15 kHz. Any other scaler mode is refused unless *Screen type* is HDMI, and its page under *Options* says
  why. 31 kHz was measured on a MiSTer, but not seen on a 31 kHz CRT yet.
- **TATE Arcade with `direct_video` is untested.** `direct_video=1` should work in theory, but was not tried with an RT4K,
  another scaler or an HDMI to VGA converter yet. `direct_video=2` is refused: there the MiSTer decides by the HDMI device
  it finds.
- **No Scaler games with `direct_video=1`.** It sends the game past MiSTer's scaler, which turns them. They stay in
  *Other vertical games*.
- **TATE Arcade on an HDMI screen is new: please test and report any issues.** The screen has to be turned CW or CCW. Brick Zone can't
  be left unrotated and stays sideways. Some other cores were not checked for this.
- **112 of the 140 newer Rodimus games were not seen on a CRT yet.** All were started on a MiSTer and looked at in
  screenshots. On the CRT, 13 of the 28 checked games lose a strip at an edge, such as a score or lives row.
- **Some games have no preview picture at first.** The public collection has none for them. The MiSTer takes one itself when
  such a game is played for longer than a minute. Four Atomiswave games stay without one.

Found something else? [Open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues).
