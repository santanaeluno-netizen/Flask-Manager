import json
import os
import tempfile
from dataclasses import asdict, dataclass
from math import isfinite
from pathlib import Path

from core.keys import KEYS
from games import ADAPTERS

UTILITY_GROUPS = ("A", "B", "C", "D", "E")


@dataclass(frozen=True)
class Slot:
    key: str
    kind: str
    enabled: bool = True
    threshold: float = 55
    interval: float = 1.0
    group: str | None = None

    @property
    def group_label(self):
        return f"Grupo {self.group}" if self.group else "Independiente"


@dataclass(frozen=True)
class Region:
    x: float
    y: float
    w: float
    h: float

    def pixels(self, width, height):
        left, top = round(self.x * width), round(self.y * height)
        right = round((self.x + self.w) * width)
        bottom = round((self.y + self.h) * height)
        return left, top, right - left, bottom - top


@dataclass(frozen=True)
class Reader:
    method: str = "auto"
    maximum: int | None = None
    text_region: Region | None = None
    orb_region: Region | None = None
    empty: float = 0.0
    full: float = 1.0


@dataclass(frozen=True)
class Desktop:
    minimize_to_tray: bool = True
    close_to_tray: bool = True
    overlay_visible: bool = True
    include_in_captures: bool = False
    indicator: bool = True
    text: bool = True
    x: float = 0.97
    y: float = 0.05
    size: int = 9
    scale: float = 1.0
    opacity: float = 0.88
    panel_x: float = 0.50
    panel_y: float = 0.25
    panel_width: int = 740
    panel_height: int = 680


@dataclass(frozen=True)
class Settings:
    slots: tuple[Slot, ...] = (
        Slot("1", "life"), Slot("2", "mana", threshold=35),
        Slot("3", "utility", interval=10), Slot("4", "utility", interval=6),
        Slot("5", "utility", interval=8),
    )
    life: Reader = Reader()
    mana: Reader = Reader()
    hotkey: str = "F8"
    profile: str = "poe1"
    panel_key: str = "F9"
    desktop: Desktop = Desktop()


def number(value, low, high):
    if type(value) not in (int, float) or not isfinite(value) or not low <= value <= high:
        raise ValueError(f"Se esperaba un número entre {low} y {high}.")
    return value


def region(data):
    if data is None:
        return None
    result = Region(*(number(data[name], 0, 1) for name in ("x", "y", "w", "h")))
    if min(result.w, result.h) <= 0 or max(result.x + result.w, result.y + result.h) > 1.000000001:
        raise ValueError("Región fuera del área de juego.")
    return result


def reader(data):
    method, maximum = data["method"], data["maximum"]
    if method not in ("auto", "ocr", "orb"):
        raise ValueError("Método de lectura inválido.")
    if maximum is not None and (type(maximum) is not int or not 1 <= maximum <= 10_000_000):
        raise ValueError("Máximo inválido.")
    empty, full = number(data["empty"], 0, 1), number(data["full"], 0, 1)
    if full - empty < 0.05 - 1e-9:
        raise ValueError("Los niveles vacío y lleno deben diferir al menos 5 puntos.")
    return Reader(method, maximum, region(data["text_region"]), region(data["orb_region"]), empty, full)


def defaults(profile):
    settings = Settings()
    if profile == "poe2":
        return Settings(profile=profile, slots=settings.slots[:2])
    if profile != "poe1":
        raise ValueError("Perfil desconocido.")
    return settings


def profile_filename(profile, simulate=False):
    stem = "simulator" if simulate else "settings"
    return stem + ("-poe2" if profile == "poe2" else "") + ".json"


def parse(data):
    if data["profile"] not in ADAPTERS or data["hotkey"] not in KEYS:
        raise ValueError("Perfil o tecla global inválidos.")
    if data["profile"] == "poe2":
        if len(data["slots"]) != 2 or any(slot["kind"] not in ("life", "mana") for slot in data["slots"]):
            raise ValueError("PoE 2 admite dos ranuras, de vida o maná.")
    elif len(data["slots"]) != 5:
        raise ValueError("PoE 1 requiere cinco ranuras.")
    slots = []
    for item in data["slots"]:
        key, kind, enabled = item["key"], item["kind"], item["enabled"]
        if key not in KEYS or kind not in ("life", "mana", "utility") or type(enabled) is not bool:
            raise ValueError("Ranura inválida.")
        if enabled and key == data["hotkey"]:
            raise ValueError("La tecla global coincide con una ranura habilitada.")
        group = item.get("group") if kind == "utility" else None
        if group is not None and group not in UTILITY_GROUPS:
            raise ValueError("Grupo de utilidad inválido.")
        slots.append(Slot(key, kind, enabled, number(item["threshold"], 0, 100),
                          number(item["interval"], 0.1, 3600), group))
    hotkey = data["hotkey"]
    used = {slot.key for slot in slots if slot.enabled} | {hotkey}
    panel_key = data.get("panel_key")
    if "panel_key" not in data:
        panel_key = next(key for key in ("F9", "F10", "F11", "F7", "F6", "F5", "F4") if key not in used)
    if panel_key not in KEYS or panel_key in used:
        raise ValueError("La tecla del panel coincide con otra tecla habilitada o es inválida.")
    options = asdict(Desktop())
    options.update(data.get("desktop", {}))
    for flag in ("minimize_to_tray", "close_to_tray", "overlay_visible", "include_in_captures", "indicator", "text"):
        if type(options[flag]) is not bool:
            raise ValueError("Se esperaba un ajuste de escritorio booleano.")
    for name in ("x", "y", "panel_x", "panel_y"):
        number(options[name], 0, 1)
    for name, limits in {"size": (5, 30), "panel_width": (420, 1800), "panel_height": (300, 1400)}.items():
        if type(options[name]) is not int:
            raise ValueError("Tamaño de overlay inválido.")
        number(options[name], *limits)
    number(options["opacity"], 0.2, 1)
    number(options["scale"], 0.65, 2)
    allowed = asdict(Desktop()).keys()
    desktop = Desktop(**{name: options[name] for name in allowed})
    return Settings(tuple(slots), reader(data["life"]), reader(data["mana"]), hotkey, data["profile"],
                    panel_key, desktop)


def default_path():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".config"))) / "FlaskManager" / "settings.json"


def load(path, profile=None):
    try:
        settings = parse(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return defaults(profile or "poe1"), ""
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
        return defaults(profile or "poe1"), f"Se usaron valores predeterminados. Archivo de configuración inválido ({exc})."
    if profile and settings.profile != profile:
        raise ValueError("El archivo de preferencias pertenece a otro juego.")
    return settings, ""


def save(path, settings):
    data = asdict(settings)
    validated = parse(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            with handle:
                json.dump(asdict(validated), handle, indent=2, ensure_ascii=False, allow_nan=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    return validated
