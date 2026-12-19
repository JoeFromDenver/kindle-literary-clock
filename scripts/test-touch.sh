#!/bin/sh
# Exercise the touch reader on a real Kindle with synthetic events.
#
#   test_touch.sh <driver-name> <event-dir>
#
# Phase 0 runs the reader against the real touchscreen and reads the detection
# values out of an sh -x trace. Phase 1 points it at a FIFO of synthetic events
# and drives the state machine: taps, a hold, and the return from the status
# page. Phase 2 repeats one tap with a driver that sends BTN_TOOL_FINGER
# instead of BTN_TOUCH, on its own FIFO so a surviving reader cannot steal it.
#
# The clock is stopped for the duration, because the reader holds a lock and a
# second copy exits immediately. It is restarted at the end.

export PATH=/usr/sbin:/usr/bin:/sbin:/bin
NAME=$1
B=$2
D=/tmp/tt
T=/mnt/us/timelit

pass=0
fail=0
ok() { echo "PASS $1"; pass=$((pass + 1)); }
no() { echo "FAIL $1"; fail=$((fail + 1)); }

# The reader detaches with setsid, so stopping the clock job does not kill it:
# every restart leaves the previous reader alive and only the lock stops a
# second one. Kill the tree by PID and clear the lock, or the phases below run
# beside a reader that is already holding the device.
kill_all() {
	for p in /proc/[0-9]*; do
		c=$(cat $p/cmdline 2>/dev/null | tr '\0' ' ')
		case "$c" in
		*"/mnt/us/timelit/touch.sh"*) kill -9 "${p#/proc/}" 2>/dev/null ;;
		esac
	done
	sleep 1
	killall dd 2>/dev/null
	killall hexdump 2>/dev/null
	rm -f $T/touch.lock $T/touch.pid
}

# busybox ash runs the pipeline stages without exec, so the dd child keeps the
# script's cmdline and `ps | grep dd` finds nothing. The wait channel and the
# open node are the evidence.
blocked_on() {
	n=0
	for p in /proc/[0-9]*; do
		c=$(cat $p/cmdline 2>/dev/null | tr '\0' ' ')
		case "$c" in
		*"/mnt/us/timelit/touch.sh"*)
			w=$(cat $p/wchan 2>/dev/null)
			f=$(readlink $p/fd/3 2>/dev/null)
			[ "$w" = evdev_read ] && [ "$f" = "$1" ] && n=$((n + 1))
			;;
		esac
	done
	echo $n
}

rm -rf $D
mkdir -p $D

initctl stop kindle_clock >/dev/null 2>&1
sleep 2
kill_all

# --- phase 0: detection on the real device --------------------------------
sh -x $T/touch.sh > $D/trace 2>&1 &
RPID=$!
sleep 4
echo "--- detection"
grep -e '^+ DEV=' -e '^+ TOUCH_NAME=' -e '^+ RAW_MAX=' -e '^+ PANEL_W=' -e '^+ PANEL_H=' $D/trace | head -6
NODE=$(grep -e '^+ DEV=' $D/trace | tail -1 | sed 's/^+ DEV=//')
n=$(blocked_on "$NODE")
[ "$n" -gt 0 ] && ok "reader is blocked in evdev_read on $NODE ($n)" \
	|| no "reader is blocked in evdev_read on $NODE ($n)"
echo "lock=$(cat $T/touch.lock 2>/dev/null)"
kill $RPID 2>/dev/null
sleep 1
kill_all

# --- phase 1: the state machine, driven through a FIFO --------------------
mkfifo $D/ev
POWEROFF_DRY=1 TOUCH_DEV=$D/ev TOUCH_NAME_OVERRIDE=$NAME sh $T/touch.sh > $D/log 2>&1 &
RPID=$!
exec 4> $D/ev
sleep 2
echo "--- state machine ($NAME)"
echo "state=$(cat /tmp/touch.state 2>/dev/null) down=$(cat /tmp/touch.down 2>/dev/null)"

# 1. tap the left third: the previous quote for this minute
# pagecount is bumped by every timelit.sh run, so it proves the tap was
# dispatched even when the minute holds a single quote and the page cannot
# change. pageindex shows the direction.
before=$(cat $T/pagecount 2>/dev/null)
cat $B/${NAME}_tap_left.bin >&4
sleep 3
after=$(cat $T/pagecount 2>/dev/null)
[ "$before" != "$after" ] && ok "tap left runs the clock (pagecount $before -> $after, index $(cat $T/pageindex 2>/dev/null))" \
	|| no "tap left runs the clock (pagecount $before -> $after)"

# 2. tap the right third: the next quote
before=$after
cat $B/${NAME}_tap_right.bin >&4
sleep 3
after=$(cat $T/pagecount 2>/dev/null)
[ "$before" != "$after" ] && ok "tap right runs the clock (pagecount $before -> $after, index $(cat $T/pageindex 2>/dev/null))" \
	|| no "tap right runs the clock (pagecount $before -> $after)"

# 3. tap the top strip: the frontlight, on a model that has one
fl0=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
cat $B/${NAME}_tap_top.bin >&4
sleep 3
fl1=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
if [ -z "$fl0" ]; then
	ok "tap top is a no-op on a model with no frontlight"
