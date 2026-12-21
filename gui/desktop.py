from dataclasses import replace
import sys
from time import monotonic

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QCursor, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton, QScrollArea, QSystemTrayIcon,
    QVBoxLayout, QWidget,
)

from config.resources import resource_root
from core.overlay_layout import Rect, anchor, capture_regions
from core.session_manager import Status
from core.windows_overlay import WindowsOverlay
from gui.flask_settings import SettingsDialog

LEVELS = {
    Status.MONITOR: ("MONITORIZANDO", "#80caff"),
    Status.ON: ("ACTIVO", "#83e2a7"),
    Status.OFF: ("INACTIVO", "#ff888c"),
    Status.SUSPENDED: ("SUSPENDIDO", "#ffd170"),
    Status.CONFIG: ("CONFIGURACIÓN", "#ffd170"),
    Status.VISION: ("LECTURA", "#ffd170"),
    Status.ERROR: ("ERROR", "#ffd170"),
    Status.DEPENDENCY: ("ERROR", "#ffd170"),
}
KEY_ALIASES = {
    "ESPACIO": "Space", "ENTER": "Return", "INSERT": "Ins", "SUPR": "Del", "INICIO": "Home", "FIN": "End",
    "RE PÁG": "PgUp", "AV PÁG": "PgDown", "IZQUIERDA": "Left", "DERECHA": "Right", "ARRIBA": "Up", "ABAJO": "Down",
}


def key_sequence(key):
    return QKeySequence(f"Num+{key[-1]}" if key.startswith("NUM") else KEY_ALIASES.get(key, key))


def display_status(dashboard):
    status = dashboard.state.status
    if status in (Status.OFF, Status.ON) and (dashboard.dependency or dashboard.notice):
        return Status.DEPENDENCY
    return status


def color_icon(color):
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#5c462d"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(1, 1, 30, 30)
    painter.setBrush(QColor(color))
    painter.drawEllipse(6, 6, 20, 20)
    painter.end()
    return QIcon(pix)


