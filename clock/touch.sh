#!/bin/sh
# Literary Clock: touch reader.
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
#     hold 6 s anywhere            hand the screen to the Kindle framework
#     tap the top strip            frontlight on or off (Paperwhite only)
#     tap the left or right third  previous or next quote for this minute
#
#   on the status page
#     tap the minus / plus button  frontlight down / up, redrawn in place
#     tap anywhere else            back to the clock
#     hold 2 s anywhere            power the device off
#     hold 6 s anywhere            hand the screen to the Kindle framework
#
# The status page's hold arms the power off at two seconds, with a flash so the
# hold has feedback, and the release acts. Holding on past six seconds hands the
# screen to the framework instead, so both actions share one press. The clock's
# own six-second hold does the same thing without going through the status page.
#
# The status page opens on the hold, not the release, so the screen changing is
# the signal to let go. That needs a timer beside the blocking read, which is
# why the state lives in files: the timer is a subshell and cannot set the
# reader's variables.
#
# The timer is bound to the press that armed it by a sequence number. A timer
# that only asks "is a finger down" fires inside the next press, so a tap opens
# the status page whenever the previous tap was less than three seconds
# earlier, and on the status page the same race hands the screen to the
# framework. A new press bumps the sequence and the old timer gives up.
#
# 16-byte input_event on 32-bit ARM: sec, usec, type|code<<16, value. hexdump
# prints those four words as decimals and the shell splits the packed word.

PIDFILE=/mnt/us/timelit/touch.pid
PAUSE=/mnt/us/timelit/paused
NOTICE=/mnt/us/timelit/notice
TIMELIT=/mnt/us/timelit/timelit.sh
STATUS=/mnt/us/timelit/status.sh
SETTINGS=/mnt/us/timelit/settings.sh
POWEROFF=/mnt/us/timelit/poweroff.sh
CONF=/mnt/us/timelit/clock.conf

STATE=/tmp/touch.state      # clock | status
DOWN=/tmp/touch.down        # 1 while a finger is down
SEQ=/tmp/touch.seq          # which press the pending timer belongs to
SHOWN=/tmp/touch.shown      # 1 when the timer opened the status page
LAUNCH=/tmp/touch.launch    # 1 when the timer started the Kindle menu
ARMED=/tmp/touch.armed      # 1 when the hold reached the power-off threshold
POWERED=/tmp/touch.powered  # 1 when the power off has started

LONG=3          # seconds held on the clock before the status page opens
MENU_HOLD=6     # seconds held on the clock before the Kindle menu starts
LAUNCH_HOLD=2   # seconds held on the status page before the power off
TOP_STRIP=140   # y below which a tap means the frontlight

[ -f "$CONF" ] && . "$CONF"
: "${FL_INTENSITY:=8}"

# The touchscreen is not always event0, and its name differs by model, so pick
# it by capability instead: the device whose ABS bitmask carries a position
# axis. ABS_MT_POSITION_X (53) means multi-touch; ABS_X (0) means the older
# single-touch drivers. Multi-touch wins when both are present.
#
# The bitmask is printed as hex words, most significant first, and the word
# width follows the kernel: 8 hex digits on 32-bit ARM, 16 on 64-bit. Joining
# the words into one string makes the bit position independent of that.
find_touch() {
	awk '
	function bit(s, b,   L, pos, d, v) {
		L = length(s)
		pos = L - int(b / 4)
		if (pos < 1) return 0
		d = tolower(substr(s, pos, 1))
		v = index("0123456789abcdef", d) - 1
		if (v < 0) return 0
		return int(v / (2 ^ (b % 4))) % 2
	}
	function flush(   ev, n, w, i) {
		if (abs != "" && (bit(abs, 53) || bit(abs, 0))) {
			ev = ""
			n = split(h, w, " ")
			for (i = 1; i <= n; i++) {
				# The first handler is glued to the label:
				# "H: Handlers=kbd event0". Strip it before matching.
				sub(/^Handlers=/, "", w[i])
				if (w[i] ~ /^event[0-9]+$/) ev = w[i]
			}
			if (ev != "") {
				if (bit(abs, 53) && !best_mt) { best = ev; best_mt = 1 }
				else if (best == "") best = ev
			}
		}
		h = ""; abs = ""
	}
	/^I: Bus=/ { flush() }
	/^H: Handlers=/ { h = $0 }
	/^B: ABS=/ {
		s = ""
		# The first mask word is glued to the label: "B: ABS=6e58000 0".
		# Start at field 2 and strip the prefix, or the high word is lost.
		for (i = 2; i <= NF; i++) {
			w = $i
			if (i == 2) sub(/^ABS=/, "", w)
			# The kernel prints each word without zero padding, so a high
			# word of 0x6e58000 arrives as 7 characters and every bit
			# position after it shifts. Pad each word to its 32-bit width
			# before joining. On a 64-bit kernel the words are already 16
			# characters and this leaves them alone.
			while (length(w) < 8) w = "0" w
			s = s w
		}
		abs = s
	}
	END { flush(); if (best != "") print "/dev/input/" best }
	' /proc/bus/input/devices 2>/dev/null
}

