"""Turn text into printer lines."""

from importlib.resources import files

from PIL import Image, ImageDraw, ImageFont

from .protocol import BYTES_PER_LINE, WIDTH

DEFAULT_FONT_SIZE = 24
MARGIN = 4

# Bundled DejaVu fonts, so that output is the same on every machine.
FONTS = {
    (False, False): "DejaVuSans.ttf",
    (True, False): "DejaVuSans-Bold.ttf",
    (False, True): "DejaVuSansMono.ttf",
    (True, True): "DejaVuSansMono-Bold.ttf",
}


def bundled_font(bold: bool = False, mono: bool = False) -> str:
    return str(files(__package__) / "fonts" / FONTS[(bold, mono)])


def load_font(
    path: str | None = None,
    size: int = DEFAULT_FONT_SIZE,
    bold: bool = False,
    mono: bool = False,
) -> ImageFont.FreeTypeFont:
    """Load the font at `path`, or the bundled DejaVu font for the given style."""
    return ImageFont.truetype(path or bundled_font(bold, mono), size)


def pack_image(img: Image.Image) -> list[bytes]:
    """Pack a 384-dot wide 1-bit image. Leftmost dot is the low bit. 1 = black."""
    if img.width != WIDTH:
        raise ValueError(f"image must be {WIDTH} dots wide, got {img.width}")
    img = img.convert("1")
    lines = []
    for y in range(img.height):
        out = bytearray(BYTES_PER_LINE)
        for x in range(WIDTH):
            if img.getpixel((x, y)) == 0:
                out[x // 8] |= 1 << (x % 8)
        lines.append(bytes(out))
    return lines


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """Wrap each paragraph on word boundaries. A word that is too long is split."""
    out = []
    for paragraph in text.splitlines() or [""]:
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}" if line else word
            if font.getlength(candidate) <= width:
                line = candidate
                continue
            if line:
                out.append(line)
            while font.getlength(word) > width:
                cut = len(word)
                while cut > 1 and font.getlength(word[:cut]) > width:
                    cut -= 1
                out.append(word[:cut])
                word = word[cut:]
            line = word
        out.append(line)
    return out


def render_text(
    text: str,
    font_path: str | None = None,
    size: int = DEFAULT_FONT_SIZE,
    align: str = "left",
    bold: bool = False,
    mono: bool = False,
) -> list[bytes]:
    font = load_font(font_path, size, bold, mono)
    usable = WIDTH - 2 * MARGIN
    rows = wrap(text, font, usable)
    ascent, descent = font.getmetrics()
    line_height = ascent + descent
    img = Image.new("L", (WIDTH, line_height * len(rows)), 255)
    draw = ImageDraw.Draw(img)
    for i, row in enumerate(rows):
        width = font.getlength(row)
        if align == "center":
            x = (WIDTH - width) / 2
        elif align == "right":
            x = WIDTH - MARGIN - width
        else:
            x = MARGIN
        draw.text((x, i * line_height), row, fill=0, font=font)
    # Text needs a threshold, not dithering: anti-aliased edges become black or white.
    return pack_image(img.point(lambda v: 0 if v < 128 else 255, mode="1"))
