#!/bin/sh
# Kindle literary clock: draw the page for the current minute.
#
# Called once a minute by clock.sh, and on demand by touch.sh:
#
#     timelit.sh          the normal tick
#     timelit.sh next     the next quote for this minute
#     timelit.sh prev     the previous quote for this minute
#
# Two things here are worth knowing about:
#
#   * The timezone comes from a real tzfile, not a fixed offset. That is what
#     makes daylight saving work without touching anything twice a year.
#   * Every Nth page is drawn with a full e-ink waveform. A partial update
#     leaves a faint copy of the previous page behind, and after a few hundred
#     pages the screen looks dirty. The full update flashes the panel and
#     clears it.

MODE=$1

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${TZFILE:=/mnt/us/timelit/tz/America_Denver}"
: "${REFRESH_EVERY:=5}"

IMAGES=/mnt/us/timelit/images/metadata
MINUTES=/mnt/us/timelit/minutes
COUNTER=/mnt/us/timelit/pagecount
STATE=/mnt/us/timelit/clockisticking
INDEX=/mnt/us/timelit/pageindex
LASTMINS=/mnt/us/timelit/lastminute

# The minute of the day and the day of the year, in the configured zone. One
# call, because each fork costs about 15 ms on this CPU.
now=$(TZ="$TZFILE" date +%H%M:%j)
MinuteOTheDay=${now%%:*}
day=${now#*:}

# One count per drawn page. It drives both the rotation through the quotes for
# a minute and the periodic full refresh.
read -r count < "$COUNTER" 2>/dev/null
case "$count" in
	''|*[!0-9]*) count=0 ;;
esac
count=$((count + 1))
echo "$count" > "$COUNTER"

# Collect the pages for this minute. Some minutes have dozens of quotes.
#
# The index holds every path for a minute on one line, so this is a single read
# with no fork. Listing the hour directory instead costs 160-400 ms on this CPU,
# once a minute, and it was the largest cost in a tick.
HH=${MinuteOTheDay%??}
LIST=""
[ -f "$MINUTES/$MinuteOTheDay" ] && read -r LIST < "$MINUTES/$MinuteOTheDay"
if [ -z "$LIST" ]; then
	# No index, or an index older than the image set.
	LIST=$(ls "$IMAGES/$HH"/quote_${MinuteOTheDay}_*.png 2>/dev/null)
fi
if [ -z "$LIST" ]; then
	# A flat set from an older build has no hour directories.
	LIST=$(find "$IMAGES" -name "quote_${MinuteOTheDay}_*.png" 2>/dev/null | sort)
fi

# Word splitting is safe here: the names are quote_HHMM_N_credits.png.
set -- $LIST
lines=$#

if [ "$lines" -eq 0 ]; then
	# No quote for this minute. Leave the last page up rather than blanking
	# the screen; the clock catches up on the next minute that has one.
	echo "no page for $MinuteOTheDay"
	exit 0
fi

# Rotate instead of picking at random, so every quote for a minute gets its turn
# before any repeats. The phase includes the day of the year: the page counter
# alone advances 1440 a day, and 1440 is divisible by 2, 3, 4, 5, 6, 8, 9, 10
# and 12, so without the day the same quote would come up every day at the same
# minute. Adding the day moves the index on by one each day.
while :; do
	case "$day" in
	0?*) day=${day#0} ;;
	*) break ;;
	esac
done
[ -z "$day" ] && day=0
idx=$(( (count + day) % lines + 1 ))

# A tap steps through the quotes for the current minute. The index is kept in a
# file so the next tap continues from where the last one left off.
case "$MODE" in
	next|prev)
		idx=$(cat "$INDEX" 2>/dev/null)
		case "$idx" in
			''|*[!0-9]*) idx=1 ;;
		esac
		if [ "$MODE" = "next" ]; then
			idx=$((idx + 1))
		else
			idx=$((idx - 1))
		fi
		if [ "$idx" -gt "$lines" ]; then idx=1; fi
		if [ "$idx" -lt 1 ]; then idx=$lines; fi
		;;
esac
echo "$idx" > "$INDEX"

eval "ThisMinuteImage=\${$idx}"

echo "$ThisMinuteImage" > "$STATE"

# A new minute is a completely different page, so it gets a full waveform. A
# partial update would leave the previous quote showing through it. Stepping
# through several quotes for the same minute stays partial, because the page is
# nearly the same and the flash would be annoying.
lastmin=$(cat "$LASTMINS" 2>/dev/null)
if [ $((count % REFRESH_EVERY)) -eq 0 ] || [ "$lastmin" != "$MinuteOTheDay" ]; then
	# Full waveform: the panel flashes and the ghosting is gone.
	eips -g "$ThisMinuteImage" -f
else
	# Partial update: clear to white, then draw. No flash.
	eips -c
	eips -g "$ThisMinuteImage"
fi
echo "$MinuteOTheDay" > "$LASTMINS"
