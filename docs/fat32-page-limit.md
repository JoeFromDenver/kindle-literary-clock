# The FAT32 page limit, and why the pages are split by hour

## The symptom

Both test Kindles stopped partway through a page install with
`No space left on device`, while `df` showed free space:

| Device | Free at failure | Pages in `metadata/` | Directory size |
|---|---|---|---|
| Paperwhite 1 | 625 MB | 21,844 | 2,097,152 bytes |
| Kindle Touch | 2.4 GB | 21,844 | 2,097,152 bytes |

The failure is not free clusters. It is directory entries.

## The limit

A FAT32 directory is a file of 32-byte entries, and its maximum size is
2^21 bytes, or 65,536 entries (Microsoft FAT specification, section 6.4).
Each long filename takes one entry per 13 characters, plus one entry for the
8.3 short name. A page is named `quote_HHMM_N_credits.png`, which is 24 to 26
characters, so it takes three entries: two long-name entries and one short
entry.

65,536 entries, minus `.` and `..`, minus the end marker, divided by three,
is 21,844 files. That is exactly the count on both devices, and the directory
is exactly 2 MB. The next file needs three entries and there are not three
left, so the copy fails with ENOSPC even though the volume has gigabytes free.

The earlier estimate of "roughly 16,000" assumed four entries per file. Four
entries is the 27-39 character case; the current names never reach it (the
largest quote index is 407).

## The fix

The pages are split into 24 hour directories, `00/` through `23/`, both in the
release and on the device. Each directory holds about 1,274 pages, far below
21,844, and the whole set fits with room for a much larger corpus.

`clock/timelit.sh` already finds pages with `find`, which recurses, so the
clock needs no change. `install.sh` now:

- finds the source pages with `find`, so a flat or split source works;
- replaces the old set with `rm -rf metadata` and recreates the 24 hour
  directories;
- copies each page into the directory named by its hour;
- counts with `find`, because `ls metadata/*.png` returns 0 once the pages are
  in subdirectories.

`install.sh --no-pages` installs the scripts and the boot job without touching
the page set. The app uses it when it streams the pages itself, which is the
only way to install the full set on a Paperwhite 1: the device cannot hold the
source set and the target set at the same time.

## Verifying a device

```sh
ls -ld /mnt/us/timelit/images/metadata          # small, not 2097152
find /mnt/us/timelit/images/metadata -maxdepth 1 -type d | wc -l   # 25
find /mnt/us/timelit/images/metadata -type f -name '*.png' | wc -l # page count
find /mnt/us/timelit/images/metadata -maxdepth 1 -type f -name '*.png' | wc -l # 0
```

`find` over 21,844 entries takes about 4.5 s on a Paperwhite 1, so the clock's
once-a-minute lookup stays inside its 55 s tick.

## What this does not fix

The Paperwhite 1 has 1.3 GB of user partition. The 758x1024 set is 868 MB, so
the source set and the target set cannot both live on the device. The release
zip is split, but the installer still copies from `images/` to `metadata/`.
For the Paperwhite, stream the pages from the host into `metadata/HH/` and run
`install.sh --no-pages`. The app does this; the shell installer does not.
