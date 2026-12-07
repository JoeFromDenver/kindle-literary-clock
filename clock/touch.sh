#!/bin/sh
# Kindle clock: touch reader.
#
# One reader for every Kindle we have tested. Everything that differs between
# models is in the table below and in the two detection blocks that follow it;
# the state machine is shared.
#
#   Model         Node     Name      Raw axis      Press signal
#   Paperwhite 1  event0   cyttsp    panel pixels  BTN_TOUCH
#   Touch         event3   zforce    0-4095        ABS_MT_TRACKING_ID
#
# A new model needs a row here, its name in find_touch(), and its raw maximum in
# raw_max(). Nothing else should have to change.
#
# Gestures:
#
#   hold 3 s anywhere            status page, opened while the finger is down
#   tap the top zone on status   back to the clock
#   tap the bottom zone          hand the screen to the Kindle framework
#   tap the top strip            frontlight on or off (Paperwhite only)
#   tap the left or right third  previous or next quote for this minute
#
# The status page opens on the hold, not the release, so the screen changing is
# the signal to let go. That needs a timer beside the blocking read, which is
# why the state lives in files: the timer is a subshell and cannot set the
# reader's variables.
#
# 16-byte input_event on 32-bit ARM: sec, usec, type|code<<16, value. hexdump
# prints those four words as decimals and the shell splits the packed word.

PIDFILE=/mnt/us/timelit/touch.pid
PAUSE=/mnt/us/timelit/paused
TIMELIT=/mnt/us/timelit/timelit.sh
STATUS=/mnt/us/timelit/status.sh
SETTINGS=/mnt/us/timelit/settings.sh
CONF=/mnt/us/timelit/clock.conf

STATE=/tmp/touch.state      # clock | status
DOWN=/tmp/touch.down        # 1 while a finger is down
SHOWN=/tmp/touch.shown      # 1 when the timer opened the status page

LONG=3          # seconds held before the status page opens
TOP_STRIP=140   # y below which a tap means the frontlight
TOP=100         # status page: top zone, matches the rows status.sh draws
BOTTOM=620      # status page: bottom zone

[ -f "$CONF" ] && . "$CONF"
: "${FL_INTENSITY:=8}"

# The touchscreen is not always event0, and the name is the only stable handle.
find_touch() {
	awk '
		/^N: Name=/ { name = $0 }
		/^H: Handlers=/ {
			if (name ~ /zforce|cyttsp/) {
				for (i = 1; i <= NF; i++)
					if ($i ~ /^event[0-9]+$/) { print "/dev/input/" $i; exit }
			}
		}
	' /proc/bus/input/devices 2>/dev/null
}

# The raw axis maximum. 0 means the driver already reports panel pixels.
raw_max() {
	case "$1" in
	*zforce*) echo 4095 ;;
	*)        echo 0 ;;
	esac
}

TOUCH_NAME=$(awk '/^N: Name=/ { name = $0 } /^H: Handlers=/ { if (name ~ /zforce|cyttsp/) { print name; exit } }' /proc/bus/input/devices 2>/dev/null)
DEV=$(find_touch)
[ -n "$DEV" ] || DEV=/dev/input/event0
RAW_MAX=$(raw_max "$TOUCH_NAME")

PANEL_W=$(eips -i 2>/dev/null | grep 'xres:' | sed 's/.*xres:[^0-9]*\([0-9][0-9]*\).*/\1/')
PANEL_H=$(eips -i 2>/dev/null | grep 'yres:' | sed 's/.*yres:[^0-9]*\([0-9][0-9]*\).*/\1/')
[ -z "$PANEL_W" ] && PANEL_W=600
[ -z "$PANEL_H" ] && PANEL_H=800

# The status page rows are written for an 800 px panel; scale the zones to match.
TOP=$((PANEL_H * 100 / 800))
BOTTOM=$((PANEL_H * 620 / 800))

# One reader only. A second copy would steal events from the first. Check the
# cmdline as well as the PID, because PIDs are reused.
if [ -f "$PIDFILE" ]; then
	old=$(cat "$PIDFILE" 2>/dev/null)
	if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then
		case "$(tr '\0' ' ' < "/proc/$old/cmdline" 2>/dev/null)" in
		*touch.sh*) exit 0 ;;
		esac
	fi
