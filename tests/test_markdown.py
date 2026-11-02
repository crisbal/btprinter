from btprinter.markdown import markdown_blocks
from btprinter.protocol import WIDTH
from btprinter.render import (
    MARGIN,
    Block,
    Span,
    Style,
    layout,
    render_image,
    threshold,
)


def styles(text):
    return [(s.text, s.style) for s in markdown_blocks(text)[0].spans]


def test_inline_styles():
    spans = dict(styles("a **b** *c* ***d*** ~~e~~ `f`"))
    assert spans["b"].bold and not spans["b"].italic
    assert spans["c"].italic and not spans["c"].bold
    assert spans["d"].bold and spans["d"].italic
    assert spans["e"].strike
    assert spans["f"].mono


def test_heading_sizes():
    blocks = markdown_blocks("# A\n\n## B\n\n### C\n\n#### D\n\ntext", size=20)
    sizes = [b.spans[0].style.size for b in blocks]
    assert sizes == [40, 32, 26, 20, 20]
    assert all(b.spans[0].style.bold for b in blocks[:4])
    assert not blocks[4].spans[0].style.bold


def test_lists():
    blocks = markdown_blocks("- a\n  - b\n- c\n\n3. x\n4. y", size=20)
    assert [b.prefix[0].text for b in blocks] == ["• ", "• ", "• ", "3. ", "4. "]
    assert [b.indent for b in blocks] == [40, 80, 40, 40, 40]


def test_align_comments_switch_alignment():
    blocks = markdown_blocks("a\n\n<!-- align: center -->\nb\n\n<!-- align: right -->\nc", align="left")
    assert [b.align for b in blocks] == ["left", "center", "right"]


def test_rule_quote_code():
    blocks = markdown_blocks("---\n\n> q\n\n```\n  x  y\n```")
    assert blocks[0].kind == "rule"
    assert blocks[1].quote == 1 and blocks[1].indent > 0
    assert blocks[2].preformatted and blocks[2].spans[0].text == "  x  y"
    assert blocks[2].spans[0].style.mono


def test_link_prints_text_and_image_is_dropped():
    assert [t for t, _ in styles("[site](http://x) ![img](y.png)")] == ["site", " "]


def test_wrap_across_styles_fits_width():
    spans = [Span("word " * 10, Style()), Span("bold " * 10, Style(bold=True))]
    lines = layout(Block(spans), 300)
    assert len(lines) > 2
    assert all(line.width <= 300 for line in lines)
    assert any({r.style.bold for r in line.runs} == {False, True} for line in lines)


def test_mixed_size_line_takes_largest_height():
    small = layout(Block([Span("a", Style(size=20))]), 376)[0]
    mixed = layout(Block([Span("a ", Style(size=20)), Span("b", Style(size=40))]), 376)[0]
    assert mixed.height > small.height * 1.8


def black_columns(img):
    return [x for x in range(img.width) if any(img.getpixel((x, y)) == 0 for y in range(img.height))]


def test_center_alignment():
    left = black_columns(threshold(render_image([Block([Span("ab")], align="left")])))
    center = black_columns(threshold(render_image([Block([Span("ab")], align="center")])))
    assert left[0] < MARGIN + 3
    assert abs((center[0] + center[-1]) / 2 - WIDTH / 2) < 3


def test_strike_draws_a_line():
    plain = threshold(render_image([Block([Span("oooo", Style())])]))
    struck = threshold(render_image([Block([Span("oooo", Style(strike=True))])]))
    count = lambda img: img.histogram()[0]
    assert count(struck) > count(plain)
