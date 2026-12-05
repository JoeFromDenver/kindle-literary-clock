# Models

The pages are drawn at the panel's native size, so the set has to match the
screen. The installer reads the framebuffer (`eips -i`) and picks
`images/<width>x<height>/` from the release, so you do not have to know your
panel size or choose anything.

| Model | Model no. | Panel | Firmware | Status |
|---|---|---|---|---|
| Kindle Paperwhite 1 (2012) | EY21 | 758x1024 | 5.4.4 | **tested**, the reference build |
| Kindle Touch (2011) | D01200 | 600x800 | 5.0 to 5.3.7 | in test |
| Kindle 4 (2011) | D01100 | 600x800 | 4.1.x | untested |
| Kindle Paperwhite 2 (2013) | DP75SDI | 758x1024 | 5.6.x | untested |
| Kindle Paperwhite 3 and later | — | 1072x1448 | 5.7+ | untested, needs a new set |

The model number is printed in faint grey on the back of the case, near the
bottom. It is the reliable way to identify an old Kindle when the Settings menu
does not say.

"Tested" means someone ran the install on that device and watched it work for a
day, not that it ought to work.

## If your panel has no set in the zip

The installer says so and stops before it copies anything:

```
!! no pages for 600x800 in .../images
```

Generate the set on your computer, then copy it into the zip folder:

```
cd generator
python3 generate.py --size 600x800 --out ../images/600x800
```

Re-run `install.sh`. It will find `images/600x800/` and use it.

## Adding a model to this table

Run the install, then send the model, the firmware, and the output of `eips -i`.
If the panel is new, generate its set and add it to the release so the next
person does not have to.
