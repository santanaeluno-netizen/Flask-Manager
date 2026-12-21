"""Exile Forge · Santana. Presentation only, no dependencies on a game or a controller."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFontDatabase, QLinearGradient, QPainter, QPen, QPixmap,
                           QPolygonF, QRadialGradient)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

HERE = Path(__file__).resolve().parent
ART = HERE / "art"
STYLE = (HERE / 'forge.qss').read_text(encoding='utf-8')
for token in ("check", "up", "down"):
    STYLE = STYLE.replace(f"__{token.upper()}__", (ART / f"{token}.svg").as_posix())

def install(app):
    """Set colors used by Qt popups, native spin buttons and the scrolling area."""
    from PySide6.QtGui import QPalette
    if not app.property("forgeRegistered"):
        font_id = QFontDatabase.addApplicationFont(str(ART / "Cinzel.ttf"))
        app.setProperty("forgeRegistered", font_id >= 0)
    app.setStyle("Fusion")
    palette = app.palette()
    for name, value in {"Window":"#151310", "WindowText":"#f4e9d5", "Base":"#110f0c",
                        "AlternateBase":"#231f18", "Text":"#faeedb", "Button":"#30291e",
                        "ButtonText":"#ffe6b5", "Highlight":"#775026", "HighlightedText":"#fff5e4",
                        "PlaceholderText":"#b9a888", "Link":"#ffc671", "BrightText":"#fff1d2"}.items():
        palette.setColor(getattr(QPalette.ColorRole, name), QColor(value))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


def label(text='', name='', center=False):
    w = QLabel(text)
    w.setObjectName(name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if center:
        w.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return w


def diamond(p, x, y, n, color='#dbaf63'):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(x-n, y), QPointF(x, y-n), QPointF(x+n, y), QPointF(x, y+n)]))


def gradient(h, top, bottom):
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(top))
    g.setColorAt(1, QColor(bottom))
    return g


def frame(p, w, h, ornate=True):
    p.setBrush(Qt.BrushStyle.NoBrush)
    for inset, color in [(0, '#84663b'), (1, '#070604')]:
        p.setPen(QPen(QColor(color), 1))
        p.drawRect(inset, inset, w-1-2*inset, h-1-2*inset)
    p.setPen(QColor('#ac8751'))
    p.drawLine(0, 0, w-1, 0)
    if ornate:
        for x, sx in ((0,1), (w-1,-1)):
            for y, sy in ((0,1), (h-1,-1)):
                p.setPen(QColor('#efc785'))
                p.drawLine(x, y, x+sx*6, y)
                p.drawLine(x, y, x, y+sy*6)
                diamond(p, x+sx*4, y+sy*4, 1.8)


class Rule(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(10)
        self.setMinimumWidth(16)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event):
        with QPainter(self) as p:
            w = self.width()
            mid = w//2
            p.setPen(QColor('#634a2d'))
            p.drawLine(0, 4, w, 4)
            p.setPen(QColor('#090805'))
            p.drawLine(0, 5, w, 5)
            if w >= 34:
                for d in (-10, 0, 10):
                    diamond(p, mid+d, 4.5, 2 if d else 4, '#c19250' if d else '#ffce7c')


class Brand(QWidget):
    """Shared heading for Exile Forge applications. Qt keeps buttons focusable."""
    def __init__(self, name, version, actions=()):
        super().__init__()
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.mark = QSvgRenderer(str(ART / 'forge.svg'), self)
        row = QHBoxLayout(self)
        row.setContentsMargins(51, 3, 0, 3)
        row.setSpacing(7)
        info = QVBoxLayout()
        info.setSpacing(0)
        first = QHBoxLayout()
        first.setSpacing(10)
        first.addWidget(label(name, "appTitle"))
        first.addWidget(label(version, "version"))
        first.addStretch()
        info.addLayout(first)
        attribution = QHBoxLayout()
        attribution.addWidget(label("by Exile Forge","publisher"))
        attribution.addWidget(label("  ·  Desarrollador Santana","byline"))
        attribution.addStretch()
        info.addLayout(attribution)
        row.addLayout(info, 1)
        if actions:
            buttons = QHBoxLayout()
            buttons.setSpacing(7)
            for widget in actions:
                buttons.addWidget(widget)
            row.addLayout(buttons)
            # Keep the minimum independent of the current arrangement. Qt
            # otherwise caches the wide row for several resize events.
            self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.setMinimumWidth(51 + max(buttons.minimumSize().width(), info.minimumSize().width()))

    def stack_actions(self, stacked):
        line = QHBoxLayout.Direction
        self.layout().setDirection(line.TopToBottom if stacked else line.LeftToRight)

    def paintEvent(self, event):
        with QPainter(self) as p:
            top = 4 if self.layout().direction() == QHBoxLayout.Direction.TopToBottom else (self.height()-45)/2
            self.mark.render(p, QRectF(0, top, 45, 45))


@lru_cache(maxsize=4)
def artwork(name):
    return QPixmap(str(ART / name))


class Plate(QFrame):
    def __init__(self, look="panel"):
        super().__init__()
        self.look = look
        self.setProperty("panel", True)
        self.tint = None
        self.setFrameShape(QFrame.Shape.NoFrame)

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        with QPainter(self) as p:
            root = self.look == 'root'
            top, bottom = {'life':('#2e1a17','#150f0e'), 'mana':('#162231','#0d1118'),
                           'root':('#231e18','#100f0d'), 'slot':('#181511','#100f0c')}.get(
                               self.look, ('#25211b','#13110d'))
            p.fillRect(self.rect(), gradient(h, top, bottom))
            if self.look == 'forge':
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                img = artwork("forge.jpg")
                dw = min(w*.59, h*4.85)
                dy = (h - dw*img.height()/max(1,img.width())) / 2.0
                p.drawPixmap(QRectF(w-dw,dy,dw,h-2*dy), img, QRectF(img.rect()))
                shade = QLinearGradient(0, 0, w, 0)
                for t, col in ((0, '#16130f'), (.38, '#17140f'), (.58, '#d3120f0b'), (.79,'#15100f09'), (1,'#680a0804')):
                    shade.setColorAt(t, QColor(col))
                p.fillRect(self.rect(), shade)
            if self.tint:
                glow = QRadialGradient(w*.5,h*.34,min(w*.76,h*.63))
                color = QColor(self.tint)
                color.setAlpha(49)
                glow.setColorAt(0, color)
                color.setAlpha(0)
                glow.setColorAt(1, color)
                p.fillRect(self.rect(), glow)
            if root and h>10:
                p.setPen(QColor('#58442c'))
                p.drawRect(4,4,w-9,h-9)
            frame(p,w,h,self.look not in ('life','mana'))


@lru_cache(maxsize=8)
def atlas(height):
    # Downsample once at the actual monitor scale. Rendering small details directly
    # from a 1536px image at every timer update causes flicker and aliasing.
    source = artwork("flasks.png")
    return source.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)


class FlaskArt(QWidget):
    """The atlas only illustrates slot types. It never infers the flask equipped in-game."""
    # Centers of six hand-placed illustrations, in source pixels.
    CENTERS = ((294,249),(769,249),(1234,249),(284,747),(769,747),(1230,747))
    COLORS = ('#cf3028','#245ac4','#b77822','#1f9960','#894bba','#2990a5')
    def __init__(self):
        super().__init__()
        self.index = 0
        self.lit = True
        self.setFixedHeight(86)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName('Ilustración del frasco')
        self.setToolTip("Ilustración de la ranura según su configuración.")

    def paintEvent(self, event):
        w,h = self.width(),self.height()
        x,y = self.CENTERS[self.index]
        side = min(h,w)
        bitmap = atlas(round(side * self.devicePixelRatioF() * 1024 / 494))
        unit = bitmap.height()/1024
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            p.setOpacity(1 if self.lit else .36)
            p.drawPixmap(QRectF((w-side*420/494)/2,(h-side)/2,side*420/494,side),bitmap,
                         QRectF((x-210)*unit,(y-247)*unit,420*unit,494*unit))


class FlaskCard(Plate):
    def __init__(self, number, wide=False):
        super().__init__('slot')
        self.number = number
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        box = QVBoxLayout(self)
        box.setContentsMargins(9,9,9,9)
        box.setSpacing(3)
        head = QHBoxLayout()
        head.setSpacing(2)
        self.position = label(f'RANURA {number}', 'slot')
        self.position.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        self.position.setMinimumWidth(10)
        self.key = label('', 'key', True)
        self.key.setAccessibleName(f'Tecla de la ranura {number}')
        head.addWidget(self.position,1)
        head.addWidget(self.key)
        box.addLayout(head)
        self.icon = FlaskArt()
        self.kind = label('', 'kind', True)
        self.rule = label('', 'timing', True)
        self.enabled = label('', 'equipped', True)
        self.timer = label('', 'remaining', True)
        content = box
        if wide:
            row = QHBoxLayout()
            row.setContentsMargins(8, 0, 8, 0)
            self.icon.setFixedSize(112, 124)
            row.addStretch(1)
            row.addWidget(self.icon)
            content = QVBoxLayout()
            content.setSpacing(6)
            content.addStretch()
            row.addLayout(content, 3)
            row.addStretch(1)
            box.addLayout(row)
        else:
            box.addWidget(self.icon)
        for widget in (self.kind,self.rule,self.enabled,self.timer):
            content.addWidget(widget)
        if wide:
            content.addStretch()
        self.rule.setWordWrap(True)
        self.labels = (self.key,self.rule,self.enabled,self.timer)

    def configure(self, slot, title):
        index = {'life':0,'mana':1}.get(slot.kind, 2 + (self.number-3)%4)
        self.tint = FlaskArt.COLORS[index] if slot.enabled else None
        self.icon.index = index
        self.icon.lit = slot.enabled
        self.icon.update()
        self.key.setText(slot.key)
        # Keep very long shortcuts from pushing text out of the slot.
        self.position.setText(f'RANURA {self.number}' if len(slot.key)<=3 else str(self.number))
        self.kind.setText(title)
        if slot.kind == 'utility':
            period = f'{slot.interval:g} s por turno' if slot.group else f'Cada {slot.interval:g} s'
            self.rule.setText(f'{slot.group_label}\n{period}')
            self.rule.setToolTip("Las utilidades de un mismo grupo se turnan según su intervalo.")
        else:
            self.rule.setText(f'< {slot.threshold:g} % · {slot.interval:g} s')
            self.rule.setToolTip("")
        self.enabled.setText('Habilitada' if slot.enabled else 'Deshabilitada')
        self.enabled.setProperty('lit', slot.enabled)
        self.enabled.style().unpolish(self.enabled)
        self.enabled.style().polish(self.enabled)
        self.setAccessibleName(f'Ranura {self.number} · {title} · {slot.key}')
        self.update()


class ProfileDialog(QDialog):
    """A styled chooser. Selection and storage stay in the existing startup flow."""
    def __init__(self, version, choices, previous):
        super().__init__()
        self.setWindowTitle(f"Flask Manager {version}")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        plate = Plate("root")
        layout.addWidget(plate)
        body = QVBoxLayout(plate)
        body.setContentsMargins(20, 9, 20, 18)
        body.setSpacing(10)
        body.addWidget(Brand("Flask Manager", f"v{version}"))
        hero = Plate("forge")
        face = QVBoxLayout(hero)
        face.setContentsMargins(15, 14, 15, 14)
        face.addWidget(label("Elige tu juego", "section"))
        self.hint = label("", "legend")
        face.addWidget(self.hint)
        body.addWidget(hero)
        self.selector = QComboBox()
        self.selector.setAccessibleName("Perfil del juego")
        self.selector.setMinimumHeight(35)
        for code, name in choices.items():
            self.selector.addItem(name, code)
        self.selector.setCurrentIndex(max(0, self.selector.findData(previous)))
        self.selector.currentIndexChanged.connect(self.describe)
        self.describe()
        body.addWidget(self.selector)
        row = QHBoxLayout()
        row.addWidget(label("Preferencias por juego", "legend"))
        row.addStretch(1)
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.confirm = QPushButton("Abrir")
        self.confirm.setProperty("primary", True)
        self.confirm.setDefault(True)
        self.confirm.clicked.connect(self.accept)
        row.addWidget(self.confirm)
        body.addLayout(row)
        self.selector.setFocus()

    def describe(self):
        self.hint.setText("2 frascos · Vida y maná" if self.selector.currentData() == "poe2"
                          else "5 frascos · Vida, maná y utilidad")
