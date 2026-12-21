from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from collections import deque
from threading import Event
from time import monotonic

from PIL.ImageQt import ImageQt
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy, QVBoxLayout, QWidget, QCheckBox, QInputDialog, QGridLayout, QScrollArea,
)

from gui.flask_settings import decimal
from vision.calibration import crop, relative
from vision.comparison import compare, describe, reference

REGIONS = {
    ("life", "text_region"): ("Vida · texto", "#fd8884"),
    ("life", "orb_region"): ("Vida · esfera", "#f44855"),
    ("mana", "text_region"): ("Maná · texto", "#99d1ff"),
    ("mana", "orb_region"): ("Maná · esfera", "#52aaff"),
}


class Canvas(QWidget):
    edited = Signal(object)

    def __init__(self, image, regions):
        super().__init__()
        self.pixmap = QPixmap.fromImage(ImageQt(image.convert("RGB")))
        self.regions = regions
        self.current = next(iter(REGIONS))
        self.zoom = None
        self.center = QPointF(.5, .5)
        self.pan = None
        self.history = deque(maxlen=80)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.draft = None
        self.start = None
        self.original = None
        self.operation = None
        self.setMinimumSize(240, 180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.CrossCursor)

    @property
    def frame(self):
        width, height = self.pixmap.width(), self.pixmap.height()
        scale = self.zoom or min(self.width() / width, self.height() / height)
        width, height = width * scale, height * scale
        left = self.width() / 2 - self.center.x() * width
        top = self.height() / 2 - self.center.y() * height
        return QRectF(left, top, width, height)

    def set_zoom(self, scale, pivot=None):
        pivot = pivot if pivot is not None else QPointF(self.rect().center())
        old = self.frame
        x = (pivot.x() - old.x()) / old.width()
        y = (pivot.y() - old.y()) / old.height()
        self.zoom = None if scale is None else max(.04, min(32, scale))
        if scale is None:
            self.center = QPointF(.5, .5)
        else:
            self.center = QPointF(x - (pivot.x() - self.width()/2) / self.frame.width(),
                                  y - (pivot.y() - self.height()/2) / self.frame.height())
        self.update()

    def magnify(self, factor, pivot=None):
        self.set_zoom(self.frame.width() / self.pixmap.width() * factor, pivot)

    def wheelEvent(self, event):
        self.magnify(1.25 ** (event.angleDelta().y() / 120), event.position())
        event.accept()

    def change(self, region):
        if self.regions[self.current] != region:
            self.history.append((self.current, self.regions[self.current]))
            self.regions[self.current] = region
            self.edited.emit(self.current)
            self.update()

    def undo(self):
        if self.history:
            key, region = self.history.pop()
            self.regions[key] = region
            self.edited.emit(key)
            self.update()

    def keyPressEvent(self, event):
        directions = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                      Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}
        region = self.regions.get(self.current)
        if region is None or event.key() not in directions:
            return super().keyPressEvent(event)
        dx, dy = directions[event.key()]
        width, height = self.pixmap.width(), self.pixmap.height()
        x, y, w, h = region.pixels(width, height)
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            w, h = min(width-x, max(4, w+dx)), min(height-y, max(4, h+dy))
        else:
            x, y = max(0, min(width-w, x+dx)), max(0, min(height-h, y+dy))
        self.change(relative(x, y, x+w, y+h, width, height))

    def rect_for(self, region):
        return QRectF(self.frame.x() + region.x * self.frame.width(),
                      self.frame.y() + region.y * self.frame.height(),
                      region.w * self.frame.width(), region.h * self.frame.height())

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#100e0c"))

        painter.drawPixmap(self.frame, self.pixmap, QRectF(self.pixmap.rect()))
        order = [key for key in REGIONS if key != self.current] + [self.current]
        for key in order:
            region = self.regions.get(key)
            rect = self.draft if key == self.current and self.draft is not None else (
                self.rect_for(region) if region else None)
            if rect is None:
                continue
            color = QColor(REGIONS[key][1])
            painter.setPen(QPen(color, 2 if key == self.current else 1))
            painter.drawRect(rect)
            if key == self.current:
                for point in (rect.topLeft(), rect.bottomRight()):
                    painter.fillRect(QRectF(point.x() - 4, point.y() - 4, 8, 8), color)

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self.pan = event.position()
            return
        if event.button() != Qt.MouseButton.LeftButton or not self.frame.contains(event.position()):
            return
        self.start = event.position()
        region = self.regions.get(self.current)
        self.original = self.rect_for(region) if region else None
        self.operation = "draw"
        if self.original and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            if (self.start - self.original.bottomRight()).manhattanLength() <= 11:
                self.operation = "bottom"
            elif (self.start - self.original.topLeft()).manhattanLength() <= 11:
                self.operation = "top"
            elif self.original.contains(self.start):
                self.operation = "move"

    def mouseMoveEvent(self, event):
        if self.pan is not None:
            delta = event.position() - self.pan
            self.center -= QPointF(delta.x() / self.frame.width(), delta.y() / self.frame.height())
            self.pan = event.position()
            self.update()
            return
        if self.start is None:
            return
        point = QPointF(min(self.frame.right(), max(self.frame.left(), event.position().x())),
                        min(self.frame.bottom(), max(self.frame.top(), event.position().y())))
        if self.operation == "move":
            point = self.original.topLeft() + (point - self.start)
            point.setX(min(self.frame.right() - self.original.width(), max(self.frame.left(), point.x())))
            point.setY(min(self.frame.bottom() - self.original.height(), max(self.frame.top(), point.y())))
            self.draft = QRectF(point, self.original.size())
        elif self.operation == "top":
            self.draft = QRectF(point, self.original.bottomRight()).normalized()
        elif self.operation == "bottom":
            self.draft = QRectF(self.original.topLeft(), point).normalized()
        else:
            self.draft = QRectF(self.start, point).normalized()
        self.update()

    def mouseReleaseEvent(self, event):
        self.pan = None
        if self.start is None:
            return
        if (event.position() - self.start).manhattanLength() >= 2:
            self.mouseMoveEvent(event)
        rect = self.draft
        self.start = self.draft = None
        if rect is not None:
            sx = self.pixmap.width() / self.frame.width()
            sy = self.pixmap.height() / self.frame.height()
            try:
                self.change(relative(
                    (rect.left() - self.frame.x()) * sx, (rect.top() - self.frame.y()) * sy,
                    (rect.right() - self.frame.x()) * sx, (rect.bottom() - self.frame.y()) * sy,
                    self.pixmap.width(), self.pixmap.height()))
            except ValueError:
                pass
        self.update()


