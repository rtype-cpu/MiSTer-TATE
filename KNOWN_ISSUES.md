# Known issues

- **A new official core with its own flip is used from the next Install.** When an official core gains
  the flip, this script switches the game to it and removes its copy of the modified core. The switch
  happens when Install is pressed, not when update_all brings the core.
- **Put back can miss one or two game settings.** After Remove and a new Install, *Put back* returns
  the saved game settings. In tests it returned 1 or 2 fewer than expected in a few runs (for example
  339 of 340). The cause is not found yet.
- **Menu folders moved by hand.** A TATE menu folder that was moved or renamed outside this script may
  not be recognised at the next Install. Change the folder names in this script (*Options*, *Folders*).
- **TATE Arcade keeps its own MiSTer version.** While it is on, a newer MiSTer from update_all isn't used. *Show status*
  says when that is so. A later release of this script brings a newer one.
- **TATE Arcade needs a 15 kHz picture from the MiSTer menu.** It can't run with `direct_video=1`, `forced_scandoubler=1`
  or a scaler mode that isn't 15 kHz. Its page under *Options* says why when it can't.
- **TATE Arcade was tested on a CRT turned CW.** The CCW list is there, but it hasn't been on a real CCW screen yet.
- **Some games have no preview picture.** The public collection has none for them. The list works the same.

Found something else? [Open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues).
