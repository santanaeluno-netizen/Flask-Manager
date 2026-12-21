from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QGridLayout, QGroupBox, QLabel, QSpinBox, QVBoxLayout, QTabWidget, QWidget,
)

from config.settings import Desktop, Slot, UTILITY_GROUPS
from core.keys import KEYS

TYPES = {"life": "Vida", "mana": "Maná", "utility": "Utilidad"}
METHODS = {"auto": "OCR con respaldo de esfera", "ocr": "Solo OCR", "orb": "Solo esfera"}


def selector(options, value):
    combo = QComboBox()
    for key, label in options.items():
        combo.addItem(label, key)
    combo.setCurrentIndex(combo.findData(value))
    return combo


def decimal(value, low, high, suffix):
    spin = QDoubleSpinBox()
    spin.setRange(low, high)
    spin.setDecimals(2)
    spin.setValue(value)
    spin.setSuffix(suffix)
    return spin


class SettingsDialog(QDialog):
    changed = Signal()
    saved = Signal()
    cancelled = Signal()

    def __init__(self, settings, parent=None, embedded=False):
        super().__init__(parent)
        self.setWindowTitle("Configuración")
        self.settings = settings
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        keys = {key: key for key in KEYS}
        tabs = QTabWidget()
        layout.addWidget(tabs)
        rules = QWidget()
        rules_layout = QVBoxLayout(rules)
        tabs.addTab(rules, "Flasks y lectura")
        desktop = QWidget()
        tabs.addTab(desktop, "Escritorio y overlays")
        desktop_form = QFormLayout(desktop)

        panel = QGroupBox("Frascos")
        grid = QGridLayout(panel)
        for column, heading in enumerate(("Ranura", "Habilitada", "Tecla", "Tipo", "Grupo", "Umbral", "Intervalo")):
            if heading != "Grupo" or settings.profile == "poe1":
                grid.addWidget(QLabel(heading), 0, column)
        self.slots = []
        for index, slot in enumerate(settings.slots, 1):
            active = QCheckBox()
            active.setChecked(slot.enabled)
            key = selector(keys, slot.key)
            types = {k: TYPES[k] for k in ("life", "mana")} if settings.profile == "poe2" else TYPES
            kind = selector(types, slot.kind)
            threshold = decimal(slot.threshold, 0, 100, " %")
            interval = decimal(slot.interval, 0.1, 3600, " s")
            group = selector({None: "Independiente", **{g: f"Grupo {g}" for g in UTILITY_GROUPS}}, slot.group)
            group.setAccessibleName(f"Grupo de la ranura {index}")
            group.setToolTip("Las utilidades del mismo grupo alternan por orden de ranura.")
            threshold.setEnabled(slot.kind != "utility")

            def update_type(_, kind=kind, group=group, threshold=threshold):
                utility = kind.currentData() == "utility"
                if not utility:
                    group.setCurrentIndex(0)
                group.setVisible(utility)
                threshold.setEnabled(not utility)

            kind.currentIndexChanged.connect(update_type)
            grid.addWidget(QLabel(str(index)), index, 0)
            for column, widget in enumerate((active, key, kind, group, threshold, interval), 1):
                grid.addWidget(widget, index, column)
            group.setVisible(slot.kind == "utility")
            self.slots.append((active, key, kind, group, threshold, interval))
        rules_layout.addWidget(panel)

        reading = QGroupBox("Lectura de recursos")
        form = QFormLayout(reading)
        self.readers = []
        for kind in ("life", "mana"):
            options = getattr(settings, kind)
            method = selector(METHODS, options.method)
            maximum = QSpinBox()
            maximum.setRange(0, 10_000_000)
            maximum.setSpecialValueText("Automático")
            maximum.setValue(options.maximum or 0)
            form.addRow(f"{TYPES[kind]} · método", method)
            form.addRow(f"{TYPES[kind]} · máximo manual", maximum)
            self.readers.append((kind, method, maximum))
        rules_layout.addWidget(reading)
        rules_layout.addStretch()
        self.hotkey = selector(keys, settings.hotkey)
        self.panel_key = selector(keys, settings.panel_key)
        desktop_form.addRow("Tecla de activación", self.hotkey)
        desktop_form.addRow("Tecla del panel", self.panel_key)
        self.desktop = {}
        for field, title in {
            "minimize_to_tray": "Minimizar a la bandeja", "close_to_tray": "Cerrar a la bandeja",
            "include_in_captures": "Incluir overlays en capturas y grabaciones",
            "overlay_visible": "Mostrar overlay compacto", "indicator": "Mostrar punto", "text": "Mostrar texto",
        }.items():
            control = QCheckBox()
            control.setChecked(getattr(settings.desktop, field))
            self.desktop[field] = control
            desktop_form.addRow(title, control)
        geometry = QGridLayout()
        desktop_form.addRow(geometry)
        for n, (field, title, low, high, suffix) in enumerate((
            ("x", "Indicador X", 0, 100, " %"), ("y", "Indicador Y", 0, 100, " %"),
            ("opacity", "Opacidad", 20, 100, " %"), ("scale", "Escala", 65, 200, " %"),
            ("size", "Tamaño del punto", 5, 30, " px"), ("panel_width", "Ancho del panel", 420, 1800, " px"),
            ("panel_x", "Panel X", 0, 100, " %"), ("panel_y", "Panel Y", 0, 100, " %"),
            ("panel_height", "Alto del panel", 300, 1400, " px"),
        )):
            value = getattr(settings.desktop, field)
            if suffix == " %":
                control = decimal(value * 100, low, high, suffix)
            else:
                control = QSpinBox()
                control.setRange(low, high)
                control.setSuffix(suffix)
                control.setValue(value)
            self.desktop[field] = control
            row, col = divmod(n, 2)
            geometry.addWidget(QLabel(title), row, 2 * col)
            geometry.addWidget(control, row, 2 * col + 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setProperty("primary", True)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar configuración")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cerrar panel" if embedded else "Cancelar")
        buttons.accepted.connect(self.saved.emit if embedded else self.accept)
        buttons.rejected.connect(self.cancelled.emit if embedded else self.reject)
        if not embedded:
            layout.addWidget(buttons)
        else:
            buttons.deleteLater()
        self.initial = self.result_settings()
        for widget in self.findChildren(QWidget):
            for signal in ("valueChanged", "currentIndexChanged", "toggled"):
                if hasattr(widget, signal):
                    getattr(widget, signal).connect(lambda *_: self.changed.emit())
                    break

    def dirty(self):
        return self.result_settings() != self.initial

    def result_settings(self):
        slots = tuple(Slot(key.currentData(), kind.currentData(), active.isChecked(),
                           threshold.value(), interval.value(), group.currentData())
                      for active, key, kind, group, threshold, interval in self.slots)
        readers = {kind: replace(getattr(self.settings, kind), method=method.currentData(),
                                 maximum=maximum.value() or None)
                   for kind, method, maximum in self.readers}
        values = {name: (control.isChecked() if isinstance(control, QCheckBox) else
                         control.value() if isinstance(control, QSpinBox) else control.value() / 100)
                  for name, control in self.desktop.items()}
        return replace(self.settings, slots=slots, hotkey=self.hotkey.currentData(),
                       panel_key=self.panel_key.currentData(), desktop=Desktop(**values), **readers)
