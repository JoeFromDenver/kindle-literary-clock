#!/bin/sh
# Build the per-minute index the clock reads instead of listing a directory.
#
# `ls` on an hour directory costs 160-400 ms on a 2011 CPU, once a minute, and
# it was the largest single cost in a tick. The index turns that into one read
# of a small file: minutes/1035 holds every path for 10:35 on a single line, so
# the reader gets them all with one `read` and no fork.
#
# Rebuild it whenever the image set changes.
#
#   make_index.sh [images-dir] [index-dir]
#
# The grouping is done in the shell, not in awk, because busybox awk does not
# release the files it redirects to: it hits the 1024 descriptor limit and
# silently indexes only about a thousand minutes.

IMAGES=${1:-/mnt/us/timelit/images/metadata}
OUT=${2:-/mnt/us/timelit/minutes}

[ -d "$IMAGES" ] || { echo "no image set at $IMAGES" >&2; exit 1; }

rm -rf "$OUT"
mkdir -p "$OUT"

TMP=/tmp/index.$$
trap 'rm -f "$TMP"' EXIT

# One "minute<TAB>path" line per page, sorted so a minute's pages are adjacent.
# find, not a glob: 30,000 paths expanded by the shell overflow the argument
# list on this device.
find "$IMAGES" -name '*.png' 2>/dev/null | sort | awk '
{
	b = $0
	sub(/.*\//, "", b)
	sub(/^quote_/, "", b)
	split(b, a, "_")
	print a[1] "\t" $0
}' > "$TMP"

# Read from the file, not a pipe: a piped while runs in a subshell and the
# accumulator would be lost with it.
TAB=$(printf '\t')
prev=""
line=""
while IFS="$TAB" read -r m p; do
	if [ "$m" != "$prev" ]; then
		[ -n "$prev" ] && echo "$line" > "$OUT/$prev"
		prev=$m
		line=$p
	else
		line="$line $p"
	fi
done < "$TMP"
[ -n "$prev" ] && echo "$line" > "$OUT/$prev"

n=$(ls "$OUT" | wc -l)
echo "indexed $n minutes into $OUT"
