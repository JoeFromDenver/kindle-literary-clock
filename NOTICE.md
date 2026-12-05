# Notice: what is whose

The code is MIT (see LICENSE). That covers the shell scripts, the installer, the
page generator, and the documentation.

It does not cover the quotations, the quote corpus, the pages generated from it,
or the font. Those are below.

## The idea and the original build

The literary clock is **Jaap Meijers'** idea. He published it as
["Literary Clock Made From E-reader"](https://www.instructables.com/id/Literary-Clock-Made-From-E-reader/)
on Instructables. Everything here descends from that build.

## The quotes

The quotations were crowdsourced by **The Guardian** for its literary clock
project: a
[call for quotes in 2013](https://www.theguardian.com/books/booksblog/2013/jul/03/guardian-literary-clock),
then a
[hunt for the missing minutes](https://www.theguardian.com/books/booksblog/2014/jun/26/literary-clock-help-us-find-quotes-for-the-missing-minutes)
in 2014. Readers sent in lines from books they were reading, each containing a
time of day.

The annotated corpus, one line per quote with the time phrase marked, is
maintained by other people:

- [JohsEnevoldsen/literature-clock](https://github.com/JohsEnevoldsen/literature-clock)
  (`litclock_annotated.csv`, the file this project reads)
- [vasilis/literary-clock](https://codeberg.org/vasilis/literary-clock), a
  Kindle-oriented fork with Dutch additions

`generator/data/litclock_annotated.csv` is a copy of that upstream file, and
`generator/data/herbert.csv` is a small set of Frank Herbert quotations added
for this build. The upstream corpus is published under
[CC BY-NC-SA 2.5](https://creativecommons.org/licenses/by-nc-sa/2.5/), and the
copy here is redistributed under the same terms: attribution, non-commercial,
share-alike. If you build on it, keep the attribution and the license.

The quotations themselves remain the property of their authors and publishers.
They are reproduced only as short excerpts, in the same spirit as the original
project: a clock that tells the time with a sentence from a book.

## The pages

`docs/samples/` holds three rendered pages, and the release asset
`kindle-clock.zip` holds all 3646. They are generated from the corpus above by
`generator/generate.py`, so they carry the same CC BY-NC-SA 2.5 terms as the
corpus.

## eventHandler

This repository does **not** ship dos1's `eventHandler`. The boot job is our own
upstart unit, `clock/kindle_clock.conf`, which is MIT like the rest of the code.

If the Kindle already has eventHandler installed, `install.sh` also drops a copy
of `clock.sh` in `/mnt/us/scripts/startup`, because that path survives a
firmware update. eventHandler itself is **eventHandler 0.2 by dos1**, from
[this MobileRead thread](https://www.mobileread.com/forums/showthread.php?t=198484),
licensed **GPLv3 or later**. It is not included here and is not required.

## The font

`generator/fonts/Gelasio.ttf` and `Gelasio-Italic.ttf` are Gelasio, a
metric-compatible alternative to Georgia by Eben Sorkin, licensed under the SIL
Open Font License 1.1. The license text is in `generator/fonts/OFL.txt`.

## What this repository adds

The boot takeover through an upstart job, the daylight-saving fix, the ghosting
refresh, the page generator, the Frank Herbert set, and the documentation. Those
are MIT, see LICENSE.

## Prior art worth reading

- [JohsEnevoldsen/literature-clock](https://github.com/JohsEnevoldsen/literature-clock):
  the web version and the corpus
- [vasilis/literary-clock](https://codeberg.org/vasilis/literary-clock): a Kindle
  fork with italics and cleaned-up entries
- [NiLuJe's Kindle hacks](https://www.mobileread.com/forums/showthread.php?t=225030):
  the jailbreak and USBNetwork packages
- [dos1's eventHandler](https://www.mobileread.com/forums/showthread.php?t=198484):
  an alternative boot hook, supported but not bundled
