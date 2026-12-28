#!/bin/sh
# Literary Clock: boot entry point.
#
# The upstart job /etc/init/kindle_clock.conf runs this at boot, and restarts
# it if it dies. The PID file below keeps a second copy from fighting the first
# for the framebuffer.
#
# It takes the screen away from the Kindle framework, then loops forever,
# drawing a new page every minute.

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${FL_INTENSITY:=8}"
: "${FL_INTENSITY_BATTERY:=0}"
: "${START_DELAY:=0}"
: "${TZFILE:=/mnt/us/timelit/tz/America_Denver}"
: "${SPLASH:=/mnt/us/timelit/splash.png}"
: "${NIGHTLIGHT:=0}"
: "${NIGHT_START:=2200}"
: "${NIGHT_END:=0600}"
: "${LOW_BATT:=2}"
: "${STALE_DAYS:=7}"

PIDFILE=/mnt/us/timelit/clock.pid
LOCKFILE=/mnt/us/timelit/clock.lock

# The preventScreenSaver value this run has applied, so the loop writes it only
# when the charger state changes. Empty means unknown: the first tick sets it.
HOLD=

# One instance only. A second copy would fight the first for the framebuffer.
#
# `set -C` makes the create atomic: the redirect fails when the file already
# exists, so two starts cannot both win the way they can with a check-then-write
# pidfile. The pid inside only says whether the holder is still alive.
#
# The lock is released on EXIT only, never on TERM. A copy stuck in wait() does
# not take SIGTERM, so `stop` followed by `start` leaves it alive; if TERM also
# dropped the lock, the new copy would start beside it and the two would fight
# for the panel.
if ( set -C; echo $$ > "$LOCKFILE" ) 2>/dev/null; then
	:
else
	old=$(cat "$LOCKFILE" 2>/dev/null)
	if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then
		case "$(tr '\0' ' ' < "/proc/$old/cmdline" 2>/dev/null)" in
		*clock.sh*)
			echo "clock already running as pid $old"
			exit 0
			;;
		esac
	fi
	rm -f "$LOCKFILE"
	( set -C; echo $$ > "$LOCKFILE" ) 2>/dev/null || exit 0
fi
echo $$ > "$PIDFILE"
trap 'rm -f "$LOCKFILE" "$PIDFILE"' EXIT

# Give the userland a moment. On a cold boot the USB partition is not mounted
# yet when eventHandler fires.
if [ "$START_DELAY" -gt 0 ] 2>/dev/null; then
	sleep "$START_DELAY"
fi

i=0
while [ ! -f /mnt/us/timelit/timelit.sh ] && [ $i -lt 60 ]; do
	sleep 1
	i=$((i+1))
done

# Wait for the framework, then stop it and the X session under it. Otherwise
# the home screen or the boot splash draws over the clock, and a book has to be
# opened to get a blank page.
#
# The Lit Clock scriptlet stops the framework itself and leaves a flag, so a
# return from Kindle mode does not sit through the full wait.
#
# `stop framework` is asynchronous: upstart returns at once, and the job's
# pre-stop draws "Your Kindle is restarting." across the panel a moment later.
# A fixed two-second sleep then a clear let that banner land on top of the clock
# page, which is exactly what it looked like on the panel. So take_screen polls
# until the job reports stop/waiting, gives the panel a beat, then clears it.
take_screen() {
	/sbin/initctl status framework 2>/dev/null | grep -q 'start/running' && /sbin/stop framework >/dev/null 2>&1
	/sbin/initctl status x 2>/dev/null | grep -q 'start/running' && /sbin/stop x >/dev/null 2>&1
	i=0
	while [ $i -lt 40 ]; do
		st=$(/sbin/initctl status framework 2>/dev/null)
		case "$st" in
		*'stop/waiting'*) break ;;
		'') break ;;
		esac
		sleep 1
		i=$((i+1))
	done
	# Three seconds of settle, not two: the banner is drawn by the job's
	# pre-stop, and upstart reports stop/killed while that is still going on.
	# Waiting for stop/waiting and then clearing is what keeps the banner off
	# the splash.
	sleep 3
	# Let powerd sleep the device, but hold the panel awake while the charger is
	# connected: a wall clock on power should not blank. On battery the property
	# goes back to 0 and powerd sleeps the device as usual, which is what puts
	# our splash on a closed cover.
	if [ "$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)" = "1" ]; then
		lipc-set-prop com.lab126.powerd preventScreenSaver 1 >/dev/null 2>&1
		HOLD=1
	else
		lipc-set-prop com.lab126.powerd preventScreenSaver 0 >/dev/null 2>&1
		HOLD=0
	fi
	eips -c
}

