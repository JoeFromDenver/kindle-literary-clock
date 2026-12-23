#!/bin/sh
# Literary Clock: status page.
#
# The frame is a rendered PNG, because the device has no font renderer beyond
# `eips` and its 16x24 bitmap would look nothing like the clock and the splash.
# This script draws the frame, fills the two gauges, and writes the four live
# values on the grid positions the frame was built around:
#
#     row  2   ornament            row 17   Wi-Fi
#     row  5   STATUS              row 19   IP
#     row  7   rule                row 21   Uptime
#     row  9   SIGNAL / BATTERY    row 23   rule
#     rows 10-12  gauge band       row 25   CONTROLS
#     row 13   values              rows 27, 29, 31  hints
#     row 15   rule                row 35   BACKLIGHT, buttons on row 37
#
# The frontlight level is written between the two buttons on the frame, on row
# 39 before the offset; the buttons themselves are drawn by the frame and
# hit-tested by touch.sh, which carries the same rectangle from make_status.py.
#
# `eips` puts the top of a glyph at row*cell_h and the baseline at row*cell_h+10,
# which is where the frame's serif labels sit, so the two line up. The block is
# 33 rows tall and the frame centres it by measuring its ink, so OFF is a
# per-panel constant: 5 on 758x1024, 4 on 600x800. make_status.py prints the
# whole block of constants; paste it here when the frame changes.
#
# The two hero values are centred on the gauge above them, and the two ledger
# values are right-aligned to the 85% column. Both are computed from the value's
# length, so the frame only leaves the space empty.
#
# The gauges are the frame's light grey shapes with one black fill each: the
# signal meter fills from the left, one bar per band, and the battery fills from
# the left by percentage. A gauge is a static shape with a dynamic fill, which
# is what an e-ink panel is good at.
#
# Everything here works with the framework stopped. The association is read from
# wpa_cli, which is what wifid drives; iwconfig is the fallback.
#
# Called by touch.sh, which owns the touchscreen and handles the taps.

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${STATUS_FRAME:=/mnt/us/timelit/status.png}"

PANEL_W=$(eips -i 2>/dev/null | grep 'xres:' | sed 's/.*xres:[^0-9]*\([0-9][0-9]*\).*/\1/')
PANEL_H=$(eips -i 2>/dev/null | grep 'yres:' | sed 's/.*yres:[^0-9]*\([0-9][0-9]*\).*/\1/')
[ -z "$PANEL_W" ] && PANEL_W=600
[ -z "$PANEL_H" ] && PANEL_H=800

# The eips cell is not the same on every model: 12x20 on a 600x800 panel and
# 16x24 on a 758x1024 one. Measure a new device with `eips 3 10 Hg` and read the
# ink, then add it here and pass the same numbers to make_status.py.
#
# OFF, the gauge band and the gauge geometry come from make_status.py, which
# prints them as shell assignments. They are derived from the cell, so a new
# panel needs a row here and nothing else.
case "$PANEL_W" in
758) CELL_W=16; CELL_H=24; OFF=0
     BAR_W=20; BAR_PITCH=30; BAR_H0=12; BAR_STEP=9; BAR_BOT=298; BAR_X0=176
     BAT_X=457; BAT_Y=257; BAT_IN_X=460; BAT_IN_Y=260; BAT_IN_W=94; BAT_IN_H=35
     CX1=246; CX2=511; BTN_SIZE=140 ;;
# Paperwhite 4 (5.17.1), 1072x1448. The cell is the same 16x24 as the 758x1024
# panel, measured with three H glyphs on a clean screen; the geometry comes from
# make_status.py --cell 16x24.
1072) CELL_W=16; CELL_H=24; OFF=9
     BAR_W=20; BAR_PITCH=30; BAR_H0=12; BAR_STEP=9; BAR_BOT=514; BAR_X0=278
     BAT_X=669; BAT_Y=473; BAT_IN_X=672; BAT_IN_Y=476; BAT_IN_W=94; BAT_IN_H=35
     CX1=348; CX2=723; BTN_SIZE=140 ;;
*)   CELL_W=12; CELL_H=20; OFF=4
     BAR_W=15; BAR_PITCH=22; BAR_H0=10; BAR_STEP=7; BAR_BOT=330; BAR_X0=144
     BAT_X=365; BAT_Y=295; BAT_IN_X=367; BAT_IN_Y=297; BAT_IN_W=71; BAT_IN_H=31
     CX1=195; CX2=405; BTN_SIZE=0 ;;
esac

# The ledger column: right edge at 85% of the panel, and a value may not start
# left of 32%, or it would run into its label.
RIGHT=$(( PANEL_W * 85 / 100 / CELL_W ))
MAXLEN=$(( RIGHT - PANEL_W * 32 / 100 / CELL_W ))

wpa=$(wpa_cli -i wlan0 status 2>/dev/null)
ssid=$(echo "$wpa" | sed -n 's/^ssid=//p')
bssid=$(echo "$wpa" | sed -n 's/^bssid=//p')

