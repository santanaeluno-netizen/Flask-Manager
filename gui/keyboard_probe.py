"""Recepción Win32 de prueba limitada a esta ventana y al proceso actual."""
from datetime import datetime
import os
import sys
from time import perf_counter

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QPlainTextEdit, QVBoxLayout, QWidget

from core.keyboard_controller import TargetKeyboard
from core.session_manager import Target


class KeyboardProbe(QWidget):
    def __init__(self):
        super().__init__()
        self.count = 0
        self.last = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout = QVBoxLayout(self)
        self.focus_label = QLabel()
        layout.addWidget(self.focus_label)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.log.setMaximumBlockCount(100)
        layout.addWidget(self.log)
        probe = QPushButton("Enviar una tecla de prueba (1) a esta ventana")
        probe.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        probe.setEnabled(sys.platform == "win32" and QApplication.platformName() == "windows")
        probe.clicked.connect(self.send_probe)
        layout.addWidget(probe)

    def send_probe(self):
        from core.window_detector import WindowDetector
        from games.poe1 import ADAPTER
        window = WindowDetector(ADAPTER)
        hwnd = int(self.winId())
        target = Target(hwnd, os.getpid(), None)
        if window.pid(hwnd) != os.getpid() or not window.is_foreground(target):
            self.log.appendPlainText("Prueba suspendida por pérdida de foco.")
            return False
        self.setFocus()
        return TargetKeyboard(window).send(target, "1")

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange:
            self.focus_label.setText("Con foco" if self.isActiveWindow() else "Sin foco")

    def keyPressEvent(self, event):
        now = perf_counter()
        delta = "primera recepción" if self.last is None else f"intervalo {(now-self.last)*1000:.1f} ms"
        self.last = now
        self.count += 1
        key = event.text() or event.keyCombination().key().name
        self.log.appendPlainText(f"{datetime.now():%H:%M:%S.%f} · #{self.count} · {key} · {delta}")
        super().keyPressEvent(event)