# The touch reader. setsid detaches it into its own session: a plain `( ... & )`
# leaves this shell in wait() on the old kernel, and a shell stuck in wait()
# does not take SIGTERM, so every restart adds another copy. Called at boot and
# again after a wake, because the framework coming back takes the touchscreen
# and the reader exits.
start_touch() {
	if [ -f /mnt/us/timelit/touch.sh ]; then
		echo "$(date +%s) starting touch.sh" >> /mnt/us/timelit/clock.log
		/usr/bin/setsid /bin/sh -c "sh /mnt/us/timelit/touch.sh >> /mnt/us/timelit/clock.log 2>&1" < /dev/null > /dev/null 2>&1 &
	elif [ -f /mnt/us/timelit/touch.py ] && [ -x /usr/bin/python ]; then
		(python /mnt/us/timelit/touch.py >/dev/null 2>&1 &)
	fi
}

# Put the splash up the instant the panel wakes.
#
# The main loop polls the power state, so on its own it takes a few seconds to
# notice a cover open, and the panel keeps the page from before the sleep for
# that whole time, which reads as a clock that has stopped. lipc-wait-event
# blocks on the event itself, so the splash lands straight away and the page
# follows from the loop.
start_wake_watch() {
	LWE=""
	for c in /usr/bin/lipc-wait-event /usr/local/bin/lipc-wait-event /sbin/lipc-wait-event; do
		[ -x "$c" ] && { LWE=$c; break; }
	done
	[ -n "$LWE" ] || { echo "$(date +%s) no lipc-wait-event; wake splash is polled only" >> /mnt/us/timelit/clock.log; return 0; }
	echo "$(date +%s) watching for wakeup with $LWE" >> /mnt/us/timelit/clock.log
	/usr/bin/setsid /bin/sh -c "
		while :; do
			ev=\$($LWE com.lab126.powerd wakeup 2>/dev/null | head -1)
			case \"\$ev\" in
			*wakeup*)
				if [ -f /mnt/us/timelit/splash.png ]; then
					eips -f -g /mnt/us/timelit/splash.png
				elif [ -f /mnt/us/timelit/starting-page.png ]; then
					eips -f -g /mnt/us/timelit/starting-page.png
				fi
				;;
			'') sleep 10 ;;
			esac
		done" < /dev/null > /dev/null 2>&1 &
}

if [ -f /mnt/us/timelit/framework-stopped ]; then
	rm -f /mnt/us/timelit/framework-stopped
