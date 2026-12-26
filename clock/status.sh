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
: "${STATUS_FRAME:=/mnt/us/timelit/status-frame.png}"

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
# --- drawing ---------------------------------------------------------------
# The frame is the new status page: Gelasio labels, hairlines between rows, one
# heavier rule to close the block, the three gestures right-aligned, and the
# frontlight buttons at the left margin. Everything the device cannot render is
# in the frame; the five values and the level are the only live ink.
#
# The frame was built on the 16x24 cell grid, so a value's baseline sits at
# 10 + 24k and the rows are 8, 12, 16, 20 and 24. The value column is
# right-aligned to 992 px, which is the frame's 76 px margin.
if [ -f "$STATUS_FRAME" ]; then
	eips -f -g "$STATUS_FRAME"
else
	eips -c
fi

RIGHT=$(( (PANEL_W - 76) / CELL_W ))     # 992 px on the 1072 panel
MAXLEN=$(( RIGHT - 26 ))                 # never run back into the label column

# fit <value>: trim a value too wide for the column, at the left, with two dots.
fit() {
	v=$1
	[ ${#v} -le "$MAXLEN" ] && { echo "$v"; return; }
	echo "$(echo "$v" | cut -c1-$((MAXLEN - 2))).."
}

# put <row> <value>: right-aligned to the value column. A leading space keeps
# eips from reading "-48 dBm" as an option, and is counted so the ink still ends
# on the same edge.
put() {
	v=$(fit "$2")
	case "$v" in
	-*) v=" $v" ;;
	esac
	eips $(( RIGHT - ${#v} )) "$1" "$v"
}

# putc <row> <centre px> <value>: centred on a pixel column, for the level.
putc() {
	v=$(fit "$3")
	case "$v" in
	-*) v=" $v" ;;
	esac
	eips $(( ($2 - ${#v} * CELL_W / 2) / CELL_W )) "$1" "$v"
}

# The two frontlight glyphs, drawn as rectangles rather than bitmap text: the
# eips hyphen sat low and thin while the plus was a proper cross, so the pair did
# not match. Buttons are 104 px at x 76 and 200, centred on y 1304.
glyphs() {
	eips -d l=00,w=44,h=4 -x 106 -y 1302
	eips -d l=00,w=44,h=4 -x 230 -y 1302
	eips -d l=00,w=4,h=44 -x 250 -y 1282
}

put 8  "$sig"
put 12 "$bat"
put 16 "$ssid"
put 20 "$ip"
put 24 "${days}d ${hours}h"

# The frontlight level sits to the right of the two buttons the frame draws.
if [ "$PANEL_W" = "1072" ]; then
	fl=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
	case "$fl" in
	''|*[!0-9]*) fl="" ;;
	esac
	[ -n "$fl" ] && putc 54 256 "$fl/24"
fi
