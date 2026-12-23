#!/bin/sh
# Render a personalised splash for one panel.
#
# The repo ships a generic splash in images/<panel>/splash.png. This script makes
# the personal one from the same generator, so an install can carry the owner's
# line and names without a personal image ever being committed.
#
#   ./make-gift-splash.sh -w 1072 -h 1448 -o splash.png \
#       -l "As you wish." -n "KEANON, CHRISTY," -N "KAYLEIGH & CONNOR" \
#       -f "Have fun storming the castle."
#
# Only -w, -h and -o are required. Anything left out falls back to the generic
# text, which is what a stock install ships:
#
#   title    LITERARY CLOCK
#   line     Every minute, a line from a book.
#   names    (none)
#   footer   (none)
#
# The title is an option too, for anyone who wants a different header.
#
# Requires python3 with Pillow, which the page generator needs anyway.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)

W=758; H=1024; OUT=; TITLE="LITERARY CLOCK"; LINE="Every minute, a line from a book."
NAMES=; NAMES2=; FOOTER=; ORNAMENT=clock

while getopts "w:h:o:t:l:n:N:f:r:" opt; do
	case "$opt" in
	w) W=$OPTARG ;;
	h) H=$OPTARG ;;
	o) OUT=$OPTARG ;;
	t) TITLE=$OPTARG ;;
	l) LINE=$OPTARG ;;
	n) NAMES=$OPTARG ;;
	N) NAMES2=$OPTARG ;;
	f) FOOTER=$OPTARG ;;
	r) ORNAMENT=$OPTARG ;;
	*) echo "usage: $0 -w W -h H -o out.png [-t title] [-l line] [-n names] [-N names2] [-f footer] [-r clock|hallows|none]" >&2; exit 2 ;;
	esac
done

[ -n "$OUT" ] || { echo "need -o out.png" >&2; exit 2; }

set -- "$W" "$H" "$OUT" --title "$TITLE" --line "$LINE" --ornament "$ORNAMENT"
[ -n "$NAMES" ]  && set -- "$@" --names "$NAMES"
[ -n "$NAMES2" ] && set -- "$@" --names2 "$NAMES2"
[ -n "$FOOTER" ] && set -- "$@" --footer "$FOOTER"

exec python3 "$HERE/make_splash.py" "$@"
