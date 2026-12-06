# Corpus tooling

Everything here regenerates `generator/data/litclock_annotated.csv` from scratch.

## Files

| file | what it does |
|---|---|
| `build.py` | reads the eight community corpora in `src/` and writes `litclock_merged.csv` |
| `timeparse.py` | finds clock times in prose and maps them to a minute of the day |
| `harvest.py` | downloads Project Gutenberg fiction and extracts clock-time sentences |
| `ia_harvest.py` | queries the Internet Archive full-text index for fiction |
| `gbooks.py` | queries the Google Books volumes feed for fiction snippets |
| `minute_campaign.py` | fills sparse minutes with `at H:MM` style queries |
| `merge.py` | dedupes the harvest against the corpus and writes `litclock_expanded.csv` |
| `validate.py` | checks a corpus file against what `generator/generate.py` expects |
| `report.py` | writes `CORPUS.md` |
| `histogram.py` | renders per-minute coverage as an HTML widget |
| `preview.py` | renders a sample of new passages as an HTML widget |

## Regenerating

```sh
python3 build.py                       # consolidate the community repos
python3 harvest.py --all --workers 20  # ~25k Gutenberg novels
python3 ia_harvest.py --sparse         # Internet Archive, per-minute sweep
python3 ia_harvest.py --sparse --below 12 --pages 4   # second pass on the tail
python3 gbooks.py --pages 3            # Google Books, phrase sweep
python3 minute_campaign.py --sparse    # Google Books, per-minute sweep
python3 merge.py                       # dedupe and rank
python3 validate.py litclock_expanded.csv
python3 report.py
```

`harvest.py` caches downloads in `gut/txt/`, so a re-run only re-extracts.
`--shard i --shards n` splits the book list across processes; four shards is
about right on a four-core box.

## Format

`HH:MM|time phrase|quote|title|author|flag`

`generate.py` splits each line on `|` and bolds the first occurrence of the time
phrase inside the quote, so a quote must not contain a pipe and the phrase
should appear verbatim. `validate.py` checks both.

Flags are `sfw`, `nsfw` or `unknown`. `--sfw` on the generator skips `nsfw`.

## Dedupe rules

1. A quote body is claimed by the highest-priority source that has it, and every
   minute that source files it under is kept. The upstream corpus deliberately
   files a passage under each minute it names, so *"between 12.21 and 12.22"*
   serves both 00:21 and 00:22.
2. Within one title, author and minute, near-duplicate bodies collapse by
   token-set similarity.
3. The same passage carried under two different title strings (a short story and
   its parent collection) collapses on a shared opening.

Bodies compare on a folded key: NFKD, case, punctuation, whitespace, HTML
entities and `<br/>` removed.
