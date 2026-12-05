#!/usr/bin/env python
# Kindle literary clock: touch zones.
#
#   top strip      toggle the frontlight
#   left third     previous quote for this minute
#   right third    next quote for this minute
#
# Reads the touchscreen directly. The Kindle framework is stopped by clock.sh,
# so nothing else is reading /dev/input/event0.
#
# Python 2.7, because that is what the Kindle ships. It is the only Python in
# the project and it runs on the device; the page generator is Python 3 and
# runs on your computer.

import os
import select
import struct
import subprocess
import sys
import time

DEV = "/dev/input/event0"
CONF = "/mnt/us/timelit/clock.conf"
TIMELIT = "/mnt/us/timelit/timelit.sh"
PIDFILE = "/mnt/us/timelit/touch.pid"

W, H = 758, 1024
TOP_STRIP = 140
TAP_MAX = 1.0          # seconds; longer is a press, not a tap

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN_TOUCH = 330
ABS_X, ABS_Y = 0, 1
ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 53, 54
ABS_MT_TRACKING_ID = 57


def read_conf():
    d = {}
    try:
        for line in open(CONF):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip()
    except IOError:
        pass
    return d


def lipc_get(prop):
    try:
        return subprocess.check_output(
            ["lipc-get-prop", "com.lab126.powerd", prop]).strip()
    except Exception:
        return ""


def lipc_set(prop, val):
    try:
        subprocess.call(["lipc-set-prop", "com.lab126.powerd", prop, str(val)])
    except Exception:
        pass


def toggle_light():
    conf = read_conf()
    on = int(conf.get("FL_INTENSITY", "8"))
    try:
        cur = int(lipc_get("flIntensity"))
    except ValueError:
        cur = 0
    lipc_set("flIntensity", 0 if cur > 0 else on)


def draw(mode):
    try:
        subprocess.call(["sh", TIMELIT, mode])
    except Exception:
        pass


def tap(x, y):
    if y < TOP_STRIP:
        log("zone top -> light")
        toggle_light()
    elif x < W / 3:
        log("zone left -> prev")
        draw("prev")
    elif x > 2 * W / 3:
        log("zone right -> next")
        draw("next")
    else:
        log("zone middle -> nothing")


def already_running():
    try:
        pid = int(open(PIDFILE).read().strip())
    except (IOError, ValueError):
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def log(msg):
    try:
        f = open("/mnt/us/timelit/touch.log", "a")
        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
        f.close()
    except IOError:
        pass


def screen_size():
    """Ask the framebuffer, so the zones fit whatever panel this is."""
    try:
        out = subprocess.check_output(["eips", "-i"])
        w = h = 0
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("xres:"):
                w = int(line.split(":")[1])
            elif line.startswith("yres:"):
                h = int(line.split(":")[1])
        if w and h:
            return w, h
    except Exception:
        pass
    return 758, 1024


def main():
    global W, H, TOP_STRIP
    W, H = screen_size()
    TOP_STRIP = int(round(140 * H / 1024.0))

    if already_running():
        return 0
    open(PIDFILE, "w").write(str(os.getpid()))

    try:
        fd = os.open(DEV, os.O_RDONLY)
    except OSError:
        log("cannot open %s" % DEV)
        return 1

    log("touch reader up, pid %d" % os.getpid())

    x = y = 0
    down = 0.0
    while True:
        try:
            r, _, _ = select.select([fd], [], [], 5)
        except select.error:
            continue
        if not r:
            continue
        data = os.read(fd, 16)
        if len(data) != 16:
            continue
        _, _, typ, code, val = struct.unpack("llHHi", data)

        if typ == EV_ABS:
            if code in (ABS_X, ABS_MT_POSITION_X):
                x = val
            elif code in (ABS_Y, ABS_MT_POSITION_Y):
                y = val
        elif typ == EV_KEY and code == BTN_TOUCH:
            if val == 1:
                down = time.time()
            elif val == 0 and down:
                held = time.time() - down
                down = 0.0
                if held < TAP_MAX:
                    log("tap %d,%d held %.2fs" % (x, y, held))
                    tap(x, y)
                else:
                    log("press %d,%d held %.2fs" % (x, y, held))


if __name__ == "__main__":
    sys.exit(main())
