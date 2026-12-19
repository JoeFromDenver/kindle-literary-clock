#!/bin/sh
# Kindle literary clock uninstaller.
#
# Run this ON the Kindle, over SSH:
#
#     sh /mnt/us/kindle-clock/uninstall.sh
#
# It stops the clock, removes the boot job, and gives the Kindle its menu back.
# The pages and the scripts stay in /mnt/us/timelit, but nothing starts them at
# boot any more. Run install.sh to bring the clock back.

say() { echo "== $*"; }

say "stopping the clock"
/sbin/stop kindle_clock >/dev/null 2>&1 || true
killall clock.sh 2>/dev/null || true
rm -f /mnt/us/timelit/clock.pid

say "removing the boot job"
mntroot rw >/dev/null 2>&1 || true
rm -f /etc/init/kindle_clock.conf /etc/upstart/kindle_clock.conf
rm -f /usr/sbin/timelit-boot.sh
rm -rf /var/local/timelit
mntroot ro >/dev/null 2>&1 || true

say "removing the startup hook"
rm -f /mnt/us/scripts/startup/clock.sh

say "restoring the framework"
/sbin/start framework >/dev/null 2>&1 || true
/sbin/start x >/dev/null 2>&1 || true

say "done"
echo
echo "The Kindle menu should be back."
echo "The pages and scripts stay in /mnt/us/timelit, but a reboot will not"
echo "start the clock again. Run install.sh to bring it back."
echo "To remove everything:  rm -rf /mnt/us/timelit"
