#!/bin/sh
# Kindle clock: status page.
#
# The frame is a rendered PNG, because the device has no font renderer beyond
# `eips` and its 12x20 bitmap would look nothing like the clock and the splash.
# This script draws the frame and then writes the five live values on the grid
# positions the frame was built around:
#
#     row 13   Wi-Fi      row 19   Address    row 25   Uptime
#     row 16   Signal     row 22   Battery
#
# `eips` puts the top of a glyph at row*20 and the baseline at row*20+10, which
# is where the frame's serif labels sit, so the two line up. A taller panel is
# centred, so the rows shift by (rows - 37) / 2.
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
case "$PANEL_W" in
758) CELL_W=16; CELL_H=24 ;;
*)   CELL_W=12; CELL_H=20 ;;
esac

ROWS=$((PANEL_H / CELL_H))
OFF=$(( (ROWS - 37) / 2 ))
COL=$(( PANEL_W * 44 / 100 / CELL_W ))

wpa=$(wpa_cli -i wlan0 status 2>/dev/null)
ssid=$(echo "$wpa" | sed -n 's/^ssid=//p')
ip=$(echo "$wpa" | sed -n 's/^ip_address=//p')
bssid=$(echo "$wpa" | sed -n 's/^bssid=//p')

if [ -z "$ssid" ]; then
	ssid=$(iwconfig wlan0 2>/dev/null | sed -n 's/.*ESSID:"\([^"]*\)".*/\1/p')
	ip=$(ifconfig wlan0 2>/dev/null | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p')
fi
[ -z "$ssid" ] && ssid="not connected"
[ -z "$ip" ] && ip="no address"

sig=$(wpa_cli -i wlan0 scan_results 2>/dev/null | awk -v b="$bssid" '$1 == b { print $3; exit }')
# wpa_cli can hand back something that is not a number; test before comparing,
# or the arithmetic below errors and the page draws half-filled.
case "$sig" in
''|*[!0-9-]*) sig="" ;;
esac
if [ -n "$sig" ]; then
	[ "$sig" -gt 127 ] && sig=$((sig - 256))
	sig="$sig dBm"
else
	sig=$(iwconfig wlan0 2>/dev/null | sed -n 's/.*Signal level=\([-0-9]*\).*/\1/p')
	[ -n "$sig" ] && sig="$sig dBm" || sig="--"
fi

bat=$(lipc-get-prop com.lab126.powerd battLevel 2>/dev/null)
[ -z "$bat" ] && bat="--"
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

# Values. A leading space keeps eips from reading "-48 dBm" as an option, and
# starting one column early keeps the value aligned with the others.
eips "$COL" $((13 + OFF)) "$ssid"
eips $((COL - 1)) $((16 + OFF)) " $sig"
eips "$COL" $((19 + OFF)) "$ip"
eips "$COL" $((22 + OFF)) "$bat"
eips "$COL" $((25 + OFF)) "${days}d ${hours}h"
