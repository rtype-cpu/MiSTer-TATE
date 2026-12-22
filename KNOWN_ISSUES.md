# Known issues

- **A new official core with its own flip is used from the next Install.** When an official core gains
  the flip, this script switches the game to it and removes its copy of the modified core. The switch
  happens when Install is pressed, not when update_all brings the core.
- **Put back can miss one or two game settings.** After Remove and a new Install, *Put back* returns
  the saved game settings. In tests it returned 1 or 2 fewer than expected in a few runs (for example
  339 of 340). The cause is not found yet.
- **Menu folders moved by hand.** A TATE menu folder that was moved or renamed outside this script may
  not be recognised at the next Install. Change the folder names in this script (*Options*, *Folders*).

Found something else? [Open an issue](https://github.com/rtype-cpu/MiSTer-TATE/issues).
