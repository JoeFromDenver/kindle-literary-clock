#!/bin/sh
# Kindle clock: the worker behind the Lit Clock scriptlet.
#
# Started by litclock.sh with setsid, so it outlives the framework it is about
# to stop. Stops the framework and X, puts the splash up, and restarts the
# clock. The flag tells clock.sh the framework is already down, so it skips the
# 60-second wait it needs on a cold boot.

sleep 1

if [ -f /mnt/us/timelit/touch.pid ]; then
	kill "$(cat /mnt/us/timelit/touch.pid)" 2>/dev/null
fi

touch /mnt/us/timelit/framework-stopped
/sbin/stop framework
/sbin/stop x

# `stop framework` returns at once and the job's pre-stop draws "Your Kindle is
# restarting." a moment later. Wait for the job to report stop/waiting before
# clearing, or the banner lands on top of the splash.
i=0
while [ $i -lt 30 ]; do
	/sbin/initctl status framework 2>/dev/null | grep -q 'start/running' || break
	sleep 1
	i=$((i+1))
done
sleep 2

# The framework leaves the panel blank on the way out. Put the splash up while
# the clock starts, so the return is not a white screen.
eips -c
[ -f /mnt/us/timelit/splash.png ] && eips -f -g /mnt/us/timelit/splash.png

/sbin/stop kindle_clock
/sbin/start kindle_clock
