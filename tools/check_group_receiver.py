"""Ensayo Win32 del motor con un único destino local, sin buscar el juego."""
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QWidget
from config.settings import Settings
from core import runtime
from core.session_manager import Status
from core.window_detector import WindowDetector, enable_dpi_awareness
from core.windows_lifecycle import mark_simulator
from core.windows_overlay import WindowsOverlay
from gui.keyboard_probe import KeyboardProbe


class ReceiverOnly(WindowDetector):
    def __init__(self, hwnd):
        super().__init__(None)
        self.hwnd = hwnd
        self.owner_pid = os.getpid()

    def search(self):
        if self.pid(self.hwnd) == self.owner_pid:
            return self.describe(self.hwnd, self.owner_pid)
        return None

    def refresh(self, target):
        return self.search() if target.identity == (self.hwnd, self.owner_pid) else None

    def simulator_foreground(self):
        # La ventana de ensayo también está marcada para otras instancias abiertas.
        return False


def run():
    enable_dpi_awareness()
    app = QApplication([])
    if app.platformName() != "windows":
        raise RuntimeError("Se requiere el escritorio nativo de Windows.")
    probe, other = KeyboardProbe(), QWidget()
    native = WindowsOverlay()
    probe.setWindowTitle("Flask Manager · Recepción de grupos")
    other.setWindowTitle("Flask Manager · Prueba de pérdida de foco")
    for widget in (probe, other):
        mark_simulator(widget)
    probe.show()
    detector = ReceiverOnly(int(probe.winId()))

    def wait(predicate, duration=5):
        deadline = monotonic() + duration
        while monotonic() < deadline:
            app.processEvents()
            if predicate():
                return
            sleep(.005)
        raise AssertionError("No se observó el estado esperado del receptor.")

    def focus(widget):
        widget.show()
        widget.raise_()
        widget.activateWindow()
        native.focus(int(widget.winId()))
        wait(lambda: native.foreground() == int(widget.winId()))

    def observe(seconds):
        end = monotonic() + seconds
        wait(lambda: monotonic() >= end, seconds + 1)

    settings = Settings()
    slots = [replace(slot, enabled=False) for slot in settings.slots]
    for index, interval in ((2, .4), (3, .65)):
        slots[index] = replace(slots[index], group="A", enabled=True, interval=interval)
    focus(probe)
    with patch.object(runtime, "WindowDetector", return_value=detector), patch.object(
            runtime, "GlobalHotkey", return_value=runtime.PassiveKeys()):
        worker = runtime.Runtime(replace(settings, slots=tuple(slots)))
        try:
            wait(lambda: worker.dashboard.detected)
            worker.request("toggle")
            wait(lambda: probe.count >= 3)
            focus(other)
            wait(lambda: worker.dashboard.state.status is Status.SUSPENDED)
            suspended_count = probe.count
            observe(.8)
            assert suspended_count == probe.count == 3
            focus(probe)
            wait(lambda: worker.dashboard.state.status is Status.ON)
            observe(.15)
            assert probe.count == suspended_count
            wait(lambda: probe.count >= 4)
            worker.request("toggle")
            wait(lambda: worker.dashboard.state.status is Status.OFF)
            observe(.75)
            lines = probe.log.toPlainText().splitlines()
            keys = [line.split(" · ")[2] for line in lines]
            assert keys == ["3", "4", "3", "4"], keys
            return dict(receptor="KeyboardProbe", destino_del_proceso=True, grupo="A",
                        intervalos_s=[.4, .65], mensajes=lines, orden=keys,
                        suspendido_sin_envios=True, reanudacion_sin_rafaga=True,
                        desactivado_sin_envios=True)
        finally:
            worker.close()
            probe.close()
            other.close()


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(run(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
