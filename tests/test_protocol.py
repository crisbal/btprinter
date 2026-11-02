from btprinter import protocol
from btprinter.render import Block, Span, Style, layout, load_font, pack_image, render_text
from PIL import Image


def test_crc8_known_values():
    assert protocol.crc8(b"\x35") == 0x8B
    assert protocol.crc8(bytes.fromhex("80bb")) == 0x9E
    assert protocol.crc8(bytes.fromhex("000e28")) == 0x0E


def test_frames_match_bytes_sent_to_printer():
    assert protocol.get_state().hex(" ") == "51 78 a3 00 01 00 00 00 ff"
    assert protocol.feed(128).hex(" ") == "51 78 a1 00 02 00 80 00 b6 ff"
    assert protocol.set_speed(8).hex(" ") == "51 78 bd 00 01 00 08 38 ff"
    assert protocol.set_quality().hex(" ") == "51 78 a4 00 01 00 32 9e ff"
    assert protocol.apply_energy().hex(" ") == "51 78 be 00 01 00 01 07 ff"


def test_parse_replies_from_printer():
    buf = bytearray(
        bytes.fromhex("51 78 a3 01 03 00 00 0e 28 0e ff")
        + bytes.fromhex("51 78 a8 01 0a 00 78 00 03 33 2e 30 2e 34 39 00 4f ff")
    )
    frames = protocol.parse_frames(buf)
    assert [f.cmd for f in frames] == [0xA3, 0xA8]
    assert protocol.Status.from_payload(frames[0].payload).ok
    assert protocol.parse_firmware(frames[1].payload) == "3.0.49"
    assert buf == b""


def test_parse_keeps_partial_frame():
    data = bytes.fromhex("51 78 a3 01 03 00 00 0e 28 0e ff")
    buf = bytearray(data[:5])
    assert protocol.parse_frames(buf) == []
    buf.extend(data[5:])
    assert len(protocol.parse_frames(buf)) == 1


def test_parse_skips_bad_crc():
    buf = bytearray(bytes.fromhex("51 78 a3 01 03 00 00 0e 28 00 ff 51 78 a3 01 03 00 00 0e 28 0e ff"))
    assert len(protocol.parse_frames(buf)) == 1


def test_flow_pause_frame():
    assert protocol.frame(protocol.CMD_FLOW, b"\x10", protocol.DIR_FROM_PRINTER).hex(" ") == "51 78 ae 01 01 00 10 70 ff"


def test_pack_bit_order_left_dot_is_low_bit():
    img = Image.new("1", (protocol.WIDTH, 1), 1)
    img.putpixel((0, 0), 0)
    img.putpixel((9, 0), 0)
    line = pack_image(img)[0]
    assert line[0] == 0x01 and line[1] == 0x02 and sum(line) == 3


def test_print_job_order():
    job = protocol.print_job([bytes(48)], energy=12000, feed_after=80)
    frames = protocol.parse_frames(bytearray(job))
    assert [f.cmd for f in frames] == [0xA4, 0xBD, 0xAF, 0xBE, 0xA9, 0xA6, 0xA2, 0xA2, 0xA6, 0xBD, 0xA1]
    assert frames[2].payload == (12000).to_bytes(2, "little")


def test_render_text_shape_and_wrap():
    lines = render_text("hello world " * 20)
    assert lines and all(len(l) == 48 for l in lines)
    assert any(any(l) for l in lines)
    lines = layout(Block([Span("x" * 200, Style())]), 376)
    assert len(lines) > 1 and all(line.width <= 376 for line in lines)


def test_bundled_fonts_load_and_differ():
    names = {
        load_font(bold=b, mono=m, italic=i).getname()
        for b in (False, True)
        for m in (False, True)
        for i in (False, True)
    }
    assert names == {
        ("DejaVu Sans", "Book"),
        ("DejaVu Sans", "Bold"),
        ("DejaVu Sans", "Oblique"),
        ("DejaVu Sans", "Bold Oblique"),
        ("DejaVu Sans Mono", "Book"),
        ("DejaVu Sans Mono", "Bold"),
    }


def test_mono_font_has_equal_widths():
    font = load_font(mono=True)
    assert font.getlength("iiii") == font.getlength("MMMM")


def test_status_fields_from_observed_replies():
    normal = protocol.Status.from_payload(bytes.fromhex("000e27"))
    assert normal.ok and normal.battery_voltage == 3.9 and normal.paper_sensor == 14
    no_paper = protocol.Status.from_payload(bytes.fromhex("011b27"))
    assert no_paper.paper_out and not no_paper.ok