if [ -z "$ssid" ]; then
	ssid=$(iwconfig wlan0 2>/dev/null | sed -n 's/.*ESSID:"\([^"]*\)".*/\1/p')
fi
[ -z "$ssid" ] && ssid="not connected"

# The address the clock answers on, so it can be found on the network without
# a shell. Read from the interface, not from the controller.
ip=$(ifconfig wlan0 2>/dev/null | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p' | head -1)
[ -z "$ip" ] && ip="--"

sig=$(wpa_cli -i wlan0 scan_results 2>/dev/null | awk -v b="$bssid" '$1 == b { print $3; exit }')
# wpa_cli can hand back something that is not a number; test before comparing,
# or the arithmetic below errors and the page draws half-filled.
case "$sig" in
''|*[!0-9-]*) sig="" ;;
esac
if [ -n "$sig" ]; then
	[ "$sig" -gt 127 ] && sig=$((sig - 256))
	dbm=$sig
	sig="$sig dBm"
else
	sig=$(iwconfig wlan0 2>/dev/null | sed -n 's/.*Signal level=\([-0-9]*\).*/\1/p')
	if [ -n "$sig" ]; then
		dbm=$sig
		sig="$sig dBm"
	else
		dbm=""
		sig="--"
	fi
fi

bat=$(lipc-get-prop com.lab126.powerd battLevel 2>/dev/null)
[ -z "$bat" ] && bat="--"
# The gauge needs the number on its own; the text gets the unit and the state.
batpct=$bat
case "$batpct" in
''|*[!0-9]*) batpct="" ;;
esac
chg=$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)
# eips formats its argument, so a literal % truncates the line. Spell it out.
[ "$chg" = "1" ] && bat="$bat pct charging" || bat="$bat pct"

up=$(cut -d. -f1 /proc/uptime 2>/dev/null)
[ -z "$up" ] && up=0
days=$((up / 86400))
hours=$(((up % 86400) / 3600))

# The frame, with a full refresh so the previous page does not ghost through.
if [ -f "$STATUS_FRAME" ]; then
	eips -f -g "$STATUS_FRAME"
else
	eips -c
fi

# A value wider than the column is trimmed with a trailing ".." so it cannot run
# into its label; the column is right-aligned, so the trim happens at the left.
fit() {
	v=$1
	[ ${#v} -le "$MAXLEN" ] && { echo "$v"; return; }
	echo "$(echo "$v" | cut -c1-$((MAXLEN - 2))).."
}

# put <row> <value>: right-aligned to the 85% column. A leading space keeps eips
# from reading "-48 dBm" as an option, and it is counted in the length, so the
# ink still ends on the same edge.
put() {
	v=$(fit "$2")
	case "$v" in
	-*) v=" $v" ;;
	esac
	eips $(( RIGHT - ${#v} )) $(( $1 + OFF )) "$v"
}

# putc <row> <centre px> <value>: centred on a gauge centre. The leading space
# is counted in the length, so the ink stays centred.
putc() {
	v=$(fit "$3")
	case "$v" in
	-*) v=" $v" ;;
	esac
	eips $(( ($2 - ${#v} * CELL_W / 2) / CELL_W )) $(( $1 + OFF )) "$v"
}

# bars <dbm>: fill the signal meter from the left, one bar per band. No reading
# leaves the meter empty rather than guessing.
bars() {
	n=0
	case "$1" in
	''|*[!0-9-]*) n=0 ;;
	*)
		if [ "$1" -ge -55 ]; then n=5
		elif [ "$1" -ge -65 ]; then n=4
		elif [ "$1" -ge -75 ]; then n=3
		elif [ "$1" -ge -85 ]; then n=2
		else n=1
		fi ;;
	esac
	i=0
	while [ $i -lt $n ]; do
		h=$(( BAR_H0 + i * BAR_STEP ))
		eips -d l=00,w=$BAR_W,h=$h -x $(( BAR_X0 + i * BAR_PITCH )) -y $(( BAR_BOT - h ))
		i=$((i + 1))
	done
}

# cell <pct>: fill the battery from the left. The outline is the scale, so an
# unknown level leaves it empty.
cell() {
	case "$1" in
	''|*[!0-9]*) return ;;
	esac
	p=$1
	[ "$p" -gt 100 ] && p=100
	w=$(( BAT_IN_W * p / 100 ))
	[ "$w" -gt 0 ] && eips -d l=00,w=$w,h=$BAT_IN_H -x $BAT_IN_X -y $BAT_IN_Y
}

bars "$dbm"
cell "$batpct"

putc 13 "$CX1" "$sig"
putc 13 "$CX2" "$bat"
put 17 "$ssid"
put 19 "$ip"
put 21 "${days}d ${hours}h"

# The frontlight level, between the two buttons the frame drew. Only on a panel
# whose frame carries them (BTN_SIZE is 0 on the 600x800 page).
if [ "$BTN_SIZE" -gt 0 ]; then
	fl=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
	case "$fl" in
	''|*[!0-9]*) fl="" ;;
	esac
	[ -n "$fl" ] && putc 39 "$(( PANEL_W / 2 ))" "$fl/24"
fi
