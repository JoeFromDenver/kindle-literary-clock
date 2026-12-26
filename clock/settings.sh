#!/bin/sh
# Kindle clock: hand the screen back to the Kindle framework.
#
# The clock stops the framework at boot, so Settings is unreachable while it
# runs. This stops the clock, flashes the zone that was tapped, puts the splash
# up, and starts X and the framework so Wi-Fi can be changed with Amazon's own
# UI.
#
# The way back is the "Lit Clock" scriptlet in the library, which stops the
# framework and restarts the clock. There is deliberately no timer: some people
# read on the same device, and a clock that seizes the screen mid-chapter is
# worse than one that waits to be asked.
#
# touch.sh starts this with setsid and exits. That matters twice over: stopping
# the clock job kills the job's process tree, so without a new session this
# script would be killed by its own `stop kindle_clock`; and the clock has to be
# stopped before anything is drawn, or its next tick paints over the splash.

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${SPLASH:=/mnt/us/timelit/splash.png}"

LOG=/mnt/us/timelit/settings.log
exec >> "$LOG" 2>&1
echo "--- $(date) settings start ---"

PANEL_W=$(eips -i 2>/dev/null | grep 'xres:' | sed 's/.*xres:[^0-9]*\([0-9][0-9]*\).*/\1/')
PANEL_H=$(eips -i 2>/dev/null | grep 'yres:' | sed 's/.*yres:[^0-9]*\([0-9][0-9]*\).*/\1/')
[ -z "$PANEL_W" ] && PANEL_W=600
[ -z "$PANEL_H" ] && PANEL_H=800
# The status page rows are written for an 800 px panel; the instructions sit in
# the bottom third of that layout.
BOTTOM=$((PANEL_H * 620 / 800))

# Stop the clock first. It redraws every 55 s and would paint over the splash.
/sbin/stop kindle_clock
echo "kindle_clock: $(/sbin/initctl status kindle_clock 2>&1)"
rm -f /mnt/us/timelit/paused

# Flash the whole panel, so the hold has visible feedback, then put the splash
# up. The status page has no zones any more, so the flash is the screen.
eips -d l=00,w=$PANEL_W,h=$PANEL_H -x 0 -y 0
sleep 1
eips -c
[ -f "$SPLASH" ] && eips -f -g "$SPLASH"

# Instructions over the lower strip, so the splash stays visible.
eips -d l=ff,w=$PANEL_W,h=$((PANEL_H - BOTTOM)) -x 0 -y $BOTTOM
eips 3 $((BOTTOM / 20 + 1)) "Starting the Kindle interface."
eips 3 $((BOTTOM / 20 + 3)) "This takes about a minute."
eips 3 $((BOTTOM / 20 + 5)) "Settings > Wi-Fi to change networks."
eips 3 $((BOTTOM / 20 + 7)) "Tap Lit Clock in the library to come back."

/sbin/start x
sleep 3
echo "x: $(/sbin/initctl status x 2>&1)"

# The clock leaves this file to keep the framework from starting on boot.
# Remove it or the framework pre-start stops itself and the Kindle UI never
# appears.
rm -f /mnt/us/DONT_START_FRAMEWORK
/sbin/start framework
sleep 3
echo "framework: $(/sbin/initctl status framework 2>&1)"

# If the framework did not come up, the device has neither a UI nor a clock.
# Put the clock back rather than leaving a dead screen.
i=0
while [ $i -lt 30 ]; do
	/sbin/initctl status framework 2>/dev/null | grep -q start/running && break
	sleep 1
	i=$((i + 1))
done
if ! /sbin/initctl status framework 2>/dev/null | grep -q start/running; then
	echo "framework did not start after 30s; returning to the clock"
	/sbin/start kindle_clock
fi
echo "--- $(date) settings done ---"