else
	# Only wait while the framework is still coming up. The clock stops the
	# framework itself, so a restart of the job finds it already down and the
	# full minute of waiting is spent on nothing: on the panel that is a
	# starting page that never turns into a clock.
	st=$(/sbin/initctl status framework 2>/dev/null)
	case "$st" in
	*stop/*|'') : ;;
	*)
		i=0
		while [ $i -lt 60 ]; do
			/sbin/initctl status framework 2>/dev/null | grep -q start/running && break
			sleep 1
			i=$((i+1))
		done
		;;
	esac
fi
take_screen

# Show the splash while the first page renders, so a return from Kindle mode is
# not a blank screen, and say that the clock is starting: the boot splash before
# this one sits on the panel for about a minute with nothing to say.
# One composed starting page if it is there: the splash with the STARTING line in
# the space the footer leaves. Drawing the splash and then a 253 px band on top
# put the band's headline over the splash's title, which read as a broken render.
if [ -f /mnt/us/timelit/starting-page.png ]; then
	eips -f -g /mnt/us/timelit/starting-page.png
else
	[ -f "$SPLASH" ] && eips -f -g "$SPLASH"
	[ -f /mnt/us/timelit/starting.png ] && eips -g /mnt/us/timelit/starting.png
fi

# A notice or a pause left by the previous run is stale: the panel was just
# cleared, so drop both and let the first tick decide and redraw. Without the
# pause clear, a status page that was open when the device was switched off
# leaves the clock skipping every draw and sitting on the starting splash until
# something else repaints it, which is exactly what happened on the panel.
rm -f /mnt/us/timelit/notice /mnt/us/timelit/paused

# Touch zones. The framework is stopped, so the touchscreen is free. The PID
# file in the reader keeps a restart from starting a second one. touch.sh
# handles every model we have tested and is the default; touch.py is the older
# Python reader, kept as a fallback for a device where the shell one misbehaves.
start_touch
start_wake_watch

# Minutes since midnight, in the configured zone. Leading zeros are stripped
# before the arithmetic: "08" is not a number in every shell.
minutes_now() {
	h=$(TZ="$TZFILE" date +%H)
	m=$(TZ="$TZFILE" date +%M)
	h=${h#0}
	m=${m#0}
	[ -z "$h" ] && h=0
	[ -z "$m" ] && m=0
	echo $((h * 60 + m))
}

# "2200" -> 1320
to_minutes() {
	v=$1
	h=${v%??}
	m=${v#??}
	h=${h#0}
	m=${m#0}
	[ -z "$h" ] && h=0
	[ -z "$m" ] && m=0
	echo $((h * 60 + m))
}

# True inside the night window. The window may cross midnight, which is the
# normal case: 22:00 to 06:00.
is_night() {
	now=$(minutes_now)
	start=$(to_minutes "$NIGHT_START")
	end=$(to_minutes "$NIGHT_END")
	if [ "$start" -gt "$end" ]; then
		[ "$now" -ge "$start" ] || [ "$now" -lt "$end" ]
	else
		[ "$now" -ge "$start" ] && [ "$now" -lt "$end" ]
	fi
}

# What the frontlight should be right now.
#
#   nightlight on   follow power, all night
#   night window    off, so the clock does not glow in a dark room
#   otherwise       lit on the charger, dark on battery
#
# A tap on the top strip overrides this until the next window boundary: the
# loop only writes the property when the value it wants changes, so a manual
# setting is left alone.
light_wanted() {
	if [ "$NIGHTLIGHT" != "1" ] && is_night; then
		echo 0
	elif [ "$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)" = "1" ]; then
		echo "$FL_INTENSITY"
	else
		echo "$FL_INTENSITY_BATTERY"
	fi
}

LAST=""
LASTSYNC=/mnt/us/timelit/lastsync
LASTTRY=/mnt/us/timelit/lastsync.try
NOTICEFILE=/mnt/us/timelit/notice
BATTLOG=/mnt/us/timelit/battery.log

# True when the time has not been confirmed for STALE_DAYS, or when the clock
# is running on a dead RTC. The year check catches a device that booted with no
# time at all: its epoch is near zero, so the age of the last sync looks fine.
# One date call, because each fork costs about 15 ms on this CPU.
time_is_stale() {
	stamp=$(date +%Y:%s)
	yr=${stamp%%:*}
	ep=${stamp#*:}
	[ "$yr" -lt 2020 ] && return 0
	last=$(cat "$LASTSYNC" 2>/dev/null)
	case "$last" in
	''|*[!0-9]*) return 1 ;;
	esac
	[ $((ep - last)) -gt $((STALE_DAYS * 86400)) ]
}

# The splash with a notice band across the top. The band is a full-width strip
# drawn at 0,0 over the splash, so it replaces the splash's own title and rule
# rather than sitting under them.
draw_notice() {
	# One composed page per notice if it is there: the splash with the notice set
	# in the space the footer leaves. Drawing the splash and then a 253 px band put
	# the band's headline across the splash's title.
	if [ -f "/mnt/us/timelit/notice-$1.png" ]; then
		eips -f -g "/mnt/us/timelit/notice-$1.png"
		return
	fi
	[ -f "$SPLASH" ] && eips -f -g "$SPLASH"
	[ -f "/mnt/us/timelit/$1.png" ] && eips -g "/mnt/us/timelit/$1.png"
}

ASLEEP=0
while :; do
	# Let powerd sleep the device. Closing the cover puts the panel into
	# screenSaver: the clock puts the splash up there and then stops drawing, so
	# the panel does not sit on a minute that is already stale. On the way back
	# up the splash is already on the panel, it stays for a few seconds, and then
	# the clock draws the current minute.
	state=$(lipc-get-prop com.lab126.powerd state 2>/dev/null)
	case "$state" in
	''|active)
		if [ "$ASLEEP" = 1 ]; then
			ASLEEP=0
			echo "$(date +%s) woke; splash, then the clock" >> /mnt/us/timelit/clock.log
			if [ -f "$SPLASH" ]; then
				eips -f -g "$SPLASH"
			elif [ -f /mnt/us/timelit/starting-page.png ]; then
				eips -f -g /mnt/us/timelit/starting-page.png
			fi
			start_touch
			# A few seconds of splash before the clock comes back, so the wake
			# reads as the clock starting rather than a page that changed.
			sleep 3
			LAST=""
		fi
		;;
	*)
		if [ "$ASLEEP" = 0 ]; then
			ASLEEP=1
			echo "$(date +%s) asleep ($state)" >> /mnt/us/timelit/clock.log
			# Put the splash up as the cover closes, so the panel is not left
			# showing a minute that is already stale. Only in screenSaver, where
			# the panel is off but the CPU is still running: eips on a suspended
			# panel is how the device hangs, so anything else is left alone.
			case "$state" in
			*screenSaver*)
				if [ -f "$SPLASH" ]; then
					eips -f -g "$SPLASH"
				elif [ -f /mnt/us/timelit/starting-page.png ]; then
					eips -f -g /mnt/us/timelit/starting-page.png
				fi
				;;
			esac
		fi
		# One second, so a cover close is caught at once. This only runs while
		# the panel is in screenSaver; once powerd suspends the device the loop
		# stops running altogether and costs nothing.
		sleep 1
		continue
		;;
	esac

	# A cover open or a power-button wake can also bring the framework back,
	# and it draws its own screen over the clock. Take the panel again and put
	# the splash up for a beat before the next page, so a wake looks like a
	# return from Kindle mode: splash, then the clock.
	if /sbin/initctl status framework 2>/dev/null | grep -q 'start/running'; then
		echo "$(date +%s) framework came back; taking the screen" >> /mnt/us/timelit/clock.log
		take_screen
		if [ -f "$SPLASH" ]; then
			eips -f -g "$SPLASH"
		elif [ -f /mnt/us/timelit/starting-page.png ]; then
			eips -f -g /mnt/us/timelit/starting-page.png
		fi
		rm -f /mnt/us/timelit/notice /mnt/us/timelit/paused
		start_touch
		sleep 2
		LAST=""
	fi

	WANT=$(light_wanted)
	if [ "$WANT" != "$LAST" ]; then
		lipc-set-prop com.lab126.powerd flIntensity "$WANT" >/dev/null 2>&1
		LAST="$WANT"
	fi

	# Correct the clock once a day, and every 15 minutes while the time is
	# unconfirmed, so it recovers soon after the Wi-Fi comes back. LASTSYNC is
	# written only when ntpd succeeds: it is the age of the last confirmation,
	# not of the last attempt, and the stale-time notice is driven by it.
	now=$(date +%s)
	if time_is_stale; then stale=1; retry=900; else stale=0; retry=86400; fi
	lasttry=$(cat "$LASTTRY" 2>/dev/null || echo 0)
	if [ $((now - lasttry)) -gt "$retry" ]; then
		echo "$now" > "$LASTTRY"
		killall ntpd 2>/dev/null
		( /usr/bin/ntpd -q >/dev/null 2>&1 && date +%s > "$LASTSYNC" ) &
	fi

	# Battery log, one line every five minutes. A day on battery can be read
	# back from /mnt/us/timelit/battery.log: epoch, local time, level, charging.
	lastbatt=$(cat "$BATTLOG.last" 2>/dev/null || echo 0)
	if [ $((now - lastbatt)) -ge 300 ]; then
		echo "$now $(date '+%Y-%m-%d %H:%M') $(lipc-get-prop com.lab126.powerd battLevel 2>/dev/null) $(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)" >> "$BATTLOG"
		echo "$now" > "$BATTLOG.last"
	fi

	# Two conditions take the clock off the quotes: the battery is about to
	# die, and the time has not been confirmed for STALE_DAYS. Both show the
	# splash with a notice band, and both clear on their own: plugging in
	# clears the first, a successful sync clears the second.
	level=$(lipc-get-prop com.lab126.powerd battLevel 2>/dev/null)
	charging=$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)
	case "$level" in ''|*[!0-9]*) level=100 ;; esac

	# Hold the panel awake while the charger is connected, and let it sleep on
	# battery. preventScreenSaver 1 does not leave the screen saver by itself, so
	# a device that slept before the charger went in is woken here; unplugging
	# puts the property back to 0 and powerd sleeps it again.
	want_hold=0
	[ "$charging" = "1" ] && want_hold=1
	if [ "$want_hold" != "$HOLD" ]; then
		lipc-set-prop com.lab126.powerd preventScreenSaver "$want_hold" >/dev/null 2>&1
		echo "$(date +%s) hold $want_hold" >> /mnt/us/timelit/clock.log
		HOLD=$want_hold
	fi
	if [ "$want_hold" = "1" ]; then
		case "$(lipc-get-prop com.lab126.powerd status 2>/dev/null)" in
		*"Screen Saver"*)
			lipc-set-prop com.lab126.powerd wakeUp 1 >/dev/null 2>&1
			echo "$(date +%s) woke for the charger" >> /mnt/us/timelit/clock.log
			;;
		esac
	fi

	want=""
	if [ "$LOW_BATT" -gt 0 ] && [ "$charging" != "1" ] && [ "$level" -le "$LOW_BATT" ]; then
		want=lowbatt
	elif [ "$STALE_DAYS" -gt 0 ] && [ "$stale" = 1 ]; then
		want=staletime
	fi

	if [ -n "$want" ]; then
		if [ "$(cat "$NOTICEFILE" 2>/dev/null)" != "$want" ]; then
			# The notice owns the screen, so drop the status page's pause.
			rm -f /mnt/us/timelit/paused
			echo "$want" > "$NOTICEFILE"
			draw_notice "$want"
		fi
	else
		rm -f "$NOTICEFILE"
		# The status page pauses the clock, so the next tick does not draw
		# over it.
		[ -f /mnt/us/timelit/paused ] || /mnt/us/timelit/timelit.sh
	fi

	# Sleep to the next minute boundary rather than a flat 55 seconds. A flat
	# sleep drifts: the work takes a second or two, so the tick walks forward
	# through the minute and eventually draws the same minute twice.
	#
	# Polled in five-second steps, because a wake has to be noticed inside the
	# minute: sleeping the whole remainder would leave the framework's screen
	# up for up to a minute before the clock took the panel back.
	now=$(date +%s)
	left=$((60 - now % 60))
	while [ "$left" -gt 0 ]; do
		step=5
		[ "$left" -lt 5 ] && step=$left
		sleep "$step"
		left=$((left - step))
		/sbin/initctl status framework 2>/dev/null | grep -q 'start/running' && break
	done
done
