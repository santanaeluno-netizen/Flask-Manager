"""Opt-in installation. Only the stable version lookup is automatic at startup."""
from concurrent.futures import Future
from pathlib import Path
from threading import Event, Thread
import shutil
import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QHBoxLayout, QMessageBox, QPushButton, QWidget

from config.resources import portable_directory
from config.settings import default_path, profile_filename
from config.version import VERSION
from core import updates, upgrade
from gui.exile_forge import label


class UpdatePanel(QWidget):
    def __init__(self, main, legend):
        super().__init__(main)
        self.main = main
        self.checking = self.interactive = self.closed = False
        self.future = None
        self.offered = None
        self.stop = Event()
        self.progress = 0
        self.handing_off = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        row = QHBoxLayout(self)
        row.setContentsMargins(0,0,0,0)
        legend.setWordWrap(True)
        legend.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        row.addWidget(legend, 1)
        self.note = label("", "version")
        row.addWidget(self.note)
        self.button = QPushButton("Actualizar")
        self.button.setAccessibleName("Actualizar Flask Manager")
        self.button.setToolTip("Buscar una versión estable en GitHub")
        self.button.clicked.connect(self.clicked)
        row.addWidget(self.button)

    def clicked(self):
        if self.future:
            if self.checking:
                self.interactive = True
                self.button.setEnabled(False)
                self.note.setText("Consultando GitHub…")
            else:
                self.stop.set()
                self.button.setEnabled(False)
                self.note.setText("Cancelando…")
            return
        self.lookup(True)

    def lookup(self, interactive=False):
        if self.closed or self.future:
            return
        self.interactive = interactive
        self.checking = True
        if interactive:
            self.note.setText("Consultando GitHub…")
            self.button.setEnabled(False)
        self.submit(updates.check)

    def submit(self, operation):
        # No worker ever touches widgets. A slow network cannot freeze Qt or
        # block the simulated and real desktop controls during a check.
        future = self.future = Future()
        def job():
            try:
                future.set_result(operation())
            except Exception as exc:
                future.set_exception(exc)
        Thread(target=job, name="FlaskManager-Actualización", daemon=True).start()
        self.timer.start(120)

    def set_progress(self, percent):
        self.progress = percent

    def problem(self, text):
        self.note.setText("Reintentar más tarde")
        self.note.setToolTip(text)
        if self.interactive and not self.closed:
            QMessageBox.warning(self.main, "Actualizar Flask Manager", text)

    def poll(self):
        if self.closed or self.future is None:
            return
        if not self.future.done():
            if not self.checking and not self.stop.is_set():
                self.note.setText(f"Descargando · {self.progress} %" if self.progress < 77
                                  else "Verificando y preparando…")
            return
        self.timer.stop()
        pending, self.future = self.future, None
        self.button.setEnabled(True)
        self.button.setText("Actualizar")
        self.note.setToolTip("")
        try:
            result = pending.result()
            if self.checking:
                self.checked(result)
            else:
                self.handoff(result)
        except updates.Cancelled:
            self.note.setText("Cancelado")
        except updates.UpdateError as e:
            self.problem(str(e))
        except Exception:
            self.problem("No se completó la operación. Comprueba la conexión y los permisos de la carpeta.")

    def installable(self):
        base = portable_directory() or default_path().parent
        standard = base / profile_filename(self.main.settings.profile, self.main.simulate)
        return (sys.platform == "win32" and getattr(sys, "frozen", False)
                and self.main.path == standard and Path(sys.executable).name.lower() == updates.EXE.lower())

    def blocked(self):
        w = self.main
        if (w.calibrating or w.settings_dialog or w.desktop.panel_open or w.simulator_window
                or w.diagnostic_window or w.test_window):
            return "Cierra la configuración, el diagnóstico y las ventanas de prueba antes de actualizar."
        running = (w.simulation.controller.running if w.simulate else w.runtime.dashboard.state.running)
        if running:
            return "Desactiva el motor antes de instalar la actualización."
        return ""

    def checked(self, release):
        self.offered = release
        if not release:
            self.note.setText("Al día" if self.interactive else "")
            if self.interactive:
                QMessageBox.information(self.main, "Flask Manager",
                                        f"Tienes la última versión estable disponible.\n\nFlask Manager {VERSION}")
            return
        self.note.setText(f"v{release.version} disponible")
        if not self.interactive:
            return
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if not self.installable():
            question = (f"Hay una nueva versión de Flask Manager ({release.version}).\n\n"
                        "Estás usando código fuente o una configuración personalizada. "
                        "Puedes descargar la edición de Windows sin sobrescribir tu proyecto.\n\n"
                        "¿Abrir la publicación en GitHub?")
            if QMessageBox.question(self.main, "Actualizar Flask Manager", question, yes | no, no) == yes:
                QDesktopServices.openUrl(QUrl(f"{updates.HOME}/releases/tag/v{release.version}"))
            return
        if reason := self.blocked():
            QMessageBox.information(self.main, "Actualizar Flask Manager", reason)
            return
        prompt = (f"¿Actualizar Flask Manager de {VERSION} a {release.version}?\n\n"
                  f"GitHub · {updates.REPO}\nDescarga verificada con SHA-256 · {release.size / 1e6:.1f} MB\n"
                  "El ejecutable no tiene firma digital.\n\n"
                  "Se reiniciará la aplicación con el mismo perfil y el motor desactivado. "
                  "Se conservarán tus ajustes y calibraciones.")
        if QMessageBox.question(self.main, "Descargar e instalar", prompt, yes | no, no) != yes:
            return
        self.checking = False
        self.progress = 0
        self.stop.clear()
        self.button.setText("Cancelar")
        self.note.setText("Preparando descarga…")
        root = upgrade.update_root()
        self.submit(lambda: updates.prepare(release, root, self.stop, self.set_progress))

    def handoff(self, work):
        try:
            updates.poll(self.stop)
            if reason := self.blocked():
                raise updates.UpdateError(reason)
            mode = "simulator" if self.main.simulate else "monitor" if self.main.monitor_only else "main"
            upgrade.start_helper(work, self.main.settings.profile, mode)
        except Exception:
            shutil.rmtree(work, ignore_errors=True)
            raise
        self.handing_off = True
        self.main.exit_application()

    def shutdown(self):
        self.closed = True
        self.stop.set()
        self.timer.stop()
        if self.future and not self.checking and not self.handing_off:
            def tidy(future):
                if not future.cancelled() and not future.exception():
                    shutil.rmtree(future.result(), ignore_errors=True)
            self.future.add_done_callback(tidy)
