#!/bin/sh
# Literary Clock installer.
#
# Run this ON the Kindle, over SSH, from the folder you copied to the drive:
#
#     sh /mnt/us/kindle-clock/install.sh
#
# It is safe to run twice. Anything it replaces is backed up first, with a
# timestamp, next to the original.

set -e

# --no-pages installs the scripts and the boot job but leaves the page set
# alone. The app uses it when it streams the pages itself.
PAGES=1
case "${1:-}" in
	--no-pages) PAGES=0 ;;
esac

SRC=$(cd "$(dirname "$0")" && pwd)
STAMP=$(date +%Y%m%d-%H%M%S)
CONF=/mnt/us/timelit/clock.conf

say()  { echo "== $*"; }
warn() { echo "!! $*" >&2; }
die()  { echo "!! $*" >&2; exit 1; }

# Set KEY=VALUE in clock.conf, replacing the line if it is already there.
set_conf() {
	key=$1
	val=$2
	if grep -q "^${key}=" "$CONF" 2>/dev/null; then
		sed "s|^${key}=.*|${key}=${val}|" "$CONF" > "$CONF.tmp" && mv "$CONF.tmp" "$CONF"
	else
		echo "${key}=${val}" >> "$CONF"
	fi
}

get_conf() {
	grep "^${1}=" "$CONF" 2>/dev/null | head -1 | cut -d= -f2-
}

# --- sanity ---------------------------------------------------------------
[ -d /mnt/us ] || die "no /mnt/us: this does not look like a Kindle"
{ [ -x /usr/sbin/eips ] || [ -x /sbin/eips ]; } || die "no eips: this does not look like a Kindle"
[ -d "$SRC/clock" ] || die "clock/ is missing next to install.sh"
[ -d "$SRC/images" ] || die "images/ is missing next to install.sh (see README step 2)"

say "installing from $SRC"

# --- 1. the clock ---------------------------------------------------------
say "installing the clock"
mkdir -p /mnt/us/timelit/tz /mnt/us/timelit/images/metadata
for f in timelit.sh clock.sh touch.py touch.sh status.sh settings.sh litclock-run.sh make_index.sh poweroff.sh; do
	if [ -f "/mnt/us/timelit/$f" ]; then
		cp "/mnt/us/timelit/$f" "/mnt/us/timelit/$f.bak-$STAMP"
	fi
	cp "$SRC/clock/$f" "/mnt/us/timelit/$f"
	chmod 755 "/mnt/us/timelit/$f"
done
if [ -f "$CONF" ]; then
	say "keeping your existing clock.conf"
else
	cp "$SRC/clock/clock.conf" "$CONF"
fi
chmod 644 "$CONF"

# Every zone file we ship, so the timezone can be changed later by editing
# clock.conf alone.
cp -R "$SRC/clock/tz/." /mnt/us/timelit/tz/

# The splash the clock draws while a page renders, and on the way back from
# Kindle mode. It is per panel, so it comes from the image set. A personal splash
# (make_splash.py with --names, then copied here) is kept: the shipped one is the
# stock text, and overwriting a named splash on every upgrade would quietly undo
# it. Delete the device's splash.png first to take the stock one back.
if [ -f "$SRC/images/$PANEL/splash.png" ]; then
	if [ -f /mnt/us/timelit/splash.png ] && ! cmp -s "$SRC/images/$PANEL/splash.png" /mnt/us/timelit/splash.png; then
		say "keeping the personal splash already on the device"
	else
		cp "$SRC/images/$PANEL/splash.png" /mnt/us/timelit/splash.png
	fi
fi

