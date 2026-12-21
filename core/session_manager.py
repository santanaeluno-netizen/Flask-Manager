from dataclasses import dataclass
from enum import Enum


class Status(str, Enum):
    OFF = "INACTIVO"
    ON = "ACTIVO"
    MONITOR = "MONITORIZANDO"
    SUSPENDED = "SUSPENDIDO POR PÉRDIDA DE FOCO"
    ERROR = "ERROR DE CAPTURA"
    CONFIG = "SUSPENDIDO POR CONFIGURACIÓN"
    VISION = "LECTURA VISUAL NO DISPONIBLE"
    DEPENDENCY = "ERROR DE DEPENDENCIA"


@dataclass(frozen=True)
class Target:
    hwnd: int
    pid: int
    bounds: tuple[int, int, int, int] | None  # x, y, ancho, alto del cliente
    dpi: int = 96
    monitor: int = 0

    @property
    def identity(self):
        return self.hwnd, self.pid


@dataclass(frozen=True)
class Sample:
    life: float | None = None
    mana: float | None = None
    error: str = ""
    detail: str = ""
    observed: float = 0.
    duration_ms: float = 0.
