"""Poll A3 (state) and A8 (info) and log every reply. Prints nothing on paper.

If the printer drops the link, log it and connect again.

Usage: observe.py [SECONDS] [INTERVAL]
"""

import asyncio
import sys
import time

from btprinter import Printer, PrinterError, protocol


def log(msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


async def main(duration: float, interval: float) -> None:
    t0 = time.monotonic()
    last: dict[str, str] = {}
    while time.monotonic() - t0 < duration:
        try:
            async with Printer() as p:
                log("CONNECTED")
                while time.monotonic() - t0 < duration:
                    for name, req, cmd in (
                        ("A3", protocol.get_state(), protocol.CMD_STATE),
                        ("A8", protocol.get_info(), protocol.CMD_INFO),
                    ):
                        frame = await p._query(req, cmd, 5.0)
                        payload = frame.payload.hex(" ")
                        mark = "" if last.get(name) == payload else "  <- changed"
                        last[name] = payload
                        log(f"{name} {payload}{mark}")
                    await asyncio.sleep(interval)
        except (PrinterError, OSError, TimeoutError, Exception) as e:
            log(f"DISCONNECTED ({type(e).__name__}: {e})")
            await asyncio.sleep(1)


if __name__ == "__main__":
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 60
    interval = float(sys.argv[2]) if len(sys.argv) > 2 else 1
    asyncio.run(main(duration, interval))