# The starting page: the splash with the STARTING line composed into the foot.
# It is shipped as one image rather than drawn as a band over the splash,
# because the band is 253 px tall and eips puts it at the top left, where its
# headline lands on the splash's title. Kept when it does not match the shipped
# one, for the same reason as the splash: the pair is personal together.
if [ -f "$SRC/images/$PANEL/starting-page.png" ]; then
	if [ -f /mnt/us/timelit/starting-page.png ] && ! cmp -s "$SRC/images/$PANEL/starting-page.png" /mnt/us/timelit/starting-page.png; then
		say "keeping the personal starting page already on the device"
	else
		cp "$SRC/images/$PANEL/starting-page.png" /mnt/us/timelit/starting-page.png
	fi
fi

# The status page frame. status.sh writes the live values onto it.
if [ -f "$SRC/images/$PANEL/status.png" ]; then
	cp "$SRC/images/$PANEL/status.png" /mnt/us/timelit/status.png
fi

# The notice bands. Each is the top strip of the panel, drawn over the splash
# when the battery is about to die, the time has not been confirmed, the device
# is being powered off, the clock is starting, or the user partition did not
# mount at boot.
for n in lowbatt staletime poweroff starting nomount; do
	if [ -f "$SRC/images/$PANEL/$n.png" ]; then
		cp "$SRC/images/$PANEL/$n.png" "/mnt/us/timelit/$n.png"
	fi
done

# The age of the last confirmed time drives the stale-time notice. At install
# the time is as good as it gets, so start the clock from here rather than
# showing the notice on the first boot.
[ -f /mnt/us/timelit/lastsync ] || date +%s > /mnt/us/timelit/lastsync

# The splash is also the sleep and shutdown screen, so a Kindle that runs out of
# battery shows it instead of the last clock page.
#
# Three surfaces: the low-level critical battery screen that `f_display critbatt`
# draws, the blanket shutdown module (critbatt, reboot, shipping, cust_service),
# and the blanket screensaver module. The blanket images are per panel and named
# bg_<size>_*, so the globs cover both models.
if [ -f /mnt/us/timelit/splash.png ]; then
	say "installing the splash as the sleep and shutdown screen"
	mkdir -p /var/local/eink/images
	cp /mnt/us/timelit/splash.png /var/local/eink/images/critbatt.png \
		|| warn "could not replace the critical battery image"
	mntroot rw >/dev/null 2>&1 || true
	for f in /usr/share/blanket/shutdown/bg_*_critbatt.png \
	         /usr/share/blanket/shutdown/bg_*_reboot.png \
	         /usr/share/blanket/shutdown/bg_*_shipping.png \
	         /usr/share/blanket/shutdown/bg_*_cust_service.png \
	         /usr/share/blanket/screensaver/bg_*_ss*.png; do
		# A firmware with none of these names must not abort the install.
		{ [ -f "$f" ] && cp /mnt/us/timelit/splash.png "$f" ; } || true
	done
	mntroot ro >/dev/null 2>&1 || true
fi

# The way back from Kindle mode. A .sh in documents is indexed as a book and
# runs as root when tapped, which is how the clock gets the screen back without
# a reboot. That needs SH_Integration, which the universal hotfix installs; a
# device without it (the Paperwhite 1 here) gets a KUAL extension instead.
mkdir -p /mnt/us/documents
cp "$SRC/clock/litclock.sh" "/mnt/us/documents/Lit Clock.sh"
chmod 755 "/mnt/us/documents/Lit Clock.sh"

if [ -d /mnt/us/extensions ]; then
	mkdir -p /mnt/us/extensions/litclock
	cp "$SRC/clock/litclock.sh" /mnt/us/extensions/litclock/litclock.sh
	cp "$SRC/clock/kual-menu.json" /mnt/us/extensions/litclock/menu.json
	cp "$SRC/clock/kual-config.xml" /mnt/us/extensions/litclock/config.xml
	chmod 755 /mnt/us/extensions/litclock/litclock.sh
fi

