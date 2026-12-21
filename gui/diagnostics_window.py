from concurrent.futures import ThreadPoolExecutor
from threading import Event

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QPlainTextEdit, QPushButton, QVBoxLayout

from core.diagnostics import collect, describe_screens


class DiagnosticDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Diagnóstico de Flask Manager")
        self.resize(650, 390)
        layout = QVBoxLayout(self)
        self.text = QPlainTextEdit("Comprobando recursos y motor de OCR…")
        self.text.setReadOnly(True)
        layout.addWidget(self.text)
        close = QPushButton("Cerrar")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        self.cancel = Event()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="FM-Diagnóstico")
        runtime = getattr(parent, "runtime", None)
        registry = (runtime.dashboard.dependency or runtime.dashboard.notice) if runtime else None
        self.future = self.executor.submit(collect, settings, describe_screens(QApplication.screens()),
                                           registry, self.cancel)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(60)
        self.finished.connect(self.cleanup)

    def refresh(self):
        if self.future.done():
            self.timer.stop()
            try:
                report = self.future.result()
                self.text.setPlainText("\n".join(f"{label} — {value}" for label, value in report.items()))
            except Exception as exc:
                self.text.setPlainText(f"El diagnóstico de Flask Manager falló ({exc}).")

    def cleanup(self, _):
        self.cancel.set()
        self.timer.stop()
        self.executor.shutdown(wait=True, cancel_futures=True)