# The raw axis maximum. 0 means the driver already reports panel pixels.
raw_max() {
	case "$1" in
	*zforce*)  echo 4095 ;;
	*cyttsp*)  echo 0 ;;
	*mxc_ts*)  echo 4095 ;;
	# goodix on the Paperwhite 4 (5.17.1) reports panel pixels, measured:
	# a tap on the centre of a 1072 wide panel reports x=536. Do not assume
	# 12-bit here.
	*goodix*)  echo 0 ;;
	*ft5x06*)  echo 4095 ;;
	*egalax*)  echo 4095 ;;
	*atmel*)   echo 4095 ;;
	*)         echo 0 ;;
	esac
}

DEV=$(find_touch)
[ -n "$DEV" ] || DEV=/dev/input/event0
# The driver name comes from sysfs, so it always belongs to the device we chose.
TOUCH_NAME=$(cat "/sys/class/input/${DEV##*/}/device/name" 2>/dev/null)

# Test hooks. Pointing the reader at a FIFO of synthetic events exercises the
# whole state machine, timers included, without a finger on the panel; the name
# has to be given too, because a FIFO has no sysfs entry to read it from.
[ -n "$TOUCH_DEV" ] && DEV=$TOUCH_DEV
[ -n "$TOUCH_NAME_OVERRIDE" ] && TOUCH_NAME=$TOUCH_NAME_OVERRIDE
RAW_MAX=$(raw_max "$TOUCH_NAME")

PANEL_W=$(eips -i 2>/dev/null | grep 'xres:' | sed 's/.*xres:[^0-9]*\([0-9][0-9]*\).*/\1/')
PANEL_H=$(eips -i 2>/dev/null | grep 'yres:' | sed 's/.*yres:[^0-9]*\([0-9][0-9]*\).*/\1/')
[ -z "$PANEL_W" ] && PANEL_W=600
[ -z "$PANEL_H" ] && PANEL_H=800

# The frontlight buttons on the status page, as panel-pixel rectangles. These
# are the same numbers make_status_ref.py prints as BTN_SIZE/BTN_Y/BTN_LX/BTN_RX
# and draws into the frame; 0 means the frame carries no buttons on this panel and
# the whole page is the return-to-clock target. LV_ROW 0 means the frame shows no
# level readout, so a step needs no repaint at all.
case "$PANEL_W" in
758)  BTN_SIZE=88;  BTN_Y=857; BTN_LX=76;  BTN_RX=300
      LV_COL=0;  LV_ROW=0;  LV_X=0;   LV_Y=0 ;;
1072) BTN_SIZE=104; BTN_Y=1265; BTN_LX=76;  BTN_RX=329
      LV_COL=14; LV_ROW=54; LV_X=208; LV_Y=1296 ;;
*)    BTN_SIZE=0;   BTN_Y=0;   BTN_LX=0;   BTN_RX=0
      LV_COL=0;    LV_ROW=0;   LV_X=0;   LV_Y=0 ;;
esac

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
echo 0 > "$SEQ"
rm -f "$SHOWN" "$LAUNCH"

x=0
y=0
down=0
seq=0
have_btn=0

