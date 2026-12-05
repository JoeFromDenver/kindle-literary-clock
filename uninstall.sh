#!/bin/sh
# Kindle literary clock uninstaller.
#
# Run this ON the Kindle, over SSH:
#
#     sh /mnt/us/kindle-clock/uninstall.sh
#
# It stops the clock and gives the Kindle its menu back. The pages and the
# scripts stay in /mnt/us/timelit, so a reboot starts the clock again.

say() { echo "== $*"; }

say "stopping the clock"
/sbin/stop kindle_clock >/dev/null 2>&1 || true
killall clock.sh 2>/dev/null || true

say "removing the boot job"
mntroot rw >/dev/null 2>&1 || true
rm -f /etc/init/kindle_clock.conf
mntroot ro >/dev/null 2>&1 || true

say "restoring the framework"
/sbin/start framework >/dev/null 2>&1 || true
/sbin/start x >/dev/null 2>&1 || true

say "done"
echo
echo "The Kindle menu should be back."
echo "To remove everything:  rm -rf /mnt/us/timelit"
