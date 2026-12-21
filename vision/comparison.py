"""Comparación independiente sobre la misma captura."""
from dataclasses import replace
from time import perf_counter

from vision.calibration import crop
from vision.capture import inspect


def compare(image, settings, selected=None, cancel=None):
    results = {}
    for resource in ("life", "mana"):
        for method in ("ocr", "orb"):
            if selected and tuple(selected) != (resource, method):
                continue
            reader = replace(getattr(settings, resource), method=method)
            started = perf_counter()
            reading = inspect(resource, reader, lambda region: crop(image, region), cancel=cancel)
            results[resource, method] = reading, (perf_counter()-started)*1000
    return results


def describe(results):
    lines = []
    for kind, name in (("life", "Vida"), ("mana", "Maná")):
        values = {}
        for method, title in (("ocr", "OCR"), ("orb", "Esfera")):
            if (kind, method) not in results:
                continue
            reading, ms = results[kind, method]
            values[method] = reading.percent
            value = "Inválida" if reading.percent is None else f"{reading.percent:.1f} %"
            raw = "" if reading.level is None else f" · bruto {reading.level*100:.1f} %"
            lines.append(f"{name} · {title} · {value}{raw}\n{reading.detail} · {ms:.0f} ms")
        if all(values.get(k) is not None for k in ("ocr", "orb")):
            lines.append(f"Diferencia {name.lower()} · {values['orb']-values['ocr']:+.1f} puntos")
    return "\n".join(lines)


def reference(action, raw, empty, full, known=None):
    if action == "reset":
        return 0., 1.
    if raw is None or not 0 <= raw <= 1:
        raise ValueError("Prueba la esfera en esta captura. Se necesita una señal válida.")
    if action == "empty" or known == 0:
        empty = raw
    elif action == "full" or known == 100:
        full = raw
    elif action == "known" and known is not None and 0 < known < 100:
        full = empty + (raw-empty) * 100 / known
    else:
        raise ValueError("Referencia desconocida.")
    if not 0 <= empty < full <= 1 or full-empty < .05:
        raise ValueError("Referencia incompatible con el rango actual. Revisa los dos extremos.")
    return empty, full

