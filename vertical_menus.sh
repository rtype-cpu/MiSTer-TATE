#!/bin/bash
# Vertical menus for a rotated arcade CRT (MiSTer Scripts menu).
# Builds _[ TATE CW ] and _[ TATE CCW ] in the main menu: every vertical game known to show
# the right way up on that cabinet, turned by the game's DIP switch or the core's own flip
# where needed. Optional MiSTer.ini scaler entries for games with no native fix.
# "Remove" takes out everything it made. Run it again after update_all and press Install.
# The menu itself can be drawn rotated (Rotate this menu). Files: Scripts/vertical_menus/
# Text-only console menu: VM_PLAIN=1. Command line: python3 vertical_menus/vm.py help
DIR="$(dirname "$(readlink -f "$0")")/vertical_menus"
exec python3 "$DIR/ui.py" "$@"