class Compact(QWidget):
    drag_finished = Signal(float, float)

    def __init__(self, native):
        super().__init__()
        self.native = native
        self.editing = False
        self.model = None
        self.area = None
        self.offset = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet("background: transparent")
        self.set_editing(False)

    def set_editing(self, show):
        self.offset = None
        self.editing = show
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus
        if not show:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        self.setCursor(Qt.CursorShape.SizeAllCursor if show else Qt.CursorShape.ArrowCursor)

    def update_view(self, status, settings):
        model = (status, settings.text, settings.indicator, settings.size,
                 settings.scale, settings.opacity, self.editing)
        if model != self.model:
            self.model = model
            font = self.font()
            font.setPixelSize(max(8, round(11 * settings.scale)))
            font.setBold(True)
            self.setFont(font)
            self.setWindowOpacity(settings.opacity)
            self.update()
        label = "Mover · arrastra" if self.editing else f"FM · {LEVELS[status][0]}" if settings.text else ""
        pad = max(4, round(settings.scale * 6))
        dot = max(3, round(settings.size * settings.scale)) if settings.indicator else 0
        width = 2 * pad + dot + (self.fontMetrics().horizontalAdvance(label) + (pad if dot else 0) if label else 0)
        height = 2 * pad + max(dot, self.fontMetrics().height() if label else 0)
        self.glyphs = (label, pad, dot)
        return width, height

    def paintEvent(self, _):
        if not self.model:
            return
        label, pad, dot = self.glyphs
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1a1611"))
        painter.setPen(QColor("#ac824a"))
        painter.drawRect(self.rect().adjusted(0,0,-1,-1))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(LEVELS[self.model[0]][1]))
        if dot:
            painter.drawEllipse(pad, (self.height() - dot) // 2, dot, dot)
        if label:
            painter.setPen(QColor("#f5e8ce"))
            painter.drawText(2 * pad + dot if dot else pad, 0, self.width(), self.height(),
                             Qt.AlignmentFlag.AlignVCenter, label)

    def pointer(self):
        if self.native:
            return self.native.pointer()
        point = QCursor.pos()
        return point.x(), point.y()

    def mousePressEvent(self, event):
        if self.editing and event.button() == Qt.MouseButton.LeftButton:
            hwnd = int(self.winId())
            rect = self.native.current_rect(hwnd) if self.native else Rect(self.x(), self.y(), self.width(), self.height())
            x, y = self.pointer()
            if rect:
                self.offset = (x - rect.x, y - rect.y, rect)

    def mouseMoveEvent(self, event):
        if not self.offset or not self.area:
            return
        dx, dy, rect = self.offset
        x, y = self.pointer()
        x = min(self.area.right - rect.w, max(self.area.x, x - dx))
        y = min(self.area.bottom - rect.h, max(self.area.y, y - dy))
        if self.native:
            self.native.position(int(self.winId()), None, x, y, 0, 0, 0x0015)
        else:
            self.move(x, y)

    def mouseReleaseEvent(self, _):
        if not self.offset or not self.area:
            return
        dx, dy, rect = self.offset
        x, y = self.pointer()
        self.offset = None
        self.drag_finished.emit(min(1, max(0, (x - dx - self.area.x) / max(1, self.area.w - rect.w))),
                                min(1, max(0, (y - dy - self.area.y) / max(1, self.area.h - rect.h))))


class ConfigPanel(QWidget):
    close_requested = Signal()

    def __init__(self, main):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.main = main
        self.setObjectName("panelWindow")
        self.setWindowTitle("Flask Manager · Configuración")
        self.setMinimumSize(280, 220)
        self.capture_affinity = None
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        title = QLabel("Flask Manager")
        title.setObjectName("section")
        top.addWidget(title, 1)
        self.toggle = QPushButton("Activar")
        self.toggle.setProperty("primary",True)
        self.toggle.setMinimumWidth(112)
        self.toggle.clicked.connect(main.toggle)
        top.addWidget(self.toggle)
        close = QPushButton("Cerrar")
        close.clicked.connect(self.close_requested.emit)
        top.addWidget(close)
        layout.addLayout(top)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setMinimumHeight(52)
        self.summary.setMaximumHeight(95)
        layout.addWidget(self.summary)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll, 1)
        footer = QHBoxLayout()
        calibrate = QPushButton("Calibrar")
        calibrate.clicked.connect(lambda: self.after_draft(main.calibrate))
        footer.addWidget(calibrate)
        move = QPushButton("Editar posición del indicador")
        move.clicked.connect(lambda: self.after_draft(main.desktop.edit_overlay))
        footer.addWidget(move)
        layout.addLayout(footer)
        actions = QHBoxLayout()
        self.pending = QLabel()
        actions.addWidget(self.pending, 1)
        for name, action in (("Aplicar", self.apply), ("Guardar", self.save_close), ("Cancelar", self.close_requested.emit)):
            button = QPushButton(name)
            button.clicked.connect(action)
            actions.addWidget(button)
        layout.addLayout(actions)
        self.shortcut = None
        if main.simulate:
            self.shortcut = QShortcut(self)
            self.shortcut.setAutoRepeat(False)
            self.shortcut.activated.connect(self.close_requested.emit)
        self.form = None
        self.reset()

    def after_draft(self, action):
        if self.form.dirty():
            choice = QMessageBox.question(self, "Cambios pendientes", "¿Guardar la edición antes de continuar?",
                                          QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard |
                                          QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
            if choice == QMessageBox.StandardButton.Cancel:
                return
            if choice == QMessageBox.StandardButton.Save and not self.apply():
                return
            self.reset()
        action()

    def apply(self):
        return self.main.apply_settings(self.form.result_settings())

    def save_close(self):
        if self.apply():
            self.close_requested.emit()

    def discard_allowed(self):
        if not self.form or not self.form.dirty():
            return True
        return QMessageBox.question(self, "Cambios pendientes", "¿Descartar los cambios sin guardar?",
                                    QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                                    QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Discard

    def reset(self):
        if self.form:
            self.scroll.takeWidget().deleteLater()
        self.form = SettingsDialog(self.main.settings, embedded=True)
        self.form.setWindowFlags(Qt.WindowType.Widget)
        self.form.saved.connect(lambda: self.main.apply_settings(self.form.result_settings()))
        self.form.cancelled.connect(self.close_requested.emit)
        self.form.changed.connect(lambda: self.pending.setText("Cambios pendientes" if self.form.dirty() else ""))
        self.pending.clear()
        self.scroll.setWidget(self.form)
        if self.shortcut:
            self.shortcut.setKey(key_sequence(self.main.settings.panel_key))

    def refresh(self, dashboard, last_reading):
        main = self.main
        self.toggle.setText("Desactivar" if dashboard.state.running else "Activar")
        self.toggle.setEnabled(dashboard.detected and not dashboard.monitoring)
        # Al configurar no se captura ni se reutiliza una lectura anterior.
        values = "Vida — · Maná —"
        if last_reading:
            reading, at = last_reading
            def percent(number):
                return "—" if number is None else f"{number:.1f} %"

            values = (f"Última lectura, hace {int(monotonic() - at)} s · "
                      f"Vida {percent(reading.life)} · Maná {percent(reading.mana)}")
        timers = " · ".join(f"{n} · {label.text()}" for n, (_, _, _, label) in enumerate(main.cards, 1))
        self.summary.setText("\n".join(filter(None, (
            f"{dashboard.state.status.value} · {values}",
            f"Temporizadores · {timers}", main.capture_status.text(), main.notice.text(),
        ))))

    def closeEvent(self, event):
        event.ignore()
        self.close_requested.emit()


class DesktopShell:
    def __init__(self, main):
        self.main = main
        self.native = WindowsOverlay() if not main.simulate and sys.platform == "win32" else None
        self.compact = Compact(self.native)
        self.compact.drag_finished.connect(self.save_position)
        self.panel = ConfigPanel(main)
        self.panel.close_requested.connect(self.close_panel)
        self.panel_open = False
        self.dashboard = None
        self.current_target = None
        self.last_reading = None
        self.last_sample = None
        self.panel_seen = 0
        self.editing = False
        self.overlay_hwnd = None
        self.compact_affinity = None
        self.tray = None
        self.tray_status = None
        self.hint_shown = (main.path.parent / "tray-help-shown").exists()
        if not main.simulate and QSystemTrayIcon.isSystemTrayAvailable():
            self.setup_tray()

    def setup_tray(self):
        self.tray = QSystemTrayIcon(self.main)
        menu = QMenu(self.main)
        menu.addAction("Abrir Flask Manager", self.main.restore)
        self.tray_toggle = menu.addAction("Activar", self.main.toggle)
        menu.addAction("Abrir configuración", self.open_configuration)
        self.tray_overlay = menu.addAction("Ocultar overlay", self.switch_overlay)
        self.tray_edit = menu.addAction("Editar posición del overlay", self.edit_overlay)
        menu.addSeparator()
        menu.addAction("Salir completamente", self.main.exit_application)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_activated)
        self.tray.setIcon(color_icon(LEVELS[Status.OFF][1]))
        self.tray.show()

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.main.restore()

    def on_hidden(self):
        if self.tray and not self.hint_shown:
            self.tray.showMessage("Flask Manager sigue abierto", "Haz doble clic en el icono para volver. Usa Salir completamente para finalizar.")
            self.hint_shown = True
            try:
                self.main.path.parent.mkdir(parents=True, exist_ok=True)
                (self.main.path.parent / "tray-help-shown").touch()
            except OSError:
                pass

    def open_configuration(self):
        if self.dashboard and self.dashboard.target and self.dashboard.target.bounds:
            if not self.panel_open:
                self.toggle_panel()
        else:
            self.main.restore()
            self.main.edit_settings()

    def switch_overlay(self):
        desktop = self.main.settings.desktop
        self.main.apply_settings(replace(self.main.settings, desktop=replace(desktop, overlay_visible=not desktop.overlay_visible)))

    def interaction(self):
        if self.main.runtime:
            self.main.runtime.request("interaction", self.panel_open or self.editing)

    def toggle_panel(self):
        if self.panel_open:
            self.close_panel()
        elif self.main.settings_dialog:
            self.main.settings_dialog.raise_()
            self.main.settings_dialog.activateWindow()
        elif self.dashboard and self.dashboard.target and self.dashboard.target.bounds and not self.main.calibrating:
            self.panel_open = True
            self.interaction()
            self.panel.reset()
            self.place_panel()
            self.panel.show()
            self.place_panel()
            self.panel.raise_()
            self.panel.activateWindow()

    def close_panel(self, restore=True):
        if not self.panel_open:
            return
        if restore and not self.panel.discard_allowed():
            return
        self.panel_open = False
        self.panel.hide()
        self.interaction()
        if restore and self.dashboard and self.dashboard.target:
            self.focus_target(self.dashboard.target)

    def focus_target(self, target):
        if self.native and target.hwnd != 1:
            return bool(self.native.focus(target.hwnd))
        if self.main.test_window is not None:
            self.main.test_window.raise_()
            self.main.test_window.activateWindow()
        return False

    def available(self, target):
        return self.native.available(target) if self.native and target.hwnd != 1 else Rect(*target.bounds)

    def place_panel(self):
        target = self.dashboard.target
        if not target or not target.bounds:
            return
        area = self.available(target)
        if not area:
            return
        opts = self.main.settings.desktop
        native = self.native if target.hwnd != 1 else None
        scale = target.dpi / 96 if native else 1
        width, height = min(area.w, round(opts.panel_width * scale)), min(area.h, round(opts.panel_height * scale))
        rect = anchor(area, width, height, opts.panel_x, opts.panel_y)
        if native:
            native.place(int(self.panel.winId()), rect)
            affinity = int(self.panel.winId()), not opts.include_in_captures
            if affinity != self.panel.capture_affinity and native.exclude_from_capture(*affinity):
                self.panel.capture_affinity = affinity
        else:
            self.panel.setGeometry(rect.x, rect.y, rect.w, rect.h)

    def edit_overlay(self):
        if not self.dashboard or not self.dashboard.target or not self.dashboard.target.bounds:
            return
        if self.editing:
            self.finish_edit()
            return
        self.editing = True
        self.compact.set_editing(True)
        self.interaction()
        if self.panel_open:
            self.panel.hide()
        self.focus_target(self.dashboard.target)
        self.update_compact()
        if not self.compact.isVisible():
            self.finish_edit()

    def finish_edit(self):
        self.editing = False
        self.compact.set_editing(False)
        self.interaction()
        if self.panel_open and not self.main.calibrating:
            self.panel.show()
            self.panel.activateWindow()

    def save_position(self, x, y):
        settings = self.main.settings
        self.finish_edit()
        self.main.apply_settings(replace(settings, desktop=replace(settings.desktop, x=x, y=y, overlay_visible=True)))

    def update_compact(self):
        d = self.dashboard
        compact, opts = self.compact, self.main.settings.desktop
        target = d.target
        show = (target and target.bounds and not self.main.calibrating
                and (self.editing or opts.overlay_visible and (opts.text or opts.indicator)))
        if not show or (self.main.simulate and not (self.main.test_window and self.main.test_window.isVisible())):
            compact.hide()
            return
        if compact.offset:
            return
        area = self.available(target)
        if not area:
            compact.hide()
            return
        compact.area = area
        width, height = compact.update_view(display_status(d), opts)
        native = self.native if target.hwnd != 1 else None
        scale = target.dpi / 96 if native else 1
        rect = anchor(area, max(1, round(width * scale)), max(1, round(height * scale)), opts.x, opts.y,
                      () if self.editing else capture_regions(self.main.settings, Rect(*target.bounds)))
        if not rect:
            compact.hide()
            return
        hwnd = int(compact.winId())
        if native:
            occluded, above, topmost = native.occluders(target.hwnd, hwnd, rect)
            if occluded:
                compact.hide()
                return
            if not native.place(hwnd, rect, target.hwnd, above, topmost):
                compact.hide()
                return
            affinity = hwnd, not opts.include_in_captures
            if affinity != self.compact_affinity and native.exclude_from_capture(*affinity):
                self.compact_affinity = affinity
            if hwnd != self.overlay_hwnd:
                if self.main.runtime:
                    self.main.runtime.request("overlay_handle", hwnd)
                self.overlay_hwnd = hwnd
        else:
            compact.setGeometry(rect.x, rect.y, rect.w, rect.h)
        if not compact.isVisible():
            compact.show()

    def refresh(self, dashboard):
        self.dashboard = dashboard
        identity = dashboard.target.identity if dashboard.target else None
        if identity != self.current_target or not (dashboard.state.running or dashboard.monitoring):
            self.last_reading = self.last_sample = None
        self.current_target = identity
        sample = dashboard.sample
        if ((dashboard.state.running or dashboard.monitoring) and sample is not self.last_sample and sample and not sample.error
                and any(value is not None for value in (sample.life, sample.mana))):
            self.last_sample = sample
            self.last_reading = (sample, monotonic())
        if dashboard.panel_sequence != self.panel_seen:
            self.panel_seen = dashboard.panel_sequence
            self.toggle_panel()
            if not self.panel_open:
                self.interaction()
        if ((not dashboard.target or not dashboard.target.bounds) and not self.main.calibrating):
            if not (self.panel_open and self.panel.form.dirty()):
                self.close_panel(restore=False)
            if self.editing:
                self.finish_edit()
        if self.panel_open and not self.main.calibrating:
            self.place_panel()
            self.panel.refresh(dashboard, self.last_reading)
        self.update_compact()
        if self.tray:
            status = display_status(dashboard)
            if status != self.tray_status:
                self.tray_status = status
                self.tray.setIcon(color_icon(LEVELS[status][1]))
                self.tray.setToolTip(f"Flask Manager · {LEVELS[status][0]}")
            self.tray_toggle.setText("Desactivar" if dashboard.state.running else "Activar")
            self.tray_toggle.setEnabled(dashboard.detected and not dashboard.monitoring)
            self.tray_overlay.setText("Ocultar overlay" if self.main.settings.desktop.overlay_visible else "Mostrar overlay")
            self.tray_edit.setEnabled(bool(dashboard.target and dashboard.target.bounds))

    def shutdown(self):
        self.panel.hide()
        self.compact.hide()
        if self.tray:
            self.tray.hide()
