# Known issues

- **A new official core with its own flip is used from the next Install.** When an official core gains
  the flip, this script switches the game to it and removes its copy of the modified core. The switch
  happens when Install is pressed, not when update_all brings the core.
- **Menu folders moved by hand.** A TATE menu folder that was moved or renamed outside this script may
  not be recognised at the next Install. Change the folder names in this script (*Options*, *Folders*).
- **TATE Arcade keeps its own MiSTer version.** While it is on, a newer MiSTer from update_all isn't used. *Show status*
  says when that is so. A later release of this script brings a newer one.
- **On a CRT, TATE Arcade works with a 15 kHz or 31 kHz picture** and follows what `MiSTer.ini` already sends. Other
  modes, such as 720p or 1080p, need *Screen type*, on the main page, set to HDMI. 31 kHz is new:
  please test and report any issues.
- **TATE Arcade with `direct_video=1` is new: please test and report any issues.** It should work in theory with an
  RT4K, another scaler or an HDMI to VGA converter.
- **TATE Arcade with `direct_video=2` is new too: please test and report any issues.** It is refused with one set of
  `MiSTer.ini` settings: `direct_video=2`, `forced_scandoubler=1` and a 15 kHz scaler mode together, with *Screen type* CRT.
- **No Scaler games with `direct_video=1` or `2`.** Direct video sends the game past MiSTer's scaler, which turns them. They stay in
  *Other vertical games*.
- **TATE Arcade on an HDMI screen is new: please test and report any issues.** The screen has to be turned CW or CCW.
  If the list looks stretched, set *Screen type*, on the main page, to HDMI. Brick Zone can't be left unrotated and stays sideways. Some other cores were not checked for this.
- **Attract mode can't see SNAC or DB15 controllers.** They are wired straight to the core, so the games go on changing while someone
  plays on one. Leave *Attract mode* off with those.
- **A game can leave the screen black until the MiSTer restarts.** A few cores do this now and then when they are reset or
  left. The games after it stay black too. When TATE Arcade's list stays black on a CRT for 10 seconds, the
  MiSTer restarts by itself, once.
  With `direct_video` on, restart it by hand.

Found something else? [Open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues).