# Scale a raw axis to panel pixels. Devices that already report pixels pass
# through unchanged.
to_px() {
	v=$1
	span=$2
	if [ "$RAW_MAX" -gt 0 ]; then
		echo $(( v * span / RAW_MAX ))
	elif [ "$v" -gt "$span" ]; then
		# A driver with no table entry, reporting raw units. 4095 is the common
		# maximum, and the result only has to be right to a third of the panel.
		echo $(( v * span / 4095 ))
	else
		echo "$v"
	fi
}

# Step the frontlight by one notch and redraw the page so the new level shows.
# Returns 0 when the tap was inside a button, 1 when it was not.
step_light() {
	px=$1
	py=$2
	[ "$BTN_SIZE" -gt 0 ] || return 1
	[ "$py" -ge "$BTN_Y" ] && [ "$py" -le $((BTN_Y + BTN_SIZE)) ] || return 1
	if [ "$px" -ge "$BTN_LX" ] && [ "$px" -le $((BTN_LX + BTN_SIZE)) ]; then
		step=-2
	elif [ "$px" -ge "$BTN_RX" ] && [ "$px" -le $((BTN_RX + BTN_SIZE)) ]; then
		step=2
	else
		return 1
	fi
	cur=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
	case "$cur" in ''|*[!0-9]*) return 0 ;; esac
	new=$((cur + step))
	[ "$new" -lt 0 ] && new=0
	[ "$new" -gt 24 ] && new=24
	lipc-set-prop com.lab126.powerd flIntensity "$new" >/dev/null 2>&1
	# Keep FL_INTENSITY in step, so the clock's top-strip toggle comes back to
	# the level the reader chose rather than the config default.
	FL_INTENSITY=$new
	# Repaint only the level, not the whole page. A full status.sh run takes
	# several seconds and blocks the reader inside the tap, so a second tap
	# arriving during the redraw was swallowed; two eips calls return at once.
	# A frame with no level readout (LV_ROW 0) needs no repaint: the frontlight
	# itself is the feedback.
	if [ "$LV_ROW" -gt 0 ]; then
		eips -d l=ff,w=110,h=32 -x "$LV_X" -y "$LV_Y"
		eips "$LV_COL" "$LV_ROW" "$new/24"
	fi
	return 0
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

	# Coordinates. Multi-touch drivers send ABS_MT_POSITION_X/Y; the older
	# single-touch ones send ABS_X/Y. Accept both.
	if [ "$type" = 3 ]; then
		case "$code" in
		53|0) x=$val ;;
		54|1) y=$val ;;
		esac
	fi

	# Press. There is no single signal across models: BTN_TOUCH on cyttsp,
	# ABS_MT_TRACKING_ID on zforce, BTN_TOOL_FINGER on some. Any of them arms
	# the state machine, and the `down` guard makes a second signal for the
	# same touch harmless.
	pressed=0
	released=0
	if [ "$type" = 1 ]; then
		case "$code" in
		330|325)   # BTN_TOUCH, BTN_TOOL_FINGER
			have_btn=1
			[ "$val" = 1 ] && pressed=1
			[ "$val" = 0 ] && released=1
			;;
		esac
	elif [ "$type" = 3 ]; then
		case "$code" in
		57)   # ABS_MT_TRACKING_ID: -1 is a lift, anything else is a contact
			have_btn=1
			[ "$val" = -1 ] && released=1
			[ "$val" -ge 0 ] && pressed=1
			;;
		24|58)   # ABS_PRESSURE, ABS_MT_PRESSURE
			# Only for drivers that send neither of the above. Some report 0
			# mid-touch, which would fake a release and break the hold.
			if [ "$have_btn" = 0 ]; then
				[ "$val" -gt 0 ] && pressed=1
				[ "$val" = 0 ] && released=1
			fi
			;;
		esac
	fi

	if [ "$pressed" = 1 ] && [ "$down" = 0 ]; then
		down=1
		# A new press invalidates the timer the previous one armed. Without
		# this, a tap's timer fires inside the next press, sees a finger down
		# and opens the status page for a tap; on the status page the same race
		# hands the screen to the framework.
		seq=$((seq + 1))
		echo "$seq" > "$SEQ"
		echo 1 > "$DOWN"
		rm -f "$SHOWN" "$LAUNCH" "$ARMED" "$POWERED"

		if [ -f "$NOTICE" ]; then
			# A notice owns the screen: no hold, no zones. The clock clears
			# the flag when the condition does.
			:
		elif [ "$(cat "$STATE" 2>/dev/null)" = status ]; then
			# On the status page a hold arms the power off: the panel flashes
			# at the threshold so the hold has feedback, and the release acts.
			# poweroff.sh stops the clock, draws the splash with the notice
			# and shuts down, because it has to stop the clock first and that
			# would kill this script.
			(
				sleep $LAUNCH_HOLD
				[ "$(cat "$DOWN" 2>/dev/null)" = 1 ] || exit 0
				[ "$(cat "$SEQ" 2>/dev/null)" = "$seq" ] || exit 0
				touch "$ARMED"
				eips -d l=00,w=$PANEL_W,h=$PANEL_H -x 0 -y 0
				sleep 1
				# A release has already started the power off; only put the
				# page back while the finger is still down.
				[ -f "$ARMED" ] && [ "$(cat "$DOWN" 2>/dev/null)" = 1 ] && sh "$STATUS"
			) &
			# Holding on past the menu hold hands the screen to the framework
			# instead, so the two actions share one press.
			(
				sleep $MENU_HOLD
				[ "$(cat "$DOWN" 2>/dev/null)" = 1 ] || exit 0
				[ "$(cat "$SEQ" 2>/dev/null)" = "$seq" ] || exit 0
				touch "$LAUNCH"
				setsid sh "$SETTINGS" >/dev/null 2>&1 &
			) &
		else
			# On the clock a hold opens the status page, while the finger is
			# still down.
			(
				sleep $LONG
				[ "$(cat "$DOWN" 2>/dev/null)" = 1 ] || exit 0
				[ "$(cat "$SEQ" 2>/dev/null)" = "$seq" ] || exit 0
				touch "$SHOWN"
				touch "$PAUSE"
				# The state flips before the draw, so a press while the page
				# is still rendering is treated as a press on the status page.
				echo status > "$STATE"
				sh "$STATUS"
			) &
			# Holding on past the status page hands the screen to the Kindle
			# menu. It is the maintenance action, so it sits deeper than the
			# status page and deeper than the power off.
			(
				sleep $MENU_HOLD
				[ "$(cat "$DOWN" 2>/dev/null)" = 1 ] || exit 0
				[ "$(cat "$SEQ" 2>/dev/null)" = "$seq" ] || exit 0
				touch "$LAUNCH"
				setsid sh "$SETTINGS" >/dev/null 2>&1 &
			) &
		fi
	elif [ "$released" = 1 ] && [ "$down" = 1 ]; then
		down=0
		echo 0 > "$DOWN"

		# A timer already acted on this press.
		[ -f "$SHOWN" ] && { rm -f "$SHOWN"; continue; }
		[ -f "$LAUNCH" ] && { rm -f "$LAUNCH"; exit 0; }
		# The hold reached the power-off threshold, so the release acts.
		if [ -f "$ARMED" ]; then
			rm -f "$ARMED"
			touch "$POWERED"
			setsid sh "$POWEROFF" >/dev/null 2>&1 &
			exit 0
		fi

		if [ "$(cat "$STATE" 2>/dev/null)" = status ]; then
			# The frontlight buttons get first refusal: a tap inside one steps
			# the light and redraws the page, so the new level is the feedback.
			px=$(to_px "$x" "$PANEL_W")
			py=$(to_px "$y" "$PANEL_H")
			if step_light "$px" "$py"; then
				continue
			fi
			# Anywhere else returns to the clock. The page appearing is the
			# feedback, so there is no flash to wait for.
			rm -f "$PAUSE"
			# A notice owns the screen; the clock redraws it on the next tick.
			[ -f "$NOTICE" ] || sh "$TIMELIT"
			echo clock > "$STATE"
		elif [ ! -f "$NOTICE" ]; then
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