class CalibrationDialog(QDialog):
    def __init__(self, image, settings, parent=None, capture=None):
        super().__init__(parent)
        self.setWindowTitle("Calibración visual")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
        self.resize(1150, 760)
        self.capture = capture
        self.capture_job = None
        self.capture_time = monotonic()
        self.cancel = Event()
        self.revision = 0
        self.results = {}
        self.closed = False
        self.image = image
        self.settings = settings
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = None
        layout = QVBoxLayout(self)
        instructions = QLabel("Arrastra para dibujar. Mueve un recuadro desde dentro o redimensiónalo desde una esquina. "
                              "Rueda para zoom, botón derecho para desplazar. Flechas para mover un píxel, Mayús + flechas para cambiar tamaño.")
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        tips = QLabel("Para OCR, aísla una sola línea. Para esfera, ajusta el recuadro al borde circular.")
        tips.setWordWrap(True)
        layout.addWidget(tips)
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.canvas = Canvas(image, {key: getattr(getattr(settings, key[0]), key[1]) for key in REGIONS})
        body.addWidget(self.canvas, 1)

        sidebar = QVBoxLayout()
        side = QWidget()
        side.setLayout(sidebar)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(side)
        scroll.setMinimumWidth(320)
        body.addWidget(scroll)
        toolbar = QHBoxLayout()
        layout.insertLayout(layout.indexOf(body), toolbar)
        for title, action in (("−", lambda: self.canvas.magnify(.8)), ("+", lambda: self.canvas.magnify(1.25)),
                              ("100 %", lambda: self.canvas.set_zoom(1 / self.canvas.devicePixelRatioF())),
                              ("Ajustar", lambda: self.canvas.set_zoom(None)), ("Deshacer región", self.canvas.undo)):
            button = QPushButton(title)
            button.clicked.connect(action)
            toolbar.addWidget(button)
        self.snap = QPushButton("Actualizar captura")
        self.snap.clicked.connect(self.request_capture)
        self.snap.setEnabled(capture is not None)
        toolbar.addWidget(self.snap)
        self.live = QCheckBox("En directo")
        self.live.setEnabled(capture is not None)
        toolbar.addWidget(self.live)
        self.age = QLabel()
        toolbar.addWidget(self.age)
        self.coords = QLabel()
        sidebar.addWidget(self.coords)
        self.options = QComboBox()
        for key, (label, _) in REGIONS.items():
            self.options.addItem(label, key)
        self.options.currentIndexChanged.connect(self.refresh)
        sidebar.addWidget(self.options)
        self.preview = QLabel("Dibuja una región")
        self.preview.setFixedSize(235, 165)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet("background: #100e0c; border: 1px solid #745630")
        sidebar.addWidget(self.preview)
        clear = QPushButton("Borrar región")
        clear.clicked.connect(self.clear_region)
        sidebar.addWidget(clear)

        form = QFormLayout()
        self.levels = {}
        for kind, label in (("life", "Vida"), ("mana", "Maná")):
            reader = getattr(settings, kind)
            empty = decimal(reader.empty * 100, 0, 95, " %")
            full = decimal(reader.full * 100, 5, 100, " %")
            form.addRow(f"{label} · esfera vacía", empty)
            form.addRow(f"{label} · esfera llena", full)
            self.levels[kind] = (empty, full)
        sidebar.addLayout(form)
        assist = QGridLayout()
        for i, (title, action) in enumerate((("Registrar vacía", "empty"), ("Registrar llena", "full"),
                                              ("Referencia conocida", "known"), ("Restablecer", "reset"))):
            button = QPushButton(title)
            button.clicked.connect(lambda _, action=action: self.assist(action))
            assist.addWidget(button, i//2, i%2)
        sidebar.addLayout(assist)
        self.methods = QComboBox()
        self.methods.addItem("Comparar ambos recursos", None)
        for kind, method in REGIONS:
            self.methods.addItem(REGIONS[kind, method][0], (kind, "ocr" if method == "text_region" else "orb"))
        sidebar.addWidget(self.methods)
        self.test = QPushButton("Probar lectura")
        self.test.clicked.connect(self.test_reading)
        sidebar.addWidget(self.test)
        self.readout = QLabel()
        self.readout.setWordWrap(True)
        self.readout.setFixedWidth(235)
        sidebar.addWidget(self.readout)
        sidebar.addStretch()

        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        controls.button(QDialogButtonBox.StandardButton.Save).setText("Guardar regiones")
        controls.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        controls.accepted.connect(self.accept)
        controls.rejected.connect(self.reject)
        layout.addWidget(controls)
        self.canvas.edited.connect(self.refresh)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_reading)
        self.finished.connect(self.cleanup)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.poll_capture)
        self.clock.start(200)
        self.methods.currentIndexChanged.connect(self.refresh)
        self.refresh()
        self.poll_capture()

    def refresh(self, *_):
        self.revision += 1
        self.results.clear()
        self.readout.clear()
        key = tuple(self.options.currentData())
        self.canvas.current = key
        self.canvas.update()
        region = self.canvas.regions.get(key)
        self.coords.setText("Sin región" if not region else "X %d · Y %d · %d × %d px" % region.pixels(*self.image.size))
        if region:
            preview = QPixmap.fromImage(ImageQt(crop(self.image, region).convert("RGB")))
            self.preview.setPixmap(preview.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                  Qt.TransformationMode.SmoothTransformation))
        else:
            self.preview.setText("Dibuja una región")

    def clear_region(self):
        self.canvas.change(None)

    def result_settings(self):
        readers = {}
        for kind, (empty, full) in self.levels.items():
            if full.value() - empty.value() < 5:
                raise ValueError("Los niveles vacío y lleno deben diferir al menos 5 puntos.")
            readers[kind] = replace(
                getattr(self.settings, kind), empty=empty.value() / 100, full=full.value() / 100,
                text_region=self.canvas.regions[kind, "text_region"], orb_region=self.canvas.regions[kind, "orb_region"])
        return replace(self.settings, **readers)

    def accept(self):
        try:
            self.result_settings()
        except ValueError as exc:
            self.readout.setText(str(exc))
            return
        super().accept()

    def test_reading(self):
        if self.future is not None and not self.future.done():
            return
        try:
            settings = self.result_settings()
        except ValueError as exc:
            self.readout.setText(str(exc))
            return
        self.test.setEnabled(False)
        self.readout.setText("Analizando la captura…")
        self.job_revision = self.revision
        self.future = self.executor.submit(compare, self.image, settings, self.methods.currentData(), self.cancel)
        self.timer.start(40)

    def request_capture(self):
        if self.capture and self.capture_job is None:
            self.capture_job = self.capture(self)
            self.capture_deadline = monotonic() + 5
            self.next_capture = monotonic() + 2

    def poll_capture(self):
        if self.capture_job is not None and not self.capture_job.done() and monotonic() > self.capture_deadline:
            self.capture_job.cancel()
            self.capture_job = None
            self.live.setChecked(False)
            self.setWindowOpacity(1)
            self.raise_()
            self.readout.setText("La ventana no respondió a tiempo. Vuelve a intentar.")
        if self.capture_job is not None and self.capture_job.done():
            try:
                self.image = self.capture_job.result()
                self.canvas.pixmap = QPixmap.fromImage(ImageQt(self.image.convert("RGB")))
                self.capture_time = monotonic()
                self.refresh()
                if self.live.isChecked() and self.test.isEnabled():
                    self.test_reading()
            except Exception as exc:
                self.readout.setText(str(exc))
                self.live.setChecked(False)
            finally:
                self.capture_job = None
                if self.windowOpacity() < 1:
                    self.setWindowOpacity(1)
                    self.raise_()
        mode = "En directo" if self.live.isChecked() else "Estática"
        self.age.setText(f"{mode} · hace {monotonic()-self.capture_time:.1f} s")
        if self.live.isChecked() and self.test.isEnabled() and monotonic() >= getattr(self, "next_capture", 0):
            self.request_capture()

    def assist(self, action):
        kind = self.canvas.current[0]
        empty, full = self.levels[kind]
        try:
            result = self.results.get((kind, "orb"))
            raw = result[0].level if result else None
            known = None
            if action == "known":
                known, ok = QInputDialog.getDouble(self, "Referencia", "Porcentaje conocido", 50, 0, 100, 2)
                if not ok:
                    return
            low, high = reference(action, raw, empty.value()/100, full.value()/100, known)
            empty.setValue(low*100)
            full.setValue(high*100)
            self.test_reading()
        except ValueError as exc:
            self.readout.setText(str(exc))

    def check_reading(self):
        if self.future.done():
            self.timer.stop()
            self.test.setEnabled(True)
            try:
                results = self.future.result()
                if self.revision == self.job_revision:
                    self.results = results
                    self.readout.setText(describe(results))
            except Exception as exc:
                self.readout.setText(f"Error al probar la lectura: {exc}")

    def cleanup(self, _):
        self.timer.stop()
        self.closed = True
        self.clock.stop()
        self.cancel.set()
        if self.capture_job:
            self.capture_job.cancel()
        self.executor.shutdown(wait=True, cancel_futures=True)
