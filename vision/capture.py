from dataclasses import dataclass

from core.session_manager import Sample
from vision import numeric_reader, orb_reader


@dataclass(frozen=True)
class Reading:
    percent: float | None
    detail: str
    level: float | None = None


def inspect(resource, settings, get_image, executable=None, cancel=None):
    note = "Región de texto sin calibrar."
    if settings.method != "orb" and settings.text_region:
        value, note = numeric_reader.read_detail(get_image(settings.text_region), settings.maximum, executable, cancel, resource)
        if value is not None:
            return Reading(value, f"OCR · {note}")
    if settings.method != "ocr" and settings.orb_region:
        level = orb_reader.raw_level(get_image(settings.orb_region), resource)
        percent = orb_reader.calibrated(level, settings.empty, settings.full)
        return Reading(percent, "Esfera" if percent is not None else "Esfera sin señal fiable.", level)
    if settings.method == "orb":
        note = "Región de esfera sin calibrar."
    elif settings.method == "auto":
        note += " Región de esfera sin calibrar."
    return Reading(None, note)


def grab(bounds, region=None):
    import mss
    from PIL import Image

    if bounds is None:
        raise OSError("La ventana está minimizada o no tiene área visible.")
    left, top, width, height = bounds
    if region is not None:
        x, y, width, height = region.pixels(width, height)
        left, top = left + x, top + y
    if min(width, height) < 2:
        raise OSError("Región demasiado pequeña para capturar.")
    with mss.MSS() as screen:
        desktop = screen.monitors[0]
        if (left < desktop["left"] or top < desktop["top"]
                or left + width > desktop["left"] + desktop["width"]
                or top + height > desktop["top"] + desktop["height"]):
            raise OSError("La región queda fuera del escritorio visible.")
        shot = screen.grab({"left": left, "top": top, "width": width, "height": height})
        return Image.frombytes("RGB", shot.size, shot.rgb)


def sample_window(window, target, readers, executable, capture=grab, cancel=None):
    try:
        readings = {}
        def get_region(region):
            if (cancel and cancel.is_set()) or window.foreground_bounds(target) != target.bounds:
                raise OSError("La ventana cambió durante la captura.")
            blocked = getattr(window, "capture_blocked", lambda *_: False)
            if blocked(target, region):
                raise OSError("El indicador está cambiando de posición sobre la región.")
            image = capture(target.bounds, region)
            if blocked(target, region):
                raise OSError("El indicador se movió sobre la región durante la captura.")
            return image
        for resource, settings in readers.items():
            if not window.is_foreground(target):
                return Sample(error="El juego perdió el foco durante la lectura.")
            readings[resource] = inspect(
                resource, settings, get_region, executable, cancel
            )
        if window.foreground_bounds(target) != target.bounds:
            return Sample(error="La ventana cambió durante la captura.")
        detail = "  ·  ".join(f"{'Vida' if key == 'life' else 'Maná'}: {r.detail}"
                              for key, r in readings.items())
        return Sample(
            readings["life"].percent if "life" in readings else None,
            readings["mana"].percent if "mana" in readings else None, detail=detail
        )
    except Exception as exc:
        return Sample(error=f"Error de captura: {exc}")
