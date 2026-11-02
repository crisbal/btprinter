"""Probe an X5h printer with query commands only. Sends nothing that prints or feeds."""

import asyncio
import sys
import time

from bleak import BleakClient, BleakScanner

NAME_PREFIX = "X5h-"
NOTIFY_CHARS = ["ae02", "ae04", "ae05", "ae3c"]
WRITE_CHAR = "ae01"


def uuid16(short: str) -> str:
    return f"0000{short}-0000-1000-8000-00805f9b34fb"


def crc8(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def frame(cmd: int, payload: bytes) -> bytes:
    return (
        bytes([0x51, 0x78, cmd, 0x00])
        + len(payload).to_bytes(2, "little")
        + payload
        + bytes([crc8(payload), 0xFF])
    )


QUERIES = [
    ("get_state A3", frame(0xA3, b"\x00")),
    ("get_info A8", frame(0xA8, b"\x00")),
    ("get_id BB", frame(0xBB, b"\x00")),
    ("get_state A3 again", frame(0xA3, b"\x00")),
]

t0 = time.monotonic()


def log(msg: str) -> None:
    print(f"[{time.monotonic() - t0:7.3f}] {msg}", flush=True)


def on_notify(short: str):
    def handler(_, data: bytearray) -> None:
        log(f"NOTIFY {short} {bytes(data).hex(' ')}  {bytes(data)!r}")

    return handler


async def main() -> None:
    assert crc8(b"\x35") == 0x8B, "CRC self-test failed"
    device = await BleakScanner.find_device_by_filter(
        lambda d, adv: (adv.local_name or d.name or "").startswith(NAME_PREFIX),
        timeout=15,
    )
    if device is None:
        sys.exit("printer not found")
    log(f"found {device.address} {device.name}")
    async with BleakClient(device, disconnected_callback=lambda _: log("DISCONNECTED (callback, also fires on a host close)"), timeout=30) as client:
        log(f"connected, mtu {client.mtu_size}")
        for short in NOTIFY_CHARS:
            try:
                await client.start_notify(uuid16(short), on_notify(short))
                log(f"subscribed {short}")
            except Exception as e:
                log(f"subscribe {short} failed: {e}")
        await asyncio.sleep(1.0)
        mode = sys.argv[1] if len(sys.argv) > 1 else "queries"
        if mode == "queries":
            steps = [(label, data, 8) for label, data in QUERIES]
        elif mode == "idle":
            steps = [("idle", None, 60)]
        elif mode == "poll":
            steps = [("get_state A3", frame(0xA3, b"\x00"), 2)] * 30
        elif mode == "battery":
            a3 = ("get_state A3", frame(0xA3, b"\x00"), 2)
            steps = [a3, ("get_battery BA", frame(0xBA, b"\x00"), 5)] + [a3] * 10
        else:
            sys.exit(f"unknown mode {mode}")
        for label, data, wait in steps:
            if not client.is_connected:
                break
            if data is not None:
                log(f"SEND {label}: {data.hex(' ')}")
                await client.write_gatt_char(uuid16(WRITE_CHAR), data, response=False)
            await asyncio.sleep(wait)
        await asyncio.sleep(1.0)
    log("disconnected")


asyncio.run(main())
