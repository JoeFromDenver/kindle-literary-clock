# Touch

The clock takes the screen away from the Kindle framework, so it also has to
read the touchscreen itself. `clock/touch.sh` is the reader. It is one script
for every model we have tested, and the differences between models are confined
to a table and two small functions.

## Gestures

| Gesture | Result |
|---|---|
| Hold 3 s anywhere | Status page opens **while the finger is still down** |
| Tap the top zone on the status page | Back to the clock |
| Tap the bottom zone on the status page | Hand the screen to the Kindle framework |
| Tap the top strip | Frontlight on or off (Paperwhite only) |
| Tap the left third | Previous quote for this minute |
| Tap the right third | Next quote for this minute |

The status page opens on the hold, not on the release. Waiting for the release
means the user holds for three seconds with no feedback and only then sees the
screen change, so they cannot tell whether the press registered or how long to
keep holding. The screen changing is the signal to let go.

Both status-page zones flash black for a second before they act. An e-ink panel
cannot animate, so without the flash a tap looks like nothing happened.

## What differs between models

| Model | Node | Driver | Raw axis | Press signal |
|---|---|---|---|---|
| Paperwhite 1 | `event0` | `cyttsp` | panel pixels | `BTN_TOUCH` |
| Touch | `event3` | `zforce` | 0-4095 | `ABS_MT_TRACKING_ID` |

Three things vary, and each one silently breaks a reader written for the other
model:

- **The node.** On the Touch, `event0` is the audio beep generator, `event1` the
  headset and `event2` the home button. A reader on the wrong node blocks
  forever on a device that never sends a touch, which looks exactly like a
  reader that works. Find the touchscreen by name in `/proc/bus/input/devices`.
- **The axis.** `cyttsp` reports panel pixels; `zforce` reports 12-bit values.
  A zone test written in pixels never matches on the Touch.
- **The press signal.** `cyttsp` sends `BTN_TOUCH`; `zforce` sends the MT
  tracking id and no `BTN_TOUCH` at all. A reader that waits for `BTN_TOUCH 1`
  never arms on the Touch.

## Adding a model

1. Add a row to the table above.
2. Add its driver name to the pattern in `find_touch()`.
3. Add its raw axis maximum to `raw_max()`, or `0` if it reports pixels.

Nothing else should need to change. If it does, the abstraction is wrong and
should be fixed rather than special-cased.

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

## Bringing a reader up

Log the events that drive the state machine to a file. A log with tracking ids
and no `BTN_TOUCH` identifies the wrong signal in one round instead of five.
`evtest` is also on the device if a line-oriented stream is easier.

A healthy reader shows one process tree: the script, a `dd` blocked in
`evdev_read`, and a `hexdump` in `pipe_wait`. Five or six `sh touch.sh` entries
are the `$( )` and pipeline subshells, not five readers.
