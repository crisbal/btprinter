import numpy as np
from PIL import Image

from btprinter import gray, protocol


def test_pack_gray_line_left_dot_in_low_nibble():
    levels = [0] * 384
    levels[0], levels[1] = 0xF, 0x4
    line = protocol.pack_gray_line(levels)
    assert len(line) == 192 and line[0] == 0x4F and sum(line[1:]) == 0


def test_quantize_uses_only_printable_levels():
    v = np.tile(np.linspace(0, 1, 384), (8, 1))
    for dither in (True, False):
        levels = gray.quantize(v, dither)
        assert set(np.unique(levels)) <= set(gray.LEVELS.tolist())
        assert levels[0, 0] == 15 and levels[0, -1] == 0


def test_gray_job_frames_order_and_blocks():
    lines = [bytes(192)] * 25
    frames = protocol.gray_job_frames(lines, energy=4715, feed_after=80)
    cmds = [f[2] for f in frames]
    assert cmds[:4] == [0xA4, 0xAF, 0xBE, 0xBD]
    assert frames[2][6:8] == b"\x00\x01"
    blocks = [f for f in frames if f[2] == protocol.CMD_GRAY_BLOCK]
    assert sum(protocol.frame_lines(f) for f in blocks) == 16 + 25
    assert [protocol.frame_lines(f) for f in blocks] == [10, 10, 10, 10, 1]
    assert cmds[-2:] == [0xBD, 0xA1]


def test_gray_block_decodes_with_lzo():
    import lzallright

    raw = bytes(range(256)) * 15
    block = protocol.gray_block(raw)
    raw_len = int.from_bytes(block[6:8], "little")
    packed_len = int.from_bytes(block[8:10], "little")
    packed = block[10 : 10 + packed_len]
    assert raw_len == len(raw) and len(block) == 10 + packed_len + 2
    assert lzallright.LZOCompressor.decompress(packed, output_size_hint=raw_len) == raw


def test_gray_levels_rotates_landscape():
    img = Image.new("L", (800, 400), 128)
    assert gray.turned(img)
    levels = gray.gray_levels(img, mode="gray-flat")
    assert levels.shape[1] == 384 and levels.shape[0] == 768


def test_calibration_strips_have_printer_line_sizes():
    from btprinter import calibrate

    assert all(len(line) == 48 for line in calibrate.energy_row("10000/32"))
    ramp = calibrate.gray_ramp("gray 4715")
    assert ramp and all(len(line) == 192 for line in ramp)
