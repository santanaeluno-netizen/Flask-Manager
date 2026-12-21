from dataclasses import replace

import pytest
from PIL import Image, ImageDraw, ImageFont

from config.settings import Reader, Region
from core.session_manager import Target
from vision.calibration import crop, relative
from vision.capture import inspect, sample_window
from vision.numeric_reader import locate, parse_numbers, read
from vision.orb_reader import calibrated, raw_level


@pytest.mark.parametrize("text, maximum, expected", [
    ("Life: 1,250 / 2,500", None, 50), ("Maná: 780/1200", None, 65),
    ("0/100", None, 0), ("500", 1000, 50), ("500", None, None),
    ("1200/900", None, None), ("0/0", None, None), ("20%", 100, None),
    ("20/100 15/15", 100, None), ("20/100 / 15", None, None),
    ("1 200 / 2 400", None, 50), ("1.20 / 200", None, None),
])
def test_strict_numeric_recognition(text, maximum, expected):
    assert parse_numbers(text, maximum) == expected


def text_image(text):
    image = Image.new("RGB", (275, 66), "#202520")
    ImageDraw.Draw(image).text((12, 8), text, font=ImageFont.load_default(size=34), fill="white")
    return image


def orb_image(kind, level):
    image = Image.new("RGB", (150, 150), "#222222")
    color = "#a22339" if kind == "life" else "#245ca7"
    if level:
        ImageDraw.Draw(image).rectangle((0, round(150 * (1 - level)), 149, 149), fill=color)
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).ellipse((0, 0, 149, 149), fill=255)
    background = Image.new("RGB", image.size, "#822226")
    background.paste(image, (0, 0), mask)
    return background


@pytest.mark.parametrize("kind, level", [("life", 0.58), ("mana", 0.27), ("life", 1)])
def test_elliptical_coverage_and_mapping(kind, level):
    assert raw_level(orb_image(kind, level), kind) == pytest.approx(level, abs=0.06)
    assert calibrated(0.55, 0.1, 1) == pytest.approx(50)
    assert raw_level(orb_image(kind, 0), kind) is None


def test_tesseract_real_subprocess_and_auto_fallback():
    executable = locate()
    if not executable:
        pytest.skip("Tesseract no está instalado")
    image = text_image("300 / 1200")
    assert read(image, executable=executable) == (25, "")
    assert read(text_image("300"), 1200, executable) == (25, "")
    text, orb = Region(0, 0, 0.5, 0.5), Region(0.5, 0.5, 0.5, 0.5)
    images = {text: text_image("300"), orb: orb_image("mana", 0.3)}
    options = Reader(text_region=text, orb_region=orb)
    result = inspect("mana", options, images.__getitem__, executable)
    assert result.detail == "Esfera" and result.percent == pytest.approx(30, abs=6)
    assert inspect("mana", replace(options, method="ocr"), images.__getitem__, executable).percent is None


def test_relative_calibration_reverses_drag_and_scales_crop():
    region = relative(400, 300, 200, 180, 1000, 600)
    assert region.pixels(1000, 600) == (200, 180, 200, 120)
    assert region.pixels(2000, 1200) == (400, 360, 400, 240)
    assert crop(Image.new("RGB", (1000, 600)), region).size == (200, 120)
    with pytest.raises(ValueError):
        relative(-6, -3, 0, 0, 100, 100)


class FakeWindow:
    def is_foreground(self, target):
        return True

    def foreground_bounds(self, target):
        return target.bounds


def test_capture_error_and_unfocused_sampling():
    target = Target(88, 201, (-1000, 10, 150, 150))
    window = FakeWindow()
    region = Region(0, 0, 1, 1)
    options = {"life": Reader("orb", orb_region=region)}
    calls = []

    def capture(bounds, area):
        calls.append((bounds, area))
        return orb_image("life", 0.7)

    sample = sample_window(window, target, options, None, capture)
    assert sample.life == pytest.approx(70, abs=5)
    assert sample.mana is None and calls == [(target.bounds, region)]
    window.foreground_bounds = lambda _: None
    assert sample_window(window, target, options, None, capture).error

    window.foreground_bounds = lambda target: target.bounds

    def broken(*_):
        raise OSError("captura rota")

    assert "captura rota" in sample_window(window, target, options, None, broken).error
    window.is_foreground = lambda _: False
    assert "foco" in sample_window(window, target, options, None, capture).error


def test_grab_requests_only_calibrated_region_on_negative_monitor(monkeypatch):
    import mss

    from vision.capture import grab

    class FakeMSS:
        monitors = [{"left": -1600, "top": -100, "width": 3600, "height": 1200}]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def grab(self, spec):
            from types import SimpleNamespace

            assert spec == {"left": -990, "top": 25, "width": 20, "height": 25}
            return SimpleNamespace(size=(20, 25), rgb=b"\xff" * (20 * 25 * 3))

    monkeypatch.setattr(mss, "MSS", FakeMSS)
    image = grab((-1000, 0, 100, 100), Region(0.1, 0.25, 0.2, 0.25))
    assert image.size == (20, 25)
    with pytest.raises(OSError, match="fuera"):
        grab((-1700, 0, 100, 100))


def test_capture_is_skipped_when_overlay_intersects_the_requested_region():
    target = Target(88, 201, (0, 0, 150, 150))
    window = FakeWindow()
    region = Region(0, 0, 1, 1)
    window.capture_blocked = lambda *_: True

    def forbidden(*_):
        pytest.fail("Se intentaron leer píxeles del indicador.")

    sample = sample_window(window, target, {"life": Reader("orb", orb_region=region)}, None, forbidden)
    assert "indicador" in sample.error
    assert sample.life is None