# --- 2. the pages ---------------------------------------------------------
# The pages are drawn at the panel's native size, so the set has to match the
# screen. Detect it rather than asking: eips reports the framebuffer.
FBINFO=$(eips -i 2>/dev/null)
# xres and yres share one line: "xres: 758    yres: 1024"
PANEL_W=$(echo "$FBINFO" | grep 'xres:' | sed 's/.*xres:[^0-9]*\([0-9][0-9]*\).*/\1/')
PANEL_H=$(echo "$FBINFO" | grep 'yres:' | sed 's/.*yres:[^0-9]*\([0-9][0-9]*\).*/\1/')
[ -z "$PANEL_W" ] && PANEL_W=758
[ -z "$PANEL_H" ] && PANEL_H=1024
PANEL="${PANEL_W}x${PANEL_H}"
say "panel is $PANEL"

# The pages live in hour subdirectories, both in the release and on the device.
# A FAT32 directory holds at most 65,536 entries, and a 24-26 character name
# takes three of them (two long-name entries plus the short one), so a flat
# directory stops at 21,844 files. The full set is 30,585, so it cannot fit in
# one directory. 24 hour directories hold it with room to spare, and
# timelit.sh already finds pages with find, which recurses.
#
# The source may be flat (an older zip) or split; find handles both.
if [ "$PAGES" = "1" ]; then
	if [ -d "$SRC/images/$PANEL" ]; then
		IMGDIR="$SRC/images/$PANEL"
	elif ls "$SRC"/images/*.png >/dev/null 2>&1; then
		# An older zip kept the pages flat. Use them, but say so.
		IMGDIR="$SRC/images"
		warn "no $PANEL set in the zip; using the flat images/ folder"
	else
		die "no pages for $PANEL in $SRC/images. Download the $PANEL zip from the Releases page, or generate a set with: python3 generate.py --size $PANEL"
	fi

	say "installing the pages from ${IMGDIR#$SRC/}"

	# The full set does not fit every device: 30,000 pages is about 1 GB, and a
	# Paperwhite 1 has 1.3 GB of user partition in total. Read the free space,
	# keep a reserve, and copy what fits.
	#
	# Budget the target set, not the delta: the old set is reclaimable, so the
	# budget is free + current - reserve. Budget allocated bytes, not file
	# sizes, because FAT32 rounds each file up to a cluster and du runs about
	# 14% above the sum of the sizes.
	RESERVE_KB=204800
	FREE_KB=$(df -k /mnt/us | awk 'NR==2 {print $4}')
	CUR_KB=$(du -sk /mnt/us/timelit/images 2>/dev/null | awk '{print $1}')
	[ -z "$CUR_KB" ] && CUR_KB=0
	BUDGET_KB=$((FREE_KB + CUR_KB - RESERVE_KB))

	# Every page, by basename, so a flat or split source reads the same.
	find "$IMGDIR" -type f -name 'quote_*.png' | sed 's|.*/||' | sort > /tmp/kc_all
	TOTAL=$(wc -l < /tmp/kc_all)
	[ "$TOTAL" -gt 0 ] || die "no pages in $IMGDIR"
	TOTAL_KB=$(du -sk "$IMGDIR" 2>/dev/null | awk '{print $1}')
	# FAT32 rounds each file up to a cluster, so the allocated size on the
	# device runs about 14% above the source. Budget the larger number.
	PAGE_KB=$(( (TOTAL_KB * 115 / 100 + TOTAL - 1) / TOTAL ))
	[ "$PAGE_KB" -lt 1 ] && PAGE_KB=1

	# Depth per minute, then the largest per-minute cap that fits the budget.
	sed -n 's/^quote_\([0-9][0-9][0-9][0-9]\)_.*/\1/p' /tmp/kc_all | sort | uniq -c > /tmp/kc_depth
	CAP=$(awk -v budget="$BUDGET_KB" -v size="$PAGE_KB" '
		{ d[NR] = $1; if ($1 > max) max = $1 }
		END {
			for (c = 1; c <= max; c++) {
				s = 0
				for (i = 1; i <= NR; i++) s += (d[i] < c ? d[i] : c)
				if (s * size > budget) { print (c - 1); exit }
			}
			print max
		}' /tmp/kc_depth)
	[ -z "$CAP" ] && CAP=0
	[ "$CAP" -lt 1 ] && CAP=1

	# Cap per minute, so the day stays even instead of filling the morning first.
	awk -v cap="$CAP" '
		{ m = substr($0, 7, 4); n[m]++; if (n[m] <= cap) print }
	' /tmp/kc_all > /tmp/kc_pick
	PICK=$(wc -l < /tmp/kc_pick)

	if [ "$PICK" -lt "$TOTAL" ]; then
		say "the full set is $TOTAL pages and does not fit; installing $PICK, up to $CAP per minute"
	fi

	# Replace the old set. rm -rf avoids a glob that expands to 1.2 MB of
	# paths, and removes the old flat files and any old hour directories.
	rm -rf /mnt/us/timelit/images/metadata
	mkdir -p /mnt/us/timelit/images/metadata
	for hh in 00 01 02 03 04 05 06 07 08 09 10 11 \
		  12 13 14 15 16 17 18 19 20 21 22 23; do
		mkdir -p "/mnt/us/timelit/images/metadata/$hh"
	done

	# Map each picked basename back to its full path, so a split source works.
	find "$IMGDIR" -type f -name 'quote_*.png' > /tmp/kc_paths
	awk -F/ 'NR==FNR { path[$NF] = $0; next }
		 { if ($0 in path) print path[$0] }' /tmp/kc_paths /tmp/kc_pick > /tmp/kc_copy

	while read -r src; do
		f=${src##*/}
		hh=$(echo "$f" | cut -c7-8)
		cp "$src" "/mnt/us/timelit/images/metadata/$hh/"
	done < /tmp/kc_copy
	rm -f /tmp/kc_all /tmp/kc_depth /tmp/kc_pick /tmp/kc_paths /tmp/kc_copy
fi

COUNT=$(find /mnt/us/timelit/images/metadata -type f -name '*.png' 2>/dev/null | wc -l)
say "$COUNT pages installed"

# The per-minute index. timelit.sh reads minutes/HHMM instead of listing the
# hour directory, which costs 160-400 ms on this CPU once a minute. It falls
# back to the listing when the index is missing, so this is an optimisation,
# but it is the largest single cost in a tick and it belongs in the install.
if [ "$COUNT" -gt 0 ]; then
	say "indexing the pages by minute"
	sh /mnt/us/timelit/make_index.sh /mnt/us/timelit/images/metadata /mnt/us/timelit/minutes
fi

# --- 3. the boot job ------------------------------------------------------
# An upstart job on the system partition. It starts the clock once the Kindle
# userland is up and restarts it if it dies. 5.4.x and older read /etc/init;
# 5.6 and newer read /etc/upstart. On 5.4.4 /etc/init is a symlink to
# /etc/upstart, so either path works.
say "installing the boot job"
mntroot rw >/dev/null 2>&1 || true
if [ -d /etc/upstart ]; then
	JOBDIR=/etc/upstart
else
	JOBDIR=/etc/init
fi
if [ -f "$JOBDIR/kindle_clock.conf" ]; then
	cp "$JOBDIR/kindle_clock.conf" "$JOBDIR/kindle_clock.conf.bak-$STAMP"
fi
cp "$SRC/clock/kindle_clock.conf" "$JOBDIR/kindle_clock.conf"
chmod 644 "$JOBDIR/kindle_clock.conf"

# The boot guard runs from the system partition, because the job's exec has to
# work when /mnt/us is the thing that failed. It keeps its own copy of the
# splash and the no-partition band there for the same reason: the originals live
# on the partition that may be missing.
say "installing the boot guard"
cp "$SRC/clock/boot-guard.sh" /usr/sbin/timelit-boot.sh
chmod 755 /usr/sbin/timelit-boot.sh
mkdir -p /var/local/timelit
[ -f /mnt/us/timelit/splash.png ] && cp /mnt/us/timelit/splash.png /var/local/timelit/splash.png
[ -f /mnt/us/timelit/nomount.png ] && cp /mnt/us/timelit/nomount.png /var/local/timelit/nomount.png
mntroot ro >/dev/null 2>&1 || true

# --- 4. optional: dos1's eventHandler -------------------------------------
# Not installed by default. If the Kindle already runs eventHandler, a copy of
# clock.sh in /mnt/us/scripts/startup gives a second autostart path that lives
# on the USB partition and survives a firmware update. The PID file in clock.sh
# keeps the two copies from fighting. See README "How it works".

# --- 5. ntp ---------------------------------------------------------------
# The clock corrects itself once a day with `ntpd -q`. That needs a config
# file, and a stock Kindle has none.
say "installing the ntp config"
mntroot rw >/dev/null 2>&1 || true
if [ -f /etc/ntp.conf ] && [ ! -f /etc/ntp.conf.bak-$STAMP ]; then
	cp /etc/ntp.conf /etc/ntp.conf.bak-$STAMP
fi
printf 'server 132.163.97.1\nserver 132.163.96.1\n' > /etc/ntp.conf
mntroot ro >/dev/null 2>&1 || true

# --- 6. the setup questions ----------------------------------------------
# Only when there is a terminal to ask on. A non-interactive install keeps the
# defaults in clock.conf.

# pick_zone ZONE... -> echoes the chosen zone. The menu goes to stderr so the
# caller can capture the answer with $( ).
pick_zone() {
	i=1
	for z in "$@"; do
		printf "   %2d) %s\n" "$i" "$z" >&2
		i=$((i+1))
	done
	printf "   Choose [1]: " >&2
	read n || n=""
	case "$n" in
		''|*[!0-9]*) n=1 ;;
	esac
	i=1
	for z in "$@"; do
		if [ "$i" = "$n" ]; then
			echo "$z"
			return 0
		fi
		i=$((i+1))
	done
}

choose_timezone() {
	cur=$(get_conf TZFILE)
	cur=${cur#/mnt/us/timelit/tz/}
	# An older install pointed TZFILE at a flat file such as America_Denver.
	# The zone tree replaced it, so move the setting across.
	case "$cur" in
		*/*) [ -f "/mnt/us/timelit/tz/$cur" ] || cur=America/Denver ;;
		*) cur=America/Denver ;;
	esac
	set_conf TZFILE "/mnt/us/timelit/tz/$cur"

	while :; do
		echo
		echo "== Timezone"
		echo "   The clock needs your local time: the right minute, and the"
		echo "   right hour to turn the frontlight off."
		echo
		echo "   Current: $cur"
		echo
		echo "   1) United States"
		echo "   2) Canada"
		echo "   3) Europe"
		echo "   4) Asia"
		echo "   5) Australia and Pacific"
		echo "   6) South America"
		echo "   7) Africa and Middle East"
		echo "   8) UTC"
		echo "   9) Type a zone name"
		echo "   q) Keep the current zone"
		printf "   Choose [q]: "
		read c || c=""
		case "$c" in
			1) z=$(pick_zone America/New_York America/Detroit America/Chicago \
				America/Denver America/Phoenix America/Los_Angeles \
				America/Anchorage Pacific/Honolulu) ;;
			2) z=$(pick_zone America/Toronto America/Winnipeg America/Edmonton \
				America/Vancouver America/Halifax America/St_Johns) ;;
			3) z=$(pick_zone Europe/London Europe/Dublin Europe/Lisbon \
				Europe/Madrid Europe/Paris Europe/Brussels Europe/Amsterdam \
				Europe/Berlin Europe/Zurich Europe/Rome Europe/Vienna \
				Europe/Prague Europe/Warsaw Europe/Stockholm Europe/Oslo \
				Europe/Copenhagen Europe/Helsinki Europe/Athens \
				Europe/Istanbul Europe/Moscow Europe/Kyiv) ;;
			4) z=$(pick_zone Asia/Jerusalem Asia/Dubai Asia/Karachi \
				Asia/Kolkata Asia/Dhaka Asia/Bangkok Asia/Singapore \
				Asia/Hong_Kong Asia/Shanghai Asia/Taipei Asia/Seoul Asia/Tokyo) ;;
			5) z=$(pick_zone Australia/Perth Australia/Adelaide \
				Australia/Brisbane Australia/Sydney Australia/Melbourne \
				Pacific/Auckland) ;;
			6) z=$(pick_zone America/Sao_Paulo America/Argentina/Buenos_Aires \
				America/Santiago America/Bogota America/Lima America/Mexico_City) ;;
			7) z=$(pick_zone Africa/Cairo Africa/Lagos Africa/Johannesburg \
				Africa/Nairobi Asia/Riyadh) ;;
			8) z=UTC ;;
			9) printf "   Zone name, for example Europe/Madrid: "
			   read z || z="" ;;
			q|Q|"") return 0 ;;
			*) continue ;;
		esac

		[ -z "$z" ] && continue
		if [ ! -f "/mnt/us/timelit/tz/$z" ]; then
			echo "   no zone file for $z"
			echo "   copy it from /usr/share/zoneinfo on a Linux machine to"
			echo "   /mnt/us/timelit/tz/$z, then set TZFILE in clock.conf"
			continue
		fi

		set_conf TZFILE "/mnt/us/timelit/tz/$z"
		cur=$z
		echo
		echo "   Set to $z. Local time now:"
		echo "   $(TZ=/mnt/us/timelit/tz/$z date)"
		return 0
	done
}

ask_nightlight() {
	echo
	echo "== Frontlight at night"
	echo "   By default the frontlight goes off between 22:00 and 06:00, so the"
	echo "   clock does not glow in a dark room."
	echo
	printf "   Leave it on overnight instead (nightlight mode)? [y/N] "
	read a || a=""
	case "$a" in
		y|Y|yes|YES) set_conf NIGHTLIGHT 1; echo "   nightlight on" ;;
		*) set_conf NIGHTLIGHT 0; echo "   nightlight off" ;;
	esac
}

if [ -t 0 ]; then
	choose_timezone
	ask_nightlight
fi

# --- 7. the system clock file --------------------------------------------
# A stock Kindle's /var/local/system/tz is a fixed offset with no transitions,
# which is why daylight saving never works. Replace it with the chosen zone.
TZPICK=$(get_conf TZFILE)
[ -z "$TZPICK" ] && TZPICK=/mnt/us/timelit/tz/America/Denver
say "setting the system timezone to ${TZPICK#/mnt/us/timelit/tz/}"
dd if="$TZPICK" bs=1 count=4 2>/dev/null | grep -q TZif \
	|| warn "the timezone file does not look like a TZif file; the clock will fall back to UTC"
mntroot rw >/dev/null 2>&1 || true
if [ -f /var/local/system/tz ] && [ ! -f /var/local/system/tz.bak-$STAMP ]; then
	cp /var/local/system/tz /var/local/system/tz.bak-$STAMP
fi
cat "$TZPICK" > /var/local/system/tz
mntroot ro >/dev/null 2>&1 || true

# --- 8. summary -----------------------------------------------------------
NL=$(get_conf NIGHTLIGHT)
if [ "$NL" = "1" ]; then NL="on all night"; else NL="off 22:00-06:00"; fi

say "done"
echo
echo "   Timezone:   ${TZPICK#/mnt/us/timelit/tz/}"
echo "   Local time: $(TZ=$TZPICK date)"
echo "   Frontlight: $NL"
echo "   Panel:      $PANEL"
echo "   Pages:      $COUNT"
echo
echo "Next:"
echo "  1. reboot:  reboot"
echo "  2. the clock takes the screen about a minute after boot"
echo
echo "To change anything later, edit /mnt/us/timelit/clock.conf and reboot."
echo "To get the Kindle menu back:  start framework; start x"
