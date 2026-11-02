import numpy as np
import pytest
from PIL import Image

from btprinter import dither as d
from btprinter.render import pack_image

FLAT = np.full((64, 384), 0.25)
METHODS = [
    d.pillow_floyd_steinberg,
    d.bayer,
    d.blue_noise_dither,
    d.halftone,
    *[lambda v, k=k: d.error_diffusion(v, k) for k in d.KERNELS if k != "atkinson"],
    lambda v: d.error_diffusion(v, noise=0.3),
]


@pytest.mark.parametrize("method", METHODS)
def test_flat_gray_keeps_its_level(method):
    black = method(FLAT)
    assert black.shape == FLAT.shape
    # 25% gray (dark) is about 75% black dots.
    assert black.mean() == pytest.approx(0.75, abs=0.06)


def test_atkinson_clips_shadows_and_highlights():
    assert d.error_diffusion(np.full((64, 384), 0.5), "atkinson").mean() == pytest.approx(0.5, abs=0.02)
    assert d.error_diffusion(np.full((64, 384), 0.1), "atkinson").all()
    assert not d.error_diffusion(np.full((64, 384), 0.9), "atkinson").any()


def test_blue_noise_is_a_permutation():
    m = d.blue_noise(16)
    assert sorted(m.ravel()) == pytest.approx((np.arange(256) + 0.5) / 256)


def test_prepare_scales_and_flattens_alpha():
    img = Image.new("RGBA", (100, 50), (0, 0, 0, 0))
    v = d.prepare(img)
    assert v.shape == (192, 384)
    assert v.min() == 1.0


def test_to_image_packs():
    black = np.zeros((2, 384), dtype=bool)
    black[0, 0] = True
    lines = pack_image(d.to_image(black))
    assert lines[0][0] == 1 and lines[1] == bytes(48)


def test_dither_image_rotates_landscape():
    img = Image.new("L", (300, 100), 128)
    img.paste(0, (0, 0, 10, 100))  # black bar on the left edge
    out = d.dither_image(img)
    assert out.size == (384, 1152)
    # Turned clockwise: the left edge is now the top.
    assert np.asarray(out)[:30].mean() < 0.05


def test_dither_image_keeps_portrait_and_no_rotate():
    assert d.dither_image(Image.new("L", (100, 200))).size == (384, 768)
    assert d.dither_image(Image.new("L", (300, 100)), rotate=False).size == (384, 128)


def test_dither_image_upright_preview():
    img = Image.new("L", (300, 100), 128)
    assert d.dither_image(img, upright=True).size == (1152, 384)
    assert d.dither_image(img, rotate=False, upright=True).size == (384, 128)


@pytest.mark.parametrize("method", d.METHODS)
def test_every_method_runs(method):
    assert d.dither_image(Image.new("L", (40, 40), 128), method=method).size == (384, 384)


def test_comparison_sheet_has_a_cell_per_method():
    sheet = d.comparison_sheet(Image.new("L", (40, 40), 128), gap=10, label_size=18)
    cells = len(d.METHODS) + 1
    cols = round(cells**0.5)
    assert sheet.width == cols * (384 + 10) + 10
    assert sheet.height == -(-cells // cols) * (384 + 24 + 10) + 10
