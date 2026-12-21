import os

import pytest
from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from config.settings import Settings, load
from gui.calibration_window import CalibrationDialog
from gui.main_window import STYLE, MainWindow


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    application = QApplication.instance() or QApplication([])
    application.setStyleSheet(STYLE)
    return application


def test_simulator_ui_f8_controls_and_persistence(app, tmp_path):
    path = tmp_path / "settings.json"
    window = MainWindow(simulate=True, path=path)
    window.show()
    app.processEvents()
    assert window.status.text() == "INACTIVO"
    window.sim_life.setValue(40)
    window.sim_mana.setValue(20)
    QTest.keyClick(window, Qt.Key.Key_F8)
    assert window.status.text() == "ACTIVO"
    assert [line[-1] for line in window.log.toPlainText().splitlines()] == ["1", "2", "3", "4", "5"]
    window.sim_focus.setChecked(False)
    window.refresh()
    assert "PÉRDIDA DE FOCO" in window.status.text()
    window.sim_focus.setChecked(True)
    window.sim_error.setChecked(True)
    window.refresh()
    assert window.status.text() == "ERROR DE CAPTURA"
    QTest.mouseClick(window.toggle_button, Qt.MouseButton.LeftButton)
    assert window.status.text() == "INACTIVO"
    assert window.apply_settings(window.settings)
    assert load(path)[0] == Settings()
    window.close()


def test_calibration_ui_draw_move_resize_and_preview(app):
    window = CalibrationDialog(Image.new("RGB", (960, 540), "#290e27"), Settings())
    window.show()
    app.processEvents()
    canvas = window.canvas
    origin = canvas.frame.topLeft().toPoint()

    def drag(start, end):
        QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(canvas, end)
        QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=end)
        app.processEvents()

    drag(origin + QPoint(70, 110), origin + QPoint(150, 175))
    first = window.result_settings().life.text_region
    assert first and not window.preview.pixmap().isNull()
    drag(origin + QPoint(105, 135), origin + QPoint(124, 148))
    moved = window.result_settings().life.text_region
    assert moved.x > first.x and moved.y > first.y and moved.w == pytest.approx(first.w)
    corner = canvas.rect_for(moved).bottomRight().toPoint()
    drag(corner, corner + QPoint(19, 15))
    larger = window.result_settings().life.text_region
    assert larger.w > moved.w and larger.h > moved.h
    window.reject()
