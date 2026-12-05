#!/bin/sh
# Kindle literary clock uninstaller.
#
# Run this ON the Kindle, over SSH:
#
#     sh /mnt/us/kindle-clock/uninstall.sh
#
# It stops the clock and gives the Kindle its menu back. The pages and the
# scripts stay in /mnt/us/timelit, so you can start it again by rebooting.

say() { echo "== $*"; }

say "stopping the clock"
if [ -f /mnt/us/timelit/clock.pid ]; then
	kill "$(cat /mnt/us/timelit/clock.pid)" 2>/dev/null || true
fi
killall timelit.sh 2>/dev/null || true
killall clock.sh 2>/dev/null || true

say "removing the startup hook"
rm -f /mnt/us/scripts/startup/clock.sh

say "restoring the framework"
/sbin/start framework >/dev/null 2>&1 || true
/sbin/start x >/dev/null 2>&1 || true

say "done"
echo
echo "The Kindle menu should be back. To start the clock again, reboot."
echo "To remove everything:  rm -rf /mnt/us/timelit"
