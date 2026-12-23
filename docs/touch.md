# Touch

The clock takes the screen away from the Kindle framework, so it also has to
read the touchscreen itself. `clock/touch.sh` is the reader. It is one script
for every model we have tested, and the differences between models are confined
to a table and two small functions.

## Gestures

| Gesture | Result |
|---|---|
| Hold 3 s anywhere on the clock | Status page opens **while the finger is still down** |
| Tap the minus or plus button on the status page | Frontlight down or up, redrawn in place |
| Tap anywhere else on the status page | Back to the clock |
| Hold 2 s on the status page, then let go | Power the device off |
| Hold 6 s anywhere | Hand the screen to the Kindle framework |
| Tap the top strip | Frontlight on or off (Paperwhite only) |
| Tap the left third | Previous quote for this minute |
| Tap the right third | Next quote for this minute |

The status page opens on the hold, not on the release. Waiting for the release
means the user holds for three seconds with no feedback and only then sees the
screen change, so they cannot tell whether the press registered or how long to
keep holding. The screen changing is the signal to let go.

**The status page is one target, not two zones.** Splitting it into a top and a
bottom zone makes the user aim at a strip and then wait for a flash to learn
whether they hit it. A tap anywhere returns to the clock, and the page appearing
is the feedback, so there is no flash and no delay.

**The status page's hold flashes at two seconds, and the release acts.** A hold
with no feedback feels broken, so the panel goes black at the threshold and the
page comes back while the finger is still down. Letting go then powers the device
off; holding on to six seconds hands the screen to the framework instead, so both
actions share one press. The three controls are printed on the page as a legend,
because nothing else tells the user they exist.

## What differs between models

| Model | Node | Driver | Raw axis | Press signal |
|---|---|---|---|---|
| Paperwhite 1 | `event0` | `cyttsp` | panel pixels | `BTN_TOUCH` |
| Touch | `event3` | `zforce` | 0-4095 | `ABS_MT_TRACKING_ID` |

Four things vary, and each one silently breaks a reader written for the other
model:

- **The node.** On the Touch, `event0` is the audio beep generator, `event1` the
  headset and `event2` the home button. A reader on the wrong node blocks
  forever on a device that never sends a touch, which looks exactly like a
  reader that works.
- **The axis.** `cyttsp` reports panel pixels; `zforce` reports 12-bit values.
  A zone test written in pixels never matches on the Touch.
- **The coordinate codes.** Multi-touch drivers send `ABS_MT_POSITION_X/Y`
  (53/54); the older single-touch ones send `ABS_X/Y` (0/1). The reader accepts
  both.
- **The press signal.** `cyttsp` sends `BTN_TOUCH`; `zforce` sends the MT
  tracking id and no `BTN_TOUCH` at all. A reader that waits for `BTN_TOUCH 1`
  never arms on the Touch.

## Finding the node

**By capability, not by driver name.** A name allowlist (`zforce|cyttsp`)
silently finds nothing on the next model, and the reader then falls back to
`event0`, which on a Touch is the beep generator: the process is alive, `dd`
blocks forever, and it looks exactly like a working reader. Pick the device
whose `B: ABS=` bitmask carries a position axis instead: `ABS_MT_POSITION_X`
(53) for multi-touch, `ABS_X` (0) for the older single-touch drivers, preferring
53 when both are present.

**The bitmask word width follows the kernel, and that is the trap.**
`/proc/bus/input/devices` prints the mask as hex words most-significant first,
8 hex digits per word on 32-bit ARM and 16 on 64-bit. Bit 53 is therefore in the
*second* word on a Kindle and the *first* on a 64-bit host, so a parser that
assumes one width reads the wrong bit and finds nothing. Concatenate the words
into one string and index from the right: bit `b` sits at character
`len - int(b/4)`, and the bit within that hex digit is `b % 4`. That is
width-independent.

The Paperwhite 1 prints `B: ABS=2608000 3`, which concatenates to `26080003`:
bit 0 is the last character, `3`, so `ABS_X` is present and bit 53 is not. The
Touch prints a mask with bit 53 set. Both are found by the same function.

Take the driver name from `/sys/class/input/eventN/device/name` afterwards, so it
always belongs to the device that was chosen.

## Scaling the axis

`raw_max()` maps the driver name to its axis maximum, and `0` means the driver
already reports panel pixels. A driver with no entry falls back to 4095 when the
value is larger than the panel, because a raw value passed through as pixels
puts every tap in the bottom strip. The result only has to be right to a third
of the panel, which is the width of a zone.

