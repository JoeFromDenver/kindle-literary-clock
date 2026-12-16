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
#   on the clock
#     hold 3 s anywhere            status page, opened while the finger is down
#     tap the top strip            frontlight on or off (Paperwhite only)
#     tap the left or right third  previous or next quote for this minute
#
#   on the status page
#     tap anywhere                 back to the clock
#     hold 2 s anywhere            hand the screen to the Kindle framework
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
LAUNCH=/tmp/touch.launch    # 1 when the timer started the Kindle menu

LONG=3          # seconds held on the clock before the status page opens
LAUNCH_HOLD=2   # seconds held on the status page before the Kindle menu starts
TOP_STRIP=140   # y below which a tap means the frontlight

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

# One reader only. A second copy would steal events from the first.
#
# `set -C` makes the create atomic: the redirect fails when the file already
# exists, so two starts cannot both win the way they can with a check-then-write
# pidfile. The pid inside only says whether the holder is still alive.
LOCKFILE=/mnt/us/timelit/touch.lock
if ( set -C; echo $$ > "$LOCKFILE" ) 2>/dev/null; then
	:
else
	old=$(cat "$LOCKFILE" 2>/dev/null)
	if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then
		case "$(tr '\0' ' ' < "/proc/$old/cmdline" 2>/dev/null)" in
		*touch.sh*) exit 0 ;;
		esac
	fi
	rm -f "$LOCKFILE"
	( set -C; echo $$ > "$LOCKFILE" ) 2>/dev/null || exit 0
fi
echo $$ > "$PIDFILE"
# Released on EXIT only: a copy that takes TERM but does not die must keep its
# lock, or the next start runs beside it and steals its events.
trap 'rm -f "$LOCKFILE" "$PIDFILE"' EXIT

echo clock > "$STATE"
echo 0 > "$DOWN"
rm -f "$SHOWN" "$LAUNCH"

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
		rm -f "$SHOWN" "$LAUNCH"

		if [ "$(cat "$STATE" 2>/dev/null)" = status ]; then
			# On the status page a hold opens the Kindle menu. settings.sh
			# does the flash, the splash and the framework start, because it
			# has to stop the clock first and that would kill this script.
			(
				sleep $LAUNCH_HOLD
				[ "$(cat "$DOWN" 2>/dev/null)" = 1 ] || exit 0
				touch "$LAUNCH"
				setsid sh "$SETTINGS" >/dev/null 2>&1 &
			) &
		else
			# On the clock a hold opens the status page, while the finger is
			# still down.
			(
				sleep $LONG
				[ "$(cat "$DOWN" 2>/dev/null)" = 1 ] || exit 0
				touch "$SHOWN"
				touch "$PAUSE"
				sh "$STATUS"
				echo status > "$STATE"
			) &
		fi
	elif [ "$released" = 1 ] && [ "$down" = 1 ]; then
		down=0
		echo 0 > "$DOWN"

		# A timer already acted on this press.
		[ -f "$SHOWN" ] && { rm -f "$SHOWN"; continue; }
		[ -f "$LAUNCH" ] && { rm -f "$LAUNCH"; exit 0; }

		if [ "$(cat "$STATE" 2>/dev/null)" = status ]; then
			# A tap anywhere returns to the clock. The page appearing is the
			# feedback, so there is no flash to wait for.
			rm -f "$PAUSE"
			sh "$TIMELIT"
			echo clock > "$STATE"
		else
			# Clock zones.
			px=$(to_px "$x" "$PANEL_W")
			py=$(to_px "$y" "$PANEL_H")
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
