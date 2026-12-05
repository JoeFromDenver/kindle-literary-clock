#!/bin/sh
# Kindle literary clock: draw the page for the current minute.
#
# Called once a minute by clock.sh. Works out the minute in the configured
# timezone, picks a page for it, and draws it with eips.
#
# Two things here are worth knowing about:
#
#   * The timezone comes from a real tzfile, not a fixed offset. That is what
#     makes daylight saving work without touching anything twice a year.
#   * Every Nth page is drawn with a full e-ink waveform. A partial update
#     leaves a faint copy of the previous page behind, and after a few hundred
#     pages the screen looks dirty. The full update flashes the panel and
#     clears it.

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${TZFILE:=/mnt/us/timelit/tz/America_Denver}"
: "${REFRESH_EVERY:=5}"

IMAGES=/mnt/us/timelit/images/metadata
COUNTER=/mnt/us/timelit/pagecount
STATE=/mnt/us/timelit/clockisticking

# The minute of the day, in the configured zone.
MinuteOTheDay="$(TZ="$TZFILE" date +%H%M)"

# One count per drawn page. It drives both the rotation through the quotes for
# a minute and the periodic full refresh.
count=$(cat "$COUNTER" 2>/dev/null)
case "$count" in
	''|*[!0-9]*) count=0 ;;
esac
count=$((count + 1))
echo "$count" > "$COUNTER"

# Collect the pages for this minute. Some minutes have dozens of quotes.
LIST=$(find "$IMAGES" -name "quote_${MinuteOTheDay}_*.png" 2>/dev/null | sort)
lines=$(printf '%s\n' "$LIST" | grep -c .)

if [ "$lines" -eq 0 ]; then
	# No quote for this minute. Leave the last page up rather than blanking
	# the screen; the clock catches up on the next minute that has one.
	echo "no page for $MinuteOTheDay"
	exit 0
fi

# Rotate instead of picking at random. Every quote for a minute gets its turn,
# and the choice needs no python, no /dev/urandom and no clock.
idx=$(( count % lines + 1 ))
ThisMinuteImage=$(printf '%s\n' "$LIST" | sed -n "${idx}p")

echo "$ThisMinuteImage" > "$STATE"

if [ $((count % REFRESH_EVERY)) -eq 0 ]; then
	# Full waveform: the panel flashes and the ghosting is gone.
	eips -g "$ThisMinuteImage" -f
else
	# Partial update: clear to white, then draw. No flash.
	eips -c
	eips -g "$ThisMinuteImage"
fi
