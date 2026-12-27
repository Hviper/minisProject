#!/usr/bin/env python3
"""Experiment: bottom-edge home swipe with configurable contact state/identity."""
import asyncio, sys, os
sys.path.insert(0, "/var/minis/skills/coredevice-toolkit/scripts")
from coredevice_session import CoreDeviceSession
from pymobiledevice3.remote.core_device import hid_service as H
from pymobiledevice3.remote.core_device.screen_capture_service import ScreenCaptureService

W, Hh = 1320.0, 2868.0
OUT = "/var/minis/workspace/cdtk/t"


def n(v, t):
    return int(round(v / t * 65535))


async def shot(sc, tag):
    r = await sc.capture_screenshot()
    img = r.get("image") or b""
    p = os.path.join(OUT, tag + ".png")
    open(p, "wb").write(img)
    return p


async def swipe(hid, y0, y1, state, x, dur, steps):
    xa = n(x, W)
    for i in range(steps + 1):
        t = i / steps
        y = int(round(n(y0, Hh) + (n(y1, Hh) - n(y0, Hh)) * t))
        await hid.send_touchscreen(state, xa, y, service_id=H.DIGITIZER_SURFACE_MAIN_TOUCHSCREEN)
        await asyncio.sleep(dur / steps)
    await hid.send_touchscreen(H.TOUCHSCREEN_STATE_RELEASE, xa, n(y1, Hh),
                               service_id=H.DIGITIZER_SURFACE_MAIN_TOUCHSCREEN)


async def main():
    state = int(sys.argv[1], 0) if len(sys.argv) > 1 else H.TOUCHSCREEN_STATE_CONTACT
    y0 = float(sys.argv[2]) if len(sys.argv) > 2 else 2860
    y1 = float(sys.argv[3]) if len(sys.argv) > 3 else 1300
    dur = float(sys.argv[4]) if len(sys.argv) > 4 else 0.25
    steps = int(sys.argv[5]) if len(sys.argv) > 5 else 14
    print(f"state=0x{state:02X} y {y0}->{y1} dur={dur} steps={steps}")
    async with CoreDeviceSession() as s:
        async with H.UniversalHIDServiceService(s.rsd) as hid:
            await swipe(hid, y0, y1, state, 660, dur, steps)
        await asyncio.sleep(1.6)
        async with ScreenCaptureService(s.rsd) as sc:
            print("shot:", await shot(sc, "exp"))

asyncio.run(main())
