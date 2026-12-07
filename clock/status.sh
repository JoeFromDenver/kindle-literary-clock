#!/bin/sh
# Kindle clock: status page.
#
# Draws Wi-Fi, address, battery and uptime over the clock, with a labelled zone
# at the top and the bottom. touch.sh flashes the zone that was tapped before it
# acts, so a tap has visible feedback on a panel that cannot animate.
#
# Everything here works with the framework stopped. The association is read from
# wpa_cli, which is what wifid drives; iwconfig is the fallback for a device
# where wpa_cli is missing. scan_results reports the signal as an unsigned byte,
# so it is converted to dBm.
#
# Rows are written for an 800 px panel and scaled, so the same layout works on
# the Paperwhite's 1024 px screen.
#
# Called by touch.sh, which owns the touchscreen and handles the taps.

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"

PANEL_H=$(eips -i 2>/dev/null | grep 'yres:' | sed 's/.*yres:[^0-9]*\([0-9][0-9]*\).*/\1/')
[ -z "$PANEL_H" ] && PANEL_H=800

# Row n of the 800 px reference layout, in this panel's character rows.
r() {
	echo $(( $1 * PANEL_H / 800 ))
}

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

# eips takes column then row, in character cells of 12x20.
eips -c
sleep 1

eips 3 $(r 1)  "TAP HERE FOR THE CLOCK"
eips 3 $(r 3)  "============================================"

eips 3 $(r 7)  "KINDLE CLOCK"
eips 3 $(r 9)  "============================================"

eips 3 $(r 13)  "Wi-Fi"
eips 20 $(r 13) "$ssid"
eips 3 $(r 16)  "Signal"
# A leading space keeps eips from reading "-48 dBm" as an option; starting one
# column early keeps the value aligned with the others.
eips 19 $(r 16) " $sig"
eips 3 $(r 19)  "Address"
eips 20 $(r 19) "$ip"
eips 3 $(r 22)  "Battery"
eips 20 $(r 22) "$bat"
eips 3 $(r 25)  "Uptime"
eips 20 $(r 25) "${days}d ${hours}h"

eips 3 $(r 29)  "============================================"
eips 3 $(r 31)  "TAP HERE FOR KINDLE SETTINGS"
