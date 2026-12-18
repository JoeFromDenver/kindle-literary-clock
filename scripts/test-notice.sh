#!/bin/sh
# Exercise the notice screens with a stubbed power daemon.
#
#   test-notice.sh
#
# Runs clock.sh with a fake lipc-get-prop so the battery level and the charging
# flag come from files, and drives the four transitions: low battery, plugged
# in, stale time, time confirmed. Each notice is captured to /tmp/notice-test/
# so the band can be looked at on the panel afterwards.
#
# The stale step kills ntpd and sets lastsync to 1 after the first tick: a
# successful sync rewrites lastsync, and the clock would repair the time
# underneath the test.
#
# The clock is stopped for the duration and restarted at the end. Takes about
# four minutes, because each step waits for a tick.
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
T=/mnt/us/timelit
F=/tmp/fake
D=/tmp/notice-test

FB=$(eips -i 2>/dev/null)
W=$(echo "$FB" | grep 'xres:' | sed 's/.*xres:[^0-9]*\([0-9][0-9]*\).*/\1/')
H=$(echo "$FB" | grep 'yres:' | sed 's/.*yres:[^0-9]*\([0-9][0-9]*\).*/\1/')
STRIDE=$(echo "$FB" | grep 'line_length:' | sed 's/.*line_length:[^0-9]*\([0-9][0-9]*\).*/\1/')
[ -z "$W" ] && W=600
[ -z "$H" ] && H=800
[ -z "$STRIDE" ] && STRIDE=608

pass=0
fail=0
ok() { echo "PASS $1"; pass=$((pass + 1)); }
no() { echo "FAIL $1"; fail=$((fail + 1)); }

rm -rf $D
mkdir -p $D $F

cat > $F/lipc-get-prop <<'STUB'
#!/bin/sh
case "$2" in
battLevel) cat /tmp/fake/level ;;
isCharging) cat /tmp/fake/charging ;;
flIntensity) echo 8 ;;
*) echo "" ;;
esac
STUB
chmod 755 $F/lipc-get-prop
echo 1 > $F/level
echo 0 > $F/charging

cp $T/battery.log $D/battery.log.bak 2>/dev/null

for p in /proc/[0-9]*; do
	c=$(cat $p/cmdline 2>/dev/null | tr '\0' ' ')
	case "$c" in
	*"/mnt/us/timelit/clock.sh"*|*"/mnt/us/timelit/touch.sh"*) kill -9 "${p#/proc/}" 2>/dev/null ;;
	esac
done
sleep 1
killall dd 2>/dev/null
killall hexdump 2>/dev/null
rm -f $T/clock.lock $T/clock.pid $T/touch.lock $T/touch.pid $T/paused $T/notice
date +%s > $T/lastsync
touch $T/framework-stopped

PATH=$F:$PATH sh $T/clock.sh > $D/clock.log 2>&1 &
CPID=$!

cap() {
	dd if=/dev/fb0 bs=$STRIDE count=$H 2>/dev/null > $D/fb-$1.raw
	echo "  captured $1 ($W x $H, stride $STRIDE)"
}

# 1. low battery, cable out
sleep 8
kind=$(cat $T/notice 2>/dev/null)
[ "$kind" = lowbatt ] && ok "low battery shows the notice" || no "low battery shows the notice (got '$kind')"
cap lowbatt

# 2. plugged in: the notice clears and a quote is drawn
echo 1 > $F/charging
sleep 62
kind=$(cat $T/notice 2>/dev/null)
[ -z "$kind" ] && ok "plugging in clears the notice" || no "plugging in clears the notice (got '$kind')"
cap resumed

# 3. stale time
killall ntpd 2>/dev/null
echo 1 > $T/lastsync
sleep 62
kind=$(cat $T/notice 2>/dev/null)
[ "$kind" = staletime ] && ok "stale time shows the notice" || no "stale time shows the notice (got '$kind')"
cap staletime

# 4. confirmed: the notice clears again
date +%s > $T/lastsync
sleep 62
kind=$(cat $T/notice 2>/dev/null)
[ -z "$kind" ] && ok "a confirmed time clears the notice" || no "a confirmed time clears the notice (got '$kind')"

kill $CPID 2>/dev/null
sleep 1
killall dd 2>/dev/null
rm -f $T/clock.lock $T/clock.pid $T/notice $T/paused
cp $D/battery.log.bak $T/battery.log 2>/dev/null
initctl start kindle_clock >/dev/null 2>&1
echo "--- $pass passed, $fail failed"
echo "captures in $D: fb-lowbatt.raw, fb-resumed.raw, fb-staletime.raw"
