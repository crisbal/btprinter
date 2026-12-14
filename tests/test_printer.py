"""Printer tests against a simulated X5h (no Bluetooth, no paper)."""

import asyncio
import time

import pytest

from btprinter import Printer, PrinterError, protocol
from btprinter import printer as printer_module


class FakeX5h:
    """Stands in for BleakClient. Prints `rate` lines per second and answers A3 only
    after it printed all earlier lines, like the real printer."""

    def __init__(self, printer, rate=4000.0, paper_out_after=None, disconnect_after=None,
                 drop_write=None, stuck=False):
        self.printer = printer
        self.rate = rate
        self.paper_out_after = paper_out_after
        self.disconnect_after = disconnect_after
        self.drop_write = drop_write  # index of a write to lose
        self.stuck = stuck  # reads everything as part of a broken frame
        self.zeros = 0  # zero bytes in a row while stuck
        self.is_connected = True
        self.mtu_size = 185
        self.buf = bytearray()
        self.writes = 0
        self.received = 0  # lines received
        self.clock = 0.0  # time when the print queue is empty
        self.max_queued = 0
        self.max_write = 0
        self.loop = asyncio.get_running_loop()

    def printed_at(self, t: float) -> int:
        return self.received - max(0, round((self.clock - t) * self.rate))

    async def write_gatt_char(self, char, data, response=False):
        index, self.writes = self.writes, self.writes + 1
        self.max_write = max(self.max_write, len(data))
        if index == self.drop_write:
            self.stuck = True
            return
        if self.stuck:
            # Like the real X5h: only a long run of zero bytes fills up the broken frame.
            for b in data:
                self.zeros = self.zeros + 1 if b == 0 else 0
            if self.zeros < 2000:
                return
            self.stuck, self.zeros = False, 0
            self.buf.clear()
            return
        self.buf.extend(data)
        for frame in protocol.parse_frames(self.buf):
            raw = protocol.frame(frame.cmd, frame.payload)
            self.handle(frame, protocol.frame_lines(raw))

    def handle(self, frame, lines):
        now = self.loop.time()
        if lines:
            self.received += lines
            self.clock = max(self.clock, now) + lines / self.rate
            self.max_queued = max(self.max_queued, self.received - self.printed_at(now))
            if self.disconnect_after and self.received >= self.disconnect_after and self.is_connected:
                self.is_connected = False
                self.loop.call_soon(self.printer._on_disconnect)
        elif frame.cmd == protocol.CMD_STATE and self.is_connected:
            done = max(self.clock, now)
            self.loop.call_at(done, self.reply)

    def reply(self):
        if not self.is_connected:
            return
        flags = 0
        if self.paper_out_after is not None and self.printed_at(self.loop.time()) >= self.paper_out_after:
            flags |= protocol.STATUS_PAPER_OUT
        payload = bytes([flags, 0x0E, 0x27])
        self.printer._on_notify(None, bytearray(protocol.frame(protocol.CMD_STATE, payload, protocol.DIR_FROM_PRINTER)))

    async def disconnect(self):
        self.is_connected = False


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(printer_module, "CHUNK_DELAY", 0.0)
    monkeypatch.setattr(printer_module, "GRAY_CHUNK_DELAY", 0.0)
    monkeypatch.setattr(printer_module, "REPLY_TIMEOUT", 0.3)
    monkeypatch.setattr(printer_module, "SEGMENT_TIMEOUT", 0.3)


def run(job, chunk_size=None, **fake):
    """Run `job(printer)` against a FakeX5h. Returns (fake, error or None)."""

    async def main():
        p = Printer()
        p._client = FakeX5h(p, **fake)
        if chunk_size:
            p.chunk_size = chunk_size
        try:
            await job(p)
            return p._client, None
        except PrinterError as e:
            return p._client, e

    return asyncio.run(main())


LINES = [bytes([0x0F] * 48)] * 1000  # short BF lines


def test_one_bit_job_stays_within_the_buffer():
    fake, error = run(lambda p: p.print_lines(LINES))
    assert error is None
    assert fake.received == len(LINES) + 1  # plus the blank first line
    limit = printer_module.SEGMENT_LINES * printer_module.SEGMENTS_IN_FLIGHT
    assert fake.max_queued <= limit


def test_gray_job_stays_within_the_buffer():
    fake, error = run(lambda p: p.print_gray_lines([bytes(192)] * 300))
    assert error is None
    assert fake.received == 300 + 16
    assert fake.max_queued <= protocol.GRAY_BLOCK_LINES * printer_module.GRAY_SEGMENTS_IN_FLIGHT


def test_paper_out_stops_the_job():
    fake, error = run(lambda p: p.print_lines(LINES), paper_out_after=150)
    assert error is not None and "No paper, or the lid is open" in str(error)
    assert fake.received < len(LINES)


def test_lost_connection_fails_fast():
    start = time.monotonic()
    fake, error = run(lambda p: p.print_lines(LINES), disconnect_after=300)
    assert error is not None and "connection lost" in str(error)
    assert time.monotonic() - start < printer_module.SEGMENT_TIMEOUT
    assert fake.received < len(LINES)


def test_lost_packet_aborts_and_resyncs():
    async def job(p):
        try:
            await p.print_lines(LINES)
        finally:
            job.after = await p.status()

    fake, error = run(job, drop_write=10)
    assert error is not None and "lost data" in str(error)
    assert job.after.ok  # the printer answers again after the resync


def test_unanswered_printer_is_resynced_before_a_job():
    fake, error = run(lambda p: p.print_lines(LINES[:50]), stuck=True)
    assert error is None
    assert fake.received == 51


def test_writes_respect_a_small_link():
    fake, error = run(lambda p: p.print_lines(LINES[:200]), chunk_size=20)
    assert error is None
    assert fake.max_write == 20
    assert fake.received == 201
