from dataclasses import replace
from concurrent.futures import Future
import os
import sys
from pathlib import Path
from time import monotonic

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtGui import QIcon, QShortcut
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QTabWidget, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QSlider, QVBoxLayout, QWidget, QScrollArea, QSizePolicy,
)

from config.resources import portable_directory, resource_root
from config.settings import default_path, load, profile_filename, save
from games import ADAPTERS
from config.version import VERSION
from core.runtime import Dashboard, Runtime
from core.session_manager import Status, Target
from core.windows_lifecycle import mark_simulator
from gui.calibration_window import CalibrationDialog
from gui.desktop import DesktopShell, LEVELS, display_status, key_sequence
from gui.flask_settings import SettingsDialog, TYPES
from simulator.model import Simulation

from gui.exile_forge import Brand, FlaskCard, Plate, ProfileDialog, Rule, STYLE, install
from gui.exile_forge import label as forge_label
from gui.update_panel import UpdatePanel


def label(text="", **properties):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    for name, value in properties.items():
        widget.setProperty(name, value)
    return widget


def panel(layout, *margins, look="panel"):
    frame = Plate(look)
    content = layout(frame)
    content.setContentsMargins(*(margins or (13, 12, 13, 12)))
    return frame, content


class MainWindow(QMainWindow):
    def __init__(self, simulate=False, path=None, monitor_only=False, profile=None):
        super().__init__()
        self.simulate = simulate
        self.monitor_only = monitor_only
        base = portable_directory() or default_path().parent
        self.path = path or (base / profile_filename(profile or "poe1", simulate))
        self.simulator_window = None
        self.monitor_history = {}
        self.monitor_context = None
        self.test_window = None
        self.test_detector = None
        self.diagnostic_window = None
        self.settings_dialog = None
        self.exiting = False
        self.test_panel_key = None
        self.status_color = None
        self.setWindowIcon(QIcon(str(resource_root() / "assets" / "flaskmanager.ico")))
        self.settings, self.load_notice = load(self.path, profile)
        self.game_name = ADAPTERS[self.settings.profile].name
        self.setWindowTitle(f"Flask Manager {VERSION} · {self.game_name}" + (" · Simulador" if simulate else ""))
        available = self.screen().availableGeometry()
        compact = len(self.settings.slots) == 2
        initial_height = (826 if compact else 875) if simulate else (483 if compact else 535)
        self.resize(min(900, available.width() - 24), min(initial_height, available.height() - 56))
        self.setMinimumSize(440, 330)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.setCentralWidget(scroll)
        root = Plate('root')
        scroll.setWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(19, 9, 19, 16)
        layout.setSpacing(9)

        self.config_button = QPushButton("Configuración")
        self.config_button.clicked.connect(self.edit_settings)
        self.calibrate_button = QPushButton("Calibrar")
        self.calibrate_button.clicked.connect(self.calibrate)
        diagnostic = QPushButton("Diagnóstico")
        diagnostic.clicked.connect(self.open_diagnostics)
        version = f"v{VERSION}"
        actions = [self.config_button, self.calibrate_button, diagnostic]
        if not simulate:
            self.simulator_button = QPushButton("Simulador")
            self.simulator_button.clicked.connect(self.open_simulator)
            actions.append(self.simulator_button)
        self.brand = Brand("Flask Manager", version, actions)
        layout.addWidget(self.brand)

        frame, status = panel(QHBoxLayout, 17,12,17,12, look='forge')
        frame.setMinimumHeight(98)
        frame.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        details = QVBoxLayout()
        details.setSpacing(2)
        self.status = forge_label("INACTIVO", "status")
        self.status.setWordWrap(True)
        self.game = label(muted=True)
        self.game.setWordWrap(True)
        self.hotkey = forge_label("", "legend")
        self.hotkey.setWordWrap(True)
        details.addWidget(self.status)
        details.addWidget(self.game)
        details.addWidget(self.hotkey)
        status.addLayout(details, 1)
        self.toggle_button = QPushButton("Activar")
        self.toggle_button.setProperty("primary", True)
        self.toggle_button.setMinimumWidth(118)
        self.toggle_button.clicked.connect(self.toggle)
        if not simulate:
            self.monitor_button = QPushButton("Monitorización")
            self.monitor_button.clicked.connect(lambda: self.runtime.request("monitor", not self.runtime.dashboard.monitoring))
            status.addWidget(self.monitor_button)
        status.addWidget(self.toggle_button)
        layout.addWidget(frame)

        resources = QHBoxLayout()
        resources.setSpacing(12)
        self.resources = []
        for name in ("Vida", "Maná"):
            frame, resource = panel(QVBoxLayout, 14,8,14,11, look="life" if name == "Vida" else "mana")
            resource.setSpacing(5)
            row = QHBoxLayout()
            row.addWidget(forge_label(name, "metric"), 1)
            value = label("—", value=True)
            row.addWidget(value)
            resource.addLayout(row)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(11)
            bar.setAccessibleName(name)
            bar.setProperty("life", name == "Vida")
            resource.addWidget(bar)
            resources.addWidget(frame, 1)
            self.resources.append((value, bar))
        layout.addLayout(resources)

        self.capture_status = label("Captura en espera", muted=True)
        self.capture_status.setWordWrap(True)
        band = QHBoxLayout()
        band.setSpacing(12)
        band.addWidget(forge_label("Frascos", "section"))
        band.addWidget(Rule(), 1)
        self.capture_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.capture_status.setMinimumWidth(155)
        self.capture_status.setMaximumWidth(400)
        band.addWidget(self.capture_status)
        layout.addLayout(band)
        cards = QHBoxLayout()
        cards.setSpacing(9)
        self.flask_cards = [FlaskCard(i + 1, compact) for i in range(len(self.settings.slots))]
        self.cards = [card.labels for card in self.flask_cards]
        for card in self.flask_cards:
            cards.addWidget(card, 1)
        layout.addLayout(cards)
        self.notice = forge_label(self.load_notice, "notice")
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.notice.setVisible(bool(self.load_notice))

        self.legend = forge_label("Simulador local  ·  No se envían teclas al juego." if simulate else
                                  f"{self.game_name}  ·  Aplicación independiente de Grinding Gear Games.", "legend", True)
        self.updates = UpdatePanel(self, self.legend)
        layout.addWidget(self.updates)
        self.runtime = None
        self.calibrating = False
        self.capture_future = None
        self.capture_deadline = 0
        self.capture_timer = QTimer(self)
        self.capture_timer.timeout.connect(self.check_capture)
        if simulate:
            mark_simulator(self)
            self.setup_simulator(layout)
            self.simulation = Simulation(self.settings, self.record_press)
            self.shortcut = QShortcut(self)
            self.shortcut.activated.connect(self.toggle)
            self.shortcut.setAutoRepeat(False)
            self.panel_shortcut = QShortcut(self)
            self.panel_shortcut.setAutoRepeat(False)
            self.panel_shortcut.activated.connect(lambda: self.desktop.toggle_panel())
        layout.addStretch(1)
        self.desktop = DesktopShell(self)
        if not simulate:
            self.runtime = Runtime(self.settings, monitor_only)
            self.runtime.request("ui_handles", (int(self.winId()), int(self.desktop.panel.winId()),
                                                int(self.desktop.compact.winId())))
        self.update_settings()
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(30 if simulate else 90)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "brand"):
            # Decide from the window, not the scroll area's constrained content.
            self.brand.stack_actions(event.size().width() < (790 if self.simulate else 880))

    def setup_simulator(self, layout):
        frame, controls = panel(QGridLayout)
        controls.addWidget(forge_label("Simulador", "section"), 0, 0, 1, 2)
        self.sim_life = self.slider("Vida", controls, 1)
        self.sim_mana = self.slider("Maná", controls, 2)
        self.sim_present = QCheckBox("Juego abierto")
        self.sim_focus = QCheckBox("Juego en primer plano")
        self.sim_error = QCheckBox("Error de captura")
        self.sim_present.setChecked(True)
        self.sim_focus.setChecked(True)
        self.sim_minimized = QCheckBox("Ventana minimizada")
        self.sim_invalid = QCheckBox("Lecturas inválidas")
        self.sim_ocr = QCheckBox("Recursos OCR ausentes o dañados")
        for index, checkbox in enumerate((self.sim_present, self.sim_focus, self.sim_error,
                                          self.sim_minimized, self.sim_invalid, self.sim_ocr), 3):
            controls.addWidget(checkbox, index, 0, 1, 2)
        self.sim_monitor = QComboBox()
        self.sim_monitor.addItems(("Monitor 1 · 100 %", "Monitor 2 · 150 %"))
        self.sim_resolution = QComboBox()
        self.sim_resolution.addItem("1280 × 720", (1280, 720))
        self.sim_resolution.addItem("960 × 540", (960, 540))
        self.sim_resolution.addItem("1920 × 1080", (1920, 1080))
        controls.addWidget(self.sim_monitor, 9, 0)
        controls.addWidget(self.sim_resolution, 9, 1)
        win = QPushButton("Ventana de prueba")
        win.clicked.connect(self.open_test_window)
        controls.addWidget(win, 10, 0, 1, 2)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(250)
        self.log.setPlaceholderText("Las pulsaciones simuladas aparecerán aquí.")
        self.log.setMinimumWidth(240)
        self.events = QPlainTextEdit()
        self.events.setReadOnly(True)
        self.events.setMaximumBlockCount(500)
        tabs = QTabWidget()
        tabs.addTab(self.events, "Todos los eventos")
        tabs.addTab(self.log, "Pulsaciones simuladas")
        controls.addWidget(tabs, 0, 2, 10, 1)
        self.copy_main_slots = QPushButton("Copiar ranuras de la principal")
        self.copy_main_slots.setToolTip("Copia las ranuras de este perfil al simulador del mismo juego.")
        self.copy_main_slots.hide()
        controls.addWidget(self.copy_main_slots, 11, 0, 1, 2)
        tools = QHBoxLayout()
        for name, action in (("Limpiar", self.clear_log), ("Copiar", lambda: QApplication.clipboard().setText(self.events.toPlainText())),
                             ("Exportar…", self.export_log)):
            button = QPushButton(name)
            button.clicked.connect(action)
            tools.addWidget(button)
        controls.addLayout(tools, 10, 2)
        self.previous_sim_status = None
        controls.setColumnStretch(2, 1)
        layout.addWidget(frame)

    def open_simulator(self):
        if self.runtime.dashboard.state.running:
            return
        if self.simulator_window:
            self.simulator_window.restore()
            return
        self.runtime.request("simulator", True)
        sim_path = self.path.with_name(profile_filename(self.settings.profile, simulate=True))
        if sim_path == self.path:
            sim_path = sim_path.with_stem(sim_path.stem + "-test")
        window = MainWindow(True, sim_path, profile=self.settings.profile)
        self.simulator_window = window
        window.copy_main_slots.clicked.connect(
            lambda: window.apply_settings(replace(window.settings, slots=self.settings.slots)))
        window.copy_main_slots.show()
        window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        window.destroyed.connect(self.simulator_closed)
        window.show()

    def simulator_closed(self):
        self.simulator_window = None
        if not self.exiting:
            self.runtime.request("simulator", False)
            self.restore()

    def record_press(self, line):
        self.log.appendPlainText(line)
        self.events.appendPlainText(line)

    def clear_log(self):
        self.log.clear()
        self.events.clear()

    def export_log(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exportar registro", "simulador.txt", "Texto (*.txt)")
        if path:
            try:
                Path(path).write_text(self.events.toPlainText() + "\n", encoding="utf-8")
            except OSError as exc:
                QMessageBox.warning(self, "Exportar registro", str(exc))

    @staticmethod
    def slider(name, layout, row):
        value = label(f"{name} 100 %")
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(100)
        slider.setMinimumWidth(122)
        slider.setAccessibleName(name)
        slider.valueChanged.connect(lambda amount: value.setText(f"{name} {amount} %"))
        layout.addWidget(value, row, 0)
        layout.addWidget(slider, row, 1)
        return slider

    def toggle(self):
        if self.calibrating or not self.toggle_button.isEnabled():
            return
        if self.simulate:
            self.simulation.present = self.sim_present.isChecked()
            self.simulation.toggle()
            self.refresh()
        else:
            self.runtime.request("toggle")

    def update_settings(self):
        self.hotkey.setText("Solo lectura" if self.monitor_only else
                            f"{self.settings.hotkey}   Activar / desactivar     ·     {self.settings.panel_key}   Panel")
        self.hotkey.setToolTip("Sesión exclusiva de monitorización" if self.monitor_only else
                               "Tecla de activación dentro del simulador" if self.simulate else "Tecla global")
        if self.simulate:
            self.shortcut.setKey(key_sequence(self.settings.hotkey))
            self.panel_shortcut.setKey(key_sequence(self.settings.panel_key))
            if self.test_panel_key:
                self.sim_instructions.setText(f"Pulsa {self.settings.hotkey} para el motor simulado o {self.settings.panel_key} para abrir el panel.")
                self.test_panel_key.setKey(key_sequence(self.settings.panel_key))
                self.test_toggle_key.setKey(key_sequence(self.settings.hotkey))
        for slot, card in zip(self.settings.slots, self.flask_cards):
            card.configure(slot, TYPES[slot.kind])

    def refresh(self):
        if self.simulate:
            dashboard = self.sim_dashboard()
        else:
            dashboard = self.runtime.dashboard
        state, sample = dashboard.state, dashboard.sample
        self.status.setText(state.status.value)
        if self.simulate:
            event_state = state.status, dashboard.detected, dashboard.dependency
            if self.previous_sim_status != event_state:
                message = state.status.value if dashboard.detected else "Objetivo cerrado"
                self.events.appendPlainText(self.simulation.event(f"Estado · {message} {dashboard.dependency}".strip()))
                self.previous_sim_status = event_state
        if not self.simulate:
            self.simulator_button.setEnabled(not state.running and not self.calibrating)
            self.monitor_button.setText("Detener monitorización" if dashboard.monitoring else "Monitorización")
            self.monitor_button.setEnabled(not self.simulator_window and not self.calibrating)
        color = LEVELS[display_status(dashboard)][1]
        if color != self.status_color:
            self.status_color = color
            self.status.setStyleSheet(f"QLabel#status {{color: {color};}}")
        if dashboard.detected:
            self.game.setText(f"{self.game_name} · Simulador" if self.simulate else f"{self.game_name} detectado")
        else:
            self.game.setText(("Juego cerrado · " if dashboard.closed else "") + f"Esperando {self.game_name}")
        self.toggle_button.setText("Desactivar" if state.running else "Activar")
        self.toggle_button.setEnabled((dashboard.detected or state.running) and not self.calibrating and not dashboard.monitoring and not self.simulator_window
                                     and not getattr(self.runtime, 'monitor_only', False))
        values = (sample.life, sample.mana) if sample and not sample.error else (None, None)
        for percent, (value, bar) in zip(values, self.resources):
            value.setText("—" if percent is None else f"{percent:.1f} %")
            bar.setValue(0 if percent is None else round(percent))
        capture = "Captura en espera"
        if sample:
            capture = sample.error or sample.detail or ("Lectura simulada" if self.simulate else "Captura disponible")
        elif state.status == Status.ON:
            capture = ("Esperando lectura…" if any(slot.enabled and slot.kind != "utility"
                                                     for slot in self.settings.slots)
                       else "Sin ranuras de vida o maná habilitadas")
        if self.capture_future:
            capture = "Capturando la ventana del juego…"
        context = (dashboard.target.identity if dashboard.target else None, dashboard.monitoring, self.settings)
        if context != self.monitor_context:
            self.monitor_context = context
            self.monitor_history.clear()
        if dashboard.monitoring:
            if sample:
                capture += f" · {sample.duration_ms:.0f} ms"
                for kind in ("life", "mana"):
                    value = getattr(sample, kind)
                    if value is not None and not sample.error:
                        self.monitor_history[kind] = value, sample.observed
            for kind, name in (("life", "Vida"), ("mana", "Maná")):
                if kind in self.monitor_history:
                    value, stamp = self.monitor_history[kind]
                    capture += f"  ·  Última {name.lower()} {value:.1f} % hace {monotonic()-stamp:.1f} s"
        self.capture_status.setText(capture)
        utility_notice = ""
        if (state.running and state.status in (Status.ERROR, Status.VISION, Status.DEPENDENCY)
                and any(slot.enabled and slot.kind == "utility" for slot in self.settings.slots)):
            utility_notice = (f"Los temporizadores de utilidad siguen activos. "
                              f"Pulsa {self.settings.hotkey} para detenerlos.")
        self.notice.setText("  ·  ".join(filter(None, (utility_notice, self.load_notice,
                                                       dashboard.notice, dashboard.dependency))))
        self.notice.setVisible(bool(self.notice.text()))
        for remaining, (_, _, _, timer) in zip(state.remaining, self.cards):
            timer.setText("—" if remaining is None else f"En {remaining:.1f} s")

        self.desktop.refresh(dashboard)

    def sim_dashboard(self):
        sim = self.simulation
        invalid = self.sim_invalid.isChecked()
        sim.life, sim.mana = (None, None) if invalid else (self.sim_life.value(), self.sim_mana.value())
        minimized = self.sim_minimized.isChecked()
        interacting = self.desktop.panel_open or self.desktop.editing or self.calibrating
        sim.present = self.sim_present.isChecked()
        focused = sim.present and self.sim_focus.isChecked() and not minimized
        target = None
        if sim.present:
            width, height = self.sim_resolution.currentData()
            monitor = self.sim_monitor.currentIndex()
            if self.test_window and self.test_window.isVisible():
                if self.test_detector:
                    target = self.test_detector.describe(int(self.test_window.winId()), os.getpid())
                    if minimized:
                        target = replace(target, bounds=None)
                    focused = focused and target.bounds is not None and self.test_detector.is_foreground(target)
                origin = self.test_window.geometry()
                x, y, width, height = origin.x(), origin.y(), origin.width(), origin.height()
            else:
                x, y = -1600 * monitor, 0
            if target is None:
                target = Target(1, 1, None if minimized else (x, y, width, height),
                                144 if monitor else 96, monitor + 1)
        sim.focused = focused and not interacting
        sim.capture_error = self.sim_error.isChecked()
        state, sample = sim.tick()
        dependency = "Error simulado. Repara o reinstala Flask Manager." if self.sim_ocr.isChecked() else ""
        if interacting:
            state = replace(state, status=Status.CONFIG)
        elif state.status is Status.ON and invalid:
            state = replace(state, status=Status.VISION)
        if state.status is Status.ON and dependency:
            state = replace(state, status=Status.DEPENDENCY)
        return Dashboard(state, sim.present, sample if sim.focused else None, target=target,
                         focused=focused, closed=not sim.present, interacting=interacting,
                         dependency=dependency)

    def open_test_window(self):
        if self.test_window is None:
            from gui.keyboard_probe import KeyboardProbe
            window = KeyboardProbe()
            window.setObjectName("testWindow")
            window.setWindowTitle("Flask Manager · Ventana de prueba")
            layout = window.layout()
            title = label("Ventana de prueba", title=True)
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(title)
            self.sim_instructions = instructions = label()
            instructions.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(instructions)
            self.test_window = window
            mark_simulator(window)
            if sys.platform == "win32" and QApplication.platformName() == "windows":
                from core.window_detector import WindowDetector
                from core.windows_overlay import WindowsOverlay
                from games.poe1 import ADAPTER

                self.test_detector = WindowDetector(ADAPTER)
                self.desktop.native = self.desktop.compact.native = WindowsOverlay()
            self.test_panel_key = QShortcut(window)
            self.test_panel_key.activated.connect(self.desktop.toggle_panel)
            self.test_toggle_key = QShortcut(window)
            self.test_toggle_key.activated.connect(self.toggle)
            for shortcut in (self.test_panel_key, self.test_toggle_key):
                shortcut.setAutoRepeat(False)
            self.update_settings()
        self.test_window.resize(*self.sim_resolution.currentData())
        self.test_window.show()
        self.test_window.raise_()
        self.test_window.activateWindow()
        self.refresh()

    def open_diagnostics(self):
        from gui.diagnostics_window import DiagnosticDialog

        if self.diagnostic_window:
            self.diagnostic_window.raise_()
            return
        self.diagnostic_window = DiagnosticDialog(self.settings, self)
        self.diagnostic_window.finished.connect(lambda _: setattr(self, "diagnostic_window", None))
        self.diagnostic_window.open()

    def edit_settings(self):
        if self.desktop.panel_open:
            self.desktop.panel.raise_()
            return
        dialog = SettingsDialog(self.settings, self)
        self.settings_dialog = dialog
        try:
            while dialog.exec() == QDialog.DialogCode.Accepted:
                if self.apply_settings(dialog.result_settings()):
                    break
        finally:
            self.settings_dialog = None

    def apply_settings(self, settings):
        try:
            self.settings = save(self.path, settings)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self.desktop.panel if self.desktop.panel_open else self, "Configuración", str(exc))
            return False
        self.load_notice = ""
        if self.simulate:
            self.simulation.controller.configure(self.settings.slots)
        else:
            self.runtime.request("settings", self.settings)
        self.update_settings()
        if self.desktop.panel_open:
            self.desktop.panel.reset()
        return True

    def simulator_image(self):
        image = Image.new("RGB", (1000, 600), "#202732")
        draw = ImageDraw.Draw(image)
        for x, color, percent in ((120, "#b81f38", self.sim_life.value()),
                                  (880, "#195dbb", self.sim_mana.value())):
            orb = Image.new("RGB", (140, 140), "#1e2025")
            ImageDraw.Draw(orb).rectangle((0, round(140 * (1 - percent / 100)), 140, 140), fill=color)
            mask = Image.new("L", (140, 140))
            ImageDraw.Draw(mask).ellipse((0, 0, 139, 139), fill=255)
            image.paste(orb, (x - 70, 435), mask)
            draw.text((x, 415), f"{percent * 10} / 1000",
                      font=ImageFont.load_default(size=23), anchor="mm", fill="white")
        return image

    def calibrate(self):
        if self.simulate:
            self.calibrating = True
            self.refresh()
            image = self.simulator_image()
            try:
                self.edit_calibration(image)
            finally:
                self.calibrating = False
                self.refresh()
            return

        target = self.runtime.dashboard.target
        if self.calibrating or not target or not target.bounds:
            QMessageBox.information(self, "Captura", "Abre y restaura Path of Exile antes de calibrar.")
            return
        self.calibrating = True
        self.calibration_target = target.identity
        self.was_visible = self.isVisible() and not self.isMinimized()
        self.calibrate_button.setEnabled(False)
        self.config_button.setEnabled(False)
        self.runtime.request("lock")
        self.hide()
        self.desktop.panel.hide()
        self.desktop.compact.hide()
        focused = self.desktop.focus_target(target)
        delay = 400
        if not focused:
            delay = 3000
            if self.desktop.tray:
                self.desktop.tray.showMessage("Captura del juego", "Pon Path of Exile en primer plano en los próximos tres segundos.")
        QTimer.singleShot(delay, self.start_capture)
    def start_capture(self):
        if self.exiting:
            return
        self.capture_future = self.runtime.screenshot()
        self.capture_deadline = monotonic() + 5
        self.capture_timer.start(50)

    def check_capture(self):
        if not self.capture_future.done() and monotonic() < self.capture_deadline:
            return
        self.capture_timer.stop()
        future, self.capture_future = self.capture_future, None
        try:
            image = future.result(timeout=0)
        except TimeoutError:
            QMessageBox.warning(self, "Captura", "La captura no respondió a tiempo.")
        except Exception as exc:
            QMessageBox.warning(self, "Captura", str(exc))
        else:
            self.edit_calibration(image)
        finally:
            self.calibrating = False
            self.calibrate_button.setEnabled(True)
            self.config_button.setEnabled(True)
            self.runtime.request("unlock")
            if self.desktop.panel_open:
                self.desktop.panel.show()
                self.desktop.panel.raise_()
                self.desktop.panel.activateWindow()
            elif self.was_visible or not self.desktop.tray:
                self.restore()

    def edit_calibration(self, image):
        parent = self.desktop.panel if self.desktop.panel_open and self.desktop.panel.isVisible() else self
        def capture(dialog):
            future = Future()
            if self.simulate:
                future.set_result(self.simulator_image())
                return future
            target = self.runtime.dashboard.target
            if not target or target.identity != self.calibration_target or not target.bounds:
                future.set_exception(OSError("La ventana del juego no está disponible."))
                return future
            dialog.setWindowOpacity(0)
            self.hide()
            self.desktop.focus_target(target)
            def take():
                if not future.cancelled():
                    self.runtime.request("screenshot", future)
            QTimer.singleShot(250, take)
            return future
        dialog = CalibrationDialog(image, self.settings, parent, capture)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.apply_settings(dialog.result_settings())

    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event):
        super().changeEvent(event)
        if (event.type() == QEvent.Type.WindowStateChange and self.isMinimized()
                and hasattr(self, "desktop") and self.desktop.tray and self.settings.desktop.minimize_to_tray):
            QTimer.singleShot(0, self.hide_to_tray)

    def hide_to_tray(self):
        if not self.exiting:
            self.hide()
            self.desktop.on_hidden()

    def exit_application(self):
        self.shutdown()
        QApplication.instance().quit()

    def shutdown(self):
        if self.exiting:
            return
        self.exiting = True
        self.updates.shutdown()
        self.timer.stop()
        self.capture_timer.stop()
        if self.capture_future:
            self.capture_future.cancel()
        if self.diagnostic_window:
            self.diagnostic_window.close()
        self.desktop.shutdown()
        if self.simulator_window:
            self.simulator_window.close()
        if self.test_window:
            self.test_window.close()
        if self.runtime:
            self.runtime.close()

    def closeEvent(self, event):
        if not self.exiting and self.desktop.tray and self.settings.desktop.close_to_tray:
            event.ignore()
            self.hide_to_tray()
            return
        self.shutdown()
        event.accept()
        if not self.simulate:
            QApplication.instance().quit()