fi
echo $$ > "$PIDFILE"
trap 'rm -f "$PIDFILE"' EXIT INT TERM

echo clock > "$STATE"
echo 0 > "$DOWN"
rm -f "$SHOWN"

x=0
y=0
down=0

# Scale a raw axis to panel pixels. Devices that already report pixels pass
# through unchanged.
to_px() {
	if [ "$RAW_MAX" -gt 0 ]; then
		echo $(( $1 * $2 / RAW_MAX ))
	else
		echo "$1"
	fi
}

toggle_light() {
	cur=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
	# No frontlight on this model.
	[ -z "$cur" ] && return
	if [ "$cur" = "0" ]; then
		lipc-set-prop com.lab126.powerd flIntensity "$FL_INTENSITY" >/dev/null 2>&1
	else
		lipc-set-prop com.lab126.powerd flIntensity 0 >/dev/null 2>&1
	fi
}

# Hold the device open for the life of the reader. Opening and closing it per
# event loses everything that arrives in the gap, which is how the release after
# the status page draw went missing and left the reader stuck thinking a finger
# was still down.
exec 3< "$DEV"

while :; do
	ev=$(dd bs=16 count=1 <&3 2>/dev/null | hexdump -e '4/4 "%d " "\n"')
	if [ -z "$ev" ]; then
		exec 3< "$DEV" 2>/dev/null || sleep 1
		continue
	fi
	set -- $ev
	[ $# -lt 4 ] && continue

	tc=$3
	val=$4
	type=$((tc & 65535))
	code=$((tc >> 16))

	# Coordinates.
	if [ "$type" = 3 ]; then
		case "$code" in
		53) x=$val ;;
		54) y=$val ;;
		esac
	fi

	# Press. cyttsp sends BTN_TOUCH, zforce sends the MT tracking id, and a
	# reader that waits for only one of them never arms on the other.
	pressed=0
	released=0
	if [ "$type" = 1 ] && [ "$code" = 330 ]; then
		[ "$val" = 1 ] && pressed=1
		[ "$val" = 0 ] && released=1
	elif [ "$type" = 3 ] && [ "$code" = 57 ]; then
		[ "$val" = 0 ] && pressed=1
		[ "$val" = -1 ] && released=1
	fi

	if [ "$pressed" = 1 ] && [ "$down" = 0 ]; then
		down=1
		echo 1 > "$DOWN"
		rm -f "$SHOWN"
		# Open the status page while the finger is still down.
		(
			sleep $LONG
			[ "$(cat "$DOWN" 2>/dev/null)" = 1 ] || exit 0
			touch "$SHOWN"
			touch "$PAUSE"
			sh "$STATUS"
			echo status > "$STATE"
		) &
	elif [ "$released" = 1 ] && [ "$down" = 1 ]; then
		down=0
		echo 0 > "$DOWN"

		# The timer already opened the status page for this press.
		[ -f "$SHOWN" ] && { rm -f "$SHOWN"; continue; }

		px=$(to_px "$x" "$PANEL_W")
		py=$(to_px "$y" "$PANEL_H")

		if [ "$(cat "$STATE" 2>/dev/null)" = status ]; then
			if [ "$py" -ge $BOTTOM ]; then
				# settings.sh does the flash, the splash and the framework
				# start, because it has to stop the clock first and that
				# would kill this script.
				setsid sh "$SETTINGS" >/dev/null 2>&1 &
				exit 0
			fi
			eips -d l=00,w=$PANEL_W,h=$TOP -x 0 -y 0
			sleep 1
			rm -f "$PAUSE"
			sh "$TIMELIT"
			echo clock > "$STATE"
		else
			# Clock zones.
			if [ "$py" -lt $TOP_STRIP ]; then
				toggle_light
			elif [ "$px" -lt $((PANEL_W / 3)) ]; then
				sh "$TIMELIT" prev
			elif [ "$px" -gt $((PANEL_W * 2 / 3)) ]; then
				sh "$TIMELIT" next
			fi
		fi
	fi
done