elif [ "$fl0" != "$fl1" ]; then
	ok "tap top toggles the frontlight ($fl0 -> $fl1)"
	lipc-set-prop com.lab126.powerd flIntensity "$fl0" >/dev/null 2>&1
else
	no "tap top toggles the frontlight ($fl0 -> $fl1)"
fi

# 4. hold 3 s: the status page opens while the finger is still down
cat $B/${NAME}_press.bin >&4
sleep 5
st=$(cat /tmp/touch.state 2>/dev/null)
paused=no
[ -f $T/paused ] && paused=yes
[ "$st" = status ] && [ "$paused" = yes ] && ok "hold opens the status page (state=$st, paused=$paused)" \
	|| no "hold opens the status page (state=$st, paused=$paused)"

cat $B/${NAME}_release.bin >&4
sleep 2
st=$(cat /tmp/touch.state 2>/dev/null)
[ "$st" = status ] && ok "release after the hold leaves the status page up" \
	|| no "release after the hold leaves the status page up (state=$st)"

# 5. tap anywhere on the status page: back to the clock
cat $B/${NAME}_tap_left.bin >&4
sleep 3
st=$(cat /tmp/touch.state 2>/dev/null)
paused=no
[ -f $T/paused ] && paused=yes
[ "$st" = clock ] && [ "$paused" = no ] && ok "tap on the status page returns to the clock" \
	|| no "tap on the status page returns to the clock (state=$st, paused=$paused)"

# 6. a tap must not arm the hold for the next press. Tap, then press 2 s later
# and hold for 2 s: the first tap's timer fires inside the second press, and a
# timer that only checks "is a finger down" opens the status page for a tap.
cat $B/${NAME}_tap_left.bin >&4
sleep 2
cat $B/${NAME}_press.bin >&4
sleep 2
st=$(cat /tmp/touch.state 2>/dev/null)
[ "$st" = clock ] && ok "a tap does not open the status page on the next press" \
	|| no "a tap does not open the status page on the next press (state=$st)"
cat $B/${NAME}_release.bin >&4
sleep 2
# Leave the reader on the clock whatever happened above.
if [ "$(cat /tmp/touch.state 2>/dev/null)" = status ]; then
	cat $B/${NAME}_tap_left.bin >&4
	sleep 2
fi

kill $RPID 2>/dev/null
sleep 1
kill_all

# --- phase 2: a driver that sends BTN_TOOL_FINGER -------------------------
echo "--- press signal (finger)"
mkfifo $D/ev2
POWEROFF_DRY=1 TOUCH_DEV=$D/ev2 TOUCH_NAME_OVERRIDE=finger sh $T/touch.sh > $D/log2 2>&1 &
RPID=$!
exec 5> $D/ev2
sleep 2
before=$(cat $T/pagecount 2>/dev/null)
cat $B/finger_tap_left.bin >&5
sleep 3
after=$(cat $T/pagecount 2>/dev/null)
[ "$before" != "$after" ] && ok "BTN_TOOL_FINGER arms the reader (pagecount $before -> $after)" \
	|| no "BTN_TOOL_FINGER arms the reader (pagecount $before -> $after)"
kill $RPID 2>/dev/null
sleep 1
kill_all

# --- phase 3: the power-off gesture, dry run ------------------------------
# The reader is started with POWEROFF_DRY=1, so poweroff.sh draws the notice and
# stops the clock but does not switch the device off.
echo "--- power off (dry run)"
mkfifo $D/ev3
POWEROFF_DRY=1 TOUCH_DEV=$D/ev3 TOUCH_NAME_OVERRIDE=$NAME sh $T/touch.sh > $D/log3 2>&1 &
RPID=$!
exec 6> $D/ev3
sleep 2
rm -f /tmp/touch.powered /tmp/touch.armed

# a. a tap on the clock must not arm the power off for a later press
cat $B/${NAME}_tap_left.bin >&6
sleep 1
cat $B/${NAME}_press.bin >&6
sleep 2
[ -f /tmp/touch.armed ] && no "a tap does not arm the power off" \
	|| ok "a tap does not arm the power off"
cat $B/${NAME}_release.bin >&6
sleep 1

# b. hold 3 s for the status page, then 2 s and release to power off
cat $B/${NAME}_press.bin >&6
sleep 4
cat $B/${NAME}_release.bin >&6
sleep 1
st=$(cat /tmp/touch.state 2>/dev/null)
[ "$st" = status ] && ok "hold opens the status page" \
	|| no "hold opens the status page (state=$st)"

cat $B/${NAME}_press.bin >&6
sleep 3
[ -f /tmp/touch.armed ] && ok "the hold arms the power off" \
	|| no "the hold arms the power off"
cat $B/${NAME}_release.bin >&6
sleep 3
[ -f /tmp/touch.powered ] && ok "the release powers off" \
	|| no "the release powers off"
st=$(initctl status kindle_clock 2>/dev/null | head -1 | cut -d' ' -f2)
[ "$st" = "stop/waiting" ] && ok "the clock stops for the power off" \
	|| no "the clock stops for the power off (clock=$st)"
kill $RPID 2>/dev/null
sleep 1
kill_all

# --- cleanup --------------------------------------------------------------
rm -f $T/paused
initctl start kindle_clock >/dev/null 2>&1
echo "--- $pass passed, $fail failed"