def run(simulate=False, config_path=None, tray_start=False, diagnostic=False, monitor_only=False, profile=None):
    from PySide6.QtCore import QLocale, QSettings

    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Spain))
    application = QApplication([sys.argv[0]])
    install(application)
    if not config_path and not profile:
        base = portable_directory() or default_path().parent
        preference = QSettings(str(base / "juego.ini"), QSettings.Format.IniFormat)
        profile = preference.value("juego", "poe1")
        if profile not in ADAPTERS:
            profile = "poe1"
        if not tray_start:
            picker = ProfileDialog(VERSION, {k: v.name for k, v in ADAPTERS.items()}, profile)
            if picker.exec() != QDialog.DialogCode.Accepted:
                return 0
            profile = picker.selector.currentData()
            preference.setValue("juego", profile)
    if not simulate:
        application.setQuitOnLastWindowClosed(False)
    try:
        window = MainWindow(simulate, Path(config_path) if config_path else None, monitor_only, profile)
    except ValueError as exc:
        QMessageBox.warning(None, "Perfil del juego", str(exc))
        return 1
    application.aboutToQuit.connect(window.shutdown)
    if not tray_start or not window.desktop.tray or diagnostic:
        window.show()
    if diagnostic:
        QTimer.singleShot(0, window.open_diagnostics)
    if getattr(sys, "frozen", False):
        from core.upgrade import mark_ready
        QTimer.singleShot(0, mark_ready)
        if not simulate and not diagnostic:
            QTimer.singleShot(2500, window.updates.lookup)
    return application.exec()
