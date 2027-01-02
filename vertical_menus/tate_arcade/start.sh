#!/bin/sh
# Keeps TATE Arcade running. At power-on MiSTer_kiosk starts this ("early"), long before Linux gets to user-startup.sh. That starts it
# too, for the case that the first one isn't there or has failed.
# However this ends, MiSTer's own menu can be used until the next restart: MiSTer_kiosk opens it once the file kiosk_unlock is there.
# That is the case after a list that crashed three times in a row, each time within a minute. stopped.txt has the reason, for the setup.
# With "ended" in that file, "Reboot" in MiSTer's menu doesn't bring the list back: there is none.
# A game that attract mode had silent gets its sound back when the list stops.
# MiSTer_kiosk.old: the main program from before an update, which ran on until this power-on.
# Preview pictures that are still missing are fetched in the background.
# ../.arcade_swap is there: the power went off while an update of TATE Arcade was put in place. The version from before comes back.
EARLY="/tmp/kiosk_early"
if [ "$1" = early ]; then
	echo $$ > "$EARLY"
elif [ -e "$EARLY" ]; then
	first=$(cat "$EARLY")
	rm -f "$EARLY"
	grep -q "start.sh" "/proc/$first/cmdline" 2> /dev/null && exit
	rm -f /tmp/kiosk_unlock
fi
trap 'echo ended >> /tmp/kiosk_unlock' EXIT
trap 'exit 1' HUP INT TERM
cd "$(dirname "$0")" || exit 1

# No main program runs soon after power-on: MiSTer_kiosk is damaged. Without that file MiSTer starts as its own.
main_runs() { ls -l /proc/[0-9]*/exe 2> /dev/null | grep -q '/MiSTer[^/]*$'; }
rescue() {
	for wait in 20 5 5; do
		sleep $wait
		main_runs && return
	done
	mv MiSTer_kiosk MiSTer_kiosk.bad && cd ../../.. && exec ./MiSTer
}

rm -f MiSTer_kiosk.old stopped.txt
[ -e ../.arcade_swap ] && python3 -B ../vm.py arcadeundo > /dev/null 2>&1
rescue > /dev/null 2>&1 &
{
	[ "$1" = early ] && sleep 15        # the network isn't up yet
	[ -e starting.pic ] || python3 -B first_page.py        # after an update without an Install: there from the next power-on
	exec python3 -B fetch_pictures.py
} > /dev/null 2>&1 &
# Python keeps the list compiled next to it (MiSTer's Python: menu.pyc beside menu.py) and compares date and size. It would also run one
# whose program is gone, and a power cut can damage one: after a crash all are made again.
for file in *.pyc looks/*.pyc; do [ -e "${file%c}" ] || rm -f "$file"; done
fails=0
while [ $fails -lt 3 ]; do
	begun=$(cut -d. -f1 /proc/uptime)
	python3 -c 'import menu; menu.main()' menu.py > /tmp/kiosk_menu.log 2>&1      # as a module Python keeps it compiled
	ended=$?
	ran=$(($(cut -d. -f1 /proc/uptime) - begun))
	rm -f /tmp/kiosk_silent
	# 0 and 143: it starts again because the setup changed something
	case $ended in 0 | 143) short=5 ;; *) short=60 ;; esac
	if [ $ran -lt $short ]; then fails=$((fails + 1)); rm -f *.pyc looks/*.pyc; else fails=0; fi
	sleep 1
done
{ echo "The game list ended $fails times, last with code $ended after $ran s"; tail -n 20 /tmp/kiosk_menu.log; } > stopped.txt
