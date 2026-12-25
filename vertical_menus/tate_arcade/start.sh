#!/bin/sh
# Keeps TATE Arcade running. user-startup.sh starts this at power-on, when TATE Arcade is on.
# A list that stops within 5 seconds three times in a row gives MiSTer's own menu back until the next restart.
# A game that attract mode had silent gets its sound back when the list stops.
# MiSTer_kiosk.old: the main program from before an update, which ran on until this power-on.
# Preview pictures that are still missing are fetched in the background.
# ../.arcade_swap is there: the power went off while an update of TATE Arcade was put in place. The version from before comes back.
cd "$(dirname "$0")" || exit 1
rm -f MiSTer_kiosk.old
[ -e ../.arcade_swap ] && python3 -B ../vm.py arcadeundo > /dev/null 2>&1
python3 -B fetch_pictures.py > /dev/null 2>&1 &
fails=0
while [ $fails -lt 3 ]; do
	begun=$(cut -d. -f1 /proc/uptime)
	python3 -B menu.py > /tmp/kiosk_menu.log 2>&1
	rm -f /tmp/kiosk_silent
	if [ $(($(cut -d. -f1 /proc/uptime) - begun)) -lt 5 ]; then fails=$((fails + 1)); else fails=0; fi
	sleep 1
done
touch /tmp/kiosk_unlock
