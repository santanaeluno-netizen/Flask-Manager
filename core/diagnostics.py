from importlib.metadata import PackageNotFoundError, version
import platform
import sys
from pathlib import Path

from config.version import VERSION
from vision.ocr_runtime import self_test

DEPENDENCIES = {
    "Qt / PySide6": "PySide6-Essentials",
    "Pillow": "Pillow",
    "MSS": "mss",
    "NumPy": "numpy",
    "OpenCV": "opencv-python-headless",
}


def grab_probe():
    import mss

    with mss.MSS() as sct:
        monitor = sct.monitors[1]
        shot = sct.grab({"left": monitor["left"], "top": monitor["top"], "width": 16, "height": 16})
        return shot.size == (16, 16)


def collect(settings, screens=(), hotkeys=None, cancel=None):
    result = {
        "Flask Manager": VERSION,
        "Sistema": f"{platform.platform()} · {platform.machine()}",
        "Python": f"{platform.python_version()} · {'privado' if getattr(sys, 'frozen', False) else 'desarrollo'}",
    }
    for name, package in DEPENDENCIES.items():
        try:
            result[name] = version(package)
        except PackageNotFoundError:
            result[name] = "Metadatos no disponibles"
    result["Monitores"] = " | ".join(screens) or "Sin información de Qt"
    issue = self_test(cancel)
    result["OCR operativo"] = not issue
    result["OCR"] = issue or "Se leyó 300 / 1200 y se obtuvo 25 %."
    try:
        result["Captura de escritorio"] = "Correcta (16 × 16 píxeles)" if grab_probe() else "Dimensiones inesperadas"
    except Exception as exc:
        result["Captura de escritorio"] = f"No disponible ({exc})"
    result["Composición DWM"] = "Disponible solo en Windows"
    result["Teclas globales"] = "Disponibles solo en Windows"
    if sys.platform == "win32":
        from core.keyboard_controller import GlobalHotkey
        from core.windows_overlay import WindowsOverlay
        import ctypes

        try:
            result["Composición DWM"] = "Disponible" if WindowsOverlay().composited() else "No disponible"
            if hotkeys is None:
                registry = GlobalHotkey(ctypes.WinDLL("user32", use_last_error=True))
                try:
                    notice = registry.change(settings.hotkey, settings.panel_key)
                finally:
                    registry.close()
            else:
                notice = hotkeys
            result["Teclas globales"] = notice or f"{settings.hotkey} y {settings.panel_key} disponibles"
        except OSError as exc:
            result["Composición / entrada"] = str(exc)
    return result


def describe_screens(screens):
    return tuple(f"{s.name()} {s.geometry().width()}×{s.geometry().height()} Qt · "
                 f"factor {s.devicePixelRatio():g} · {s.logicalDotsPerInch():.0f} DPI lógicos"
                 for s in screens)


def write_distribution_report(path):
    import json
    from config.settings import Settings
    from PySide6.QtWidgets import QApplication

    application = QApplication(["FlaskManager"])
    report = collect(Settings(), describe_screens(application.screens()))
    Path(path).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if (report["OCR operativo"] and all(report[name] != "Metadatos no disponibles"
                                                 for name in DEPENDENCIES)) else 1
