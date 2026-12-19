#!/bin/sh
# Kindle literary clock: boot guard.
#
# The upstart job runs this instead of clock.sh directly. Everything the clock
# needs lives on /mnt/us, the FAT user partition: the scripts, the pages, the
# splash. When that partition does not mount, the job's exec has nothing to run
# and the device sits on the boot splash, associated with Wi-Fi, with no sshd
# and no clock, and nothing on the screen says why. A dirty FAT from a power cut
# is the usual cause.
#
# So: wait for the mount, try to mount it ourselves if the framework's fsp did
# not, and if it still is not there, draw the splash with a notice band and log
# the reason. Then keep retrying, so a partition that comes back (a cable, an
# fsck) starts the clock without a reboot.
#
# This file lives on the system partition, not on /mnt/us, which is the whole
# point: it has to run when /mnt/us is missing.

LOG=/var/local/timelit-boot.log

# Keep the log from growing without bound. The clock writes little, but a device
# that cannot mount its user partition retries forever.
if [ -f "$LOG" ] && [ "$(wc -c < "$LOG" 2>/dev/null)" -gt 65536 ] 2>/dev/null; then
	mv -f "$LOG" "$LOG.1"
fi

exec >> "$LOG" 2>&1
echo "--- $(date) boot guard ---"

EIPS=/usr/sbin/eips
[ -x "$EIPS" ] || EIPS=/sbin/eips

mounted() { grep -q " /mnt/us " /proc/mounts; }

# The framework's fsp mounts the loop device at /mnt/base-us and puts a FUSE
# layer on /mnt/us. Give it a moment first: on a cold boot the USB partition is
# not mounted yet when the job starts.
i=0
while [ $i -lt 30 ]; do
	mounted && break
	sleep 1
	i=$((i+1))
done

# If fsp did not manage it, a plain vfat mount is enough for the clock, which
# only reads and writes files. The user partition is mmcblk0p4 on every K5
# device, and the loop device only exists while fsp has it mounted.
if ! mounted; then
	echo "no /mnt/us after ${i}s; trying a direct vfat mount"
	[ -d /mnt/base-us ] || mkdir -p /mnt/base-us
	/bin/mount -t vfat -o rw,noatime,utf8 /dev/mmcblk0p4 /mnt/us 2>&1
	sleep 1
fi

if mounted; then
	echo "/mnt/us is mounted; starting the clock"
	exec /bin/sh /mnt/us/timelit/clock.sh
fi

# Still nothing. Draw the notice from copies on the system partition, because
# the splash and the band normally live on the partition that is missing.
echo "still no /mnt/us; drawing the notice"
[ -f /var/local/timelit/splash.png ] && $EIPS -f -g /var/local/timelit/splash.png
[ -f /var/local/timelit/nomount.png ] && $EIPS -g /var/local/timelit/nomount.png

while :; do
	sleep 30
	if mounted; then
		echo "$(date) /mnt/us came back; starting the clock"
		exec /bin/sh /mnt/us/timelit/clock.sh
	fi
	/bin/mount -t vfat -o rw,noatime,utf8 /dev/mmcblk0p4 /mnt/us 2>/dev/null
done
