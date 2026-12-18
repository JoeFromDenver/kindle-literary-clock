"""Build synthetic input_event files for testing the Kindle touch reader.

Each file is a sequence of 16-byte records, little-endian, exactly what the
kernel hands to a reader on 32-bit ARM:

    struct input_event { long sec; long usec; __u16 type; __u16 code; __s32 value; }

The reader consumes them through a FIFO, so a file is one gesture: press, move,
release. A hold is two files with a sleep between them.

    python3 gen_events.py <out-dir>
"""
import os
import struct
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "events"
os.makedirs(out, exist_ok=True)

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN_TOUCH, BTN_TOOL_FINGER = 330, 325
ABS_X, ABS_Y = 0, 1
ABS_MT_POSITION_X, ABS_MT_POSITION_Y, ABS_MT_TRACKING_ID = 53, 54, 57

t = [0]


def ev(typ, code, value):
    t[0] += 1000
    return struct.pack("<llHHi", 1797550000, t[0], typ, code, value)


def syn():
    return ev(EV_SYN, 0, 0)


def write(name, records):
    path = os.path.join(out, name)
    with open(path, "wb") as fh:
        fh.write(b"".join(records))
    print("%-22s %3d bytes" % (name, os.path.getsize(path)))


# --- cyttsp: Paperwhite 1, panel pixels, BTN_TOUCH -------------------------
def cyttsp_tap(x, y):
    return [ev(EV_KEY, BTN_TOUCH, 1), ev(EV_ABS, ABS_X, x), ev(EV_ABS, ABS_Y, y),
            syn(), ev(EV_KEY, BTN_TOUCH, 0), syn()]


write("cyttsp_tap_left.bin", cyttsp_tap(100, 500))
write("cyttsp_tap_right.bin", cyttsp_tap(700, 500))
write("cyttsp_tap_top.bin", cyttsp_tap(379, 50))
write("cyttsp_press.bin", [ev(EV_KEY, BTN_TOUCH, 1), ev(EV_ABS, ABS_X, 379),
                           ev(EV_ABS, ABS_Y, 500), syn()])
write("cyttsp_release.bin", [ev(EV_KEY, BTN_TOUCH, 0), syn()])

# --- zforce: Touch, 12-bit, MT tracking id, no BTN_TOUCH -------------------
def zforce_tap(x, y):
    return [ev(EV_ABS, ABS_MT_TRACKING_ID, 0), ev(EV_ABS, ABS_MT_POSITION_X, x),
            ev(EV_ABS, ABS_MT_POSITION_Y, y), syn(),
            ev(EV_ABS, ABS_MT_TRACKING_ID, -1), syn()]


write("zforce_tap_left.bin", zforce_tap(500, 2000))
write("zforce_tap_right.bin", zforce_tap(3500, 2000))
write("zforce_tap_top.bin", zforce_tap(2000, 200))
write("zforce_press.bin", [ev(EV_ABS, ABS_MT_TRACKING_ID, 0),
                           ev(EV_ABS, ABS_MT_POSITION_X, 2000),
                           ev(EV_ABS, ABS_MT_POSITION_Y, 2000), syn()])
write("zforce_release.bin", [ev(EV_ABS, ABS_MT_TRACKING_ID, -1), syn()])

# --- a driver that sends only BTN_TOOL_FINGER -----------------------------
write("finger_tap_left.bin", [ev(EV_KEY, BTN_TOOL_FINGER, 1), ev(EV_ABS, ABS_X, 100),
                              ev(EV_ABS, ABS_Y, 500), syn(),
                              ev(EV_KEY, BTN_TOOL_FINGER, 0), syn()])