## Adding a model

1. Add a row to the table above.
2. Add its raw axis maximum to `raw_max()`, or `0` if it reports pixels.

Nothing else should need to change: the node is found by capability, both
coordinate code pairs are accepted, and any of the three press signals arms the
state machine. If a new model needs more than a `raw_max()` entry, the
abstraction is wrong and should be fixed rather than special-cased.

## Reading the device

`input_event` is 16 bytes on 32-bit ARM: `sec`, `usec`, `type | code << 16`,
`value`. Busybox `hexdump -e '4/4 "%d " "\n"'` prints those four words as
decimals and the shell splits the packed word with `type=$((tc & 65535))` and
`code=$((tc >> 16))`.

**Hold the device open for the life of the reader.** `dd if=$DEV bs=16 count=1`
per event opens and closes the node each time, and everything that arrives in
the gap is lost. That is how the release after a two-second screen draw went
missing and left the reader convinced a finger was still down, so every later
tap was ignored while the process still looked healthy. Open once with
`exec 3< "$DEV"` and read with `dd bs=16 count=1 <&3`.

**The hold timer is a subshell, so it cannot set the reader's variables.** Keep
the state in files (`/tmp/touch.state`, `/tmp/touch.down`, `/tmp/touch.shown`)
and have the timer check `down` before acting. Set a `shown` flag when the timer
opens the page and have the release consume it, or the release immediately
closes the page it just opened.

**Bind the timer to the press that armed it.** A timer that only asks "is a
finger down" fires inside the *next* press: tap, then press again within three
seconds, and the first tap's timer sees a finger down and opens the status page
for a tap. On the status page the same race hands the screen to the framework,
because the 2 s launch timer from the tap that returned to the clock fires
inside the next press. Bump a sequence number on every press, write it to
`/tmp/touch.seq`, and have the timer give up when the file no longer holds its
own number. Both races are checks 7 and 10 in the harness.

## Testing without a finger

The reader takes two environment overrides, `TOUCH_DEV` and
`TOUCH_NAME_OVERRIDE`, so it can be pointed at a FIFO of synthetic events. That
exercises the whole state machine, timers included, on the real device:

```
mkfifo /tmp/ev
TOUCH_DEV=/tmp/ev TOUCH_NAME_OVERRIDE=cyttsp sh /mnt/us/timelit/touch.sh &
exec 4> /tmp/ev
cat /tmp/tap_left.bin >&4      # press, move, release
```

The name has to be given as well, because a FIFO has no sysfs entry to read it
from, and it is what selects the axis maximum. Stop the clock first: the reader
holds a lock, so a second copy exits immediately. Build the event files on a
host with `struct.pack("<llHHi", sec, usec, type, code, value)` and copy them
over; do not try to write little-endian 32-bit words with `printf` on the device.

`scripts/gen_events.py` builds the files and `scripts/test-touch.sh` drives the
whole run:

```
python3 scripts/gen_events.py events
scp -r events test-touch.sh root@<kindle>:/tmp/
ssh root@<kindle> 'sh /tmp/test-touch.sh cyttsp /tmp/events'
```

It reports ten checks: the node, driver and axis the reader detected, that it
is blocked in `evdev_read` on that node, a tap on each third, the frontlight
strip, the hold that opens the status page, the release that leaves it up, the
tap that returns to the clock, a driver that sends `BTN_TOOL_FINGER` instead of
`BTN_TOUCH`, and the two timer races: a tap followed by a press must not open
the status page, and a tap on the clock must not launch the Kindle menu. Both
models pass all ten.

**Kill the reader tree before each phase, not just the process you started.**
The reader detaches with `setsid`, so stopping the clock job leaves it running,
and a surviving `dd` steals events from the next reader on the same FIFO. The
harness kills by PID over `/proc` and clears the lock between phases for that
reason. Match the full path when you do it: a helper called `test_touch.sh` in
the same ssh command line matches a bare `*touch.sh*` and kills the session
before it prints anything.

## Bringing a reader up

Log the events that drive the state machine to a file. A log with tracking ids
and no `BTN_TOUCH` identifies the wrong signal in one round instead of five.
`evtest` is also on the Touch if a line-oriented stream is easier.

A healthy reader shows one process tree: the script, a `dd` blocked in
`evdev_read`, and a `hexdump` in `pipe_wait`. Five or six `sh touch.sh` entries
are the `$( )` and pipeline subshells, not five readers.
