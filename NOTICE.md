# Notice: what is whose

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

**The corpus is not distributed in this repository.** `generator/fetch-corpus.sh`
downloads it from the upstream project when you build the pages. That keeps the
copyright question where it belongs: with the people who collected the quotes,
and with the authors who wrote them.

The quotations remain the property of their authors and publishers. They are
reproduced only as short excerpts, in the same spirit as the original project: a
clock that tells the time with a sentence from a book.

## The three sample pages

`samples/` holds three rendered pages, included so you can see the output
without building anything. They are derived from the corpus above and carry the
same caveat.

## eventHandler

`clock/eventHandler.sh` is **eventHandler 0.2 by dos1**, from
[this MobileRead thread](https://www.mobileread.com/forums/showthread.php?t=198484).
It is licensed **GPLv3 or later**, not MIT. It is included unmodified so the
installer can put it in place on a Kindle that does not have it yet. If you
redistribute this repository, keep that file and this notice together.

## The font

`generator/fonts/Gelasio.ttf` and `Gelasio-Italic.ttf` are Gelasio, a
metric-compatible alternative to Georgia by Eben Sorkin, licensed under the SIL
Open Font License 1.1. The license text is in `generator/fonts/OFL.txt`.

## What this repository adds

The boot takeover through eventHandler, the daylight-saving fix, the ghosting
refresh, the page generator, and the documentation. Those are MIT, see LICENSE.

## Prior art worth reading

- [JohsEnevoldsen/literature-clock](https://github.com/JohsEnevoldsen/literature-clock):
  the web version and the corpus
- [vasilis/literary-clock](https://codeberg.org/vasilis/literary-clock): a Kindle
  fork with italics and cleaned-up entries
- [NiLuJe's Kindle hacks](https://www.mobileread.com/forums/showthread.php?t=225030):
  the jailbreak and USBNetwork packages
- [dos1's eventHandler](https://www.mobileread.com/forums/showthread.php?t=198484):
  the boot hook this build uses
