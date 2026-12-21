import ctypes as ct
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from config.settings import Reader, Region, Settings, load, parse, save
from core.overlay_layout import Rect, anchor, capture_regions
from core.session_manager import Status
from core.windows_overlay import WindowsOverlay
from gui.desktop import LEVELS
from gui.main_window import MainWindow


@pytest.fixture(scope="module")
def application():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def test_migration_preserves_v10_rules_calibration_and_a_conflicting_f9():
    original = asdict(Settings(hotkey="F9", life=Reader(text_region=Region(.2, .1, .1, .1))))
    del original["panel_key"]
    del original["desktop"]
    migrated = parse(original)
    assert migrated.panel_key == "F10"
    assert migrated.hotkey == "F9"
    assert migrated.life.text_region == Region(.2, .1, .1, .1)
    assert migrated.slots == Settings().slots


@pytest.mark.parametrize("panel", ("F8", "1", "INVALID"))
def test_panel_key_conflict_rejected(panel):
    with pytest.raises(ValueError, match="tecla del panel"):
        parse(asdict(Settings(panel_key=panel)))


def test_overlay_geometry_opacity_and_flags_roundtrip(tmp_path):
    settings = Settings()
    desktop = replace(settings.desktop, overlay_visible=False, indicator=True, text=False,
                      x=.1, y=.9, opacity=.55, scale=1.2, size=16,
                      panel_width=830, panel_height=450, panel_x=.85, panel_y=.2,
                      minimize_to_tray=False, close_to_tray=False)
    settings = replace(settings, desktop=desktop)
    path = tmp_path / "Espacio áé" / "settings.json"
    save(path, settings)
    assert load(path) == (settings, "")
    assert "running" not in path.read_text(encoding="utf-8")


def test_relative_overlay_tracks_resolution_dpi_and_negative_monitor():
    assert anchor(Rect(0, 0, 1920, 1080), 110, 22, 1, 0) == Rect(1810, 0, 110, 22)
    assert anchor(Rect(-1600, 80, 1600, 900), 165, 33, 1, 0) == Rect(-165, 80, 165, 33)
    assert anchor(Rect(-700, 120, 700, 500), 165, 33, 1, 0) == Rect(-165, 120, 165, 33)
    assert anchor(Rect(0, 0, 100, 100), 110, 22, 0, 0) is None


def test_overlay_avoids_all_selected_capture_areas():
    settings = Settings(life=Reader("auto", text_region=Region(.8, 0, .2, .4),
                                     orb_region=Region(.6, 0, .2, .4)),
                        mana=Reader("ocr", orb_region=Region(0, 0, .4, .3)))
    bounds = Rect(-1000, 50, 1000, 600)
    regions = capture_regions(settings, bounds)
    assert len(regions) == 2
    position = anchor(bounds, 100, 36, 1, 0, regions)
    assert position and not any(position.intersects(region) for region in regions)
    assert anchor(bounds, 100, 36, 1, 0, (bounds,)) is None


def test_native_occlusion_respects_monitor_and_excludes_own_indicator():
    native = WindowsOverlay.__new__(WindowsOverlay)
    native.extended = lambda *_: 0
    native.window = lambda hwnd, _: {8: 9, 9: 10}.get(hwnd)
    native.visible = lambda _: True
    native.iconic = lambda _: False
    native.rect = lambda *_: False
    foreign = Rect(1920, 0, 1100, 1080)

    def attribute(hwnd, kind, pointer, _):
        if kind == 9:
            rect = pointer._obj
            found = foreign if hwnd == 10 else Rect(1700, 0, 220, 1080)
            rect.left, rect.top, rect.right, rect.bottom = found.x, found.y, found.right, found.bottom
        return 0

    native.attribute = attribute
    proposal = Rect(1800, 10, 70, 24)
    assert native.occluders(8, 9, proposal) == (False, 10, False)
    foreign = Rect(1550, 0, 330, 500)
    assert native.occluders(8, 9, proposal) == (True, 10, False)
    native.iconic = lambda hwnd: hwnd == 10
    assert native.occluders(8, 9, proposal) == (False, 10, False)


def test_simulator_panel_f9_suspends_retains_session_and_saves_common_config(application, tmp_path):
    main = MainWindow(simulate=True, path=tmp_path / "simulator.json")
    try:
        main.show()
        main.activateWindow()
        application.processEvents()
        QTest.keyClick(main, Qt.Key.Key_F8)
        assert main.simulation.controller.running
        QTest.keyClick(main, Qt.Key.Key_F9)
        main.refresh()
        assert main.desktop.panel_open
        assert main.status.text() == Status.CONFIG.value
        assert main.simulation.controller.running
        panel = main.desktop.panel
        panel.form.slots[2][-1].setValue(4.5)
        panel.form.saved.emit()
        assert main.settings.slots[2].interval == 4.5
        assert "4.5" in main.cards[2][1].text()
        assert load(main.path)[0] == main.settings
        application.processEvents()
        QTest.keyClick(panel, Qt.Key.Key_F9)
        assert not main.desktop.panel_open
        assert main.simulation.controller.running
        main.refresh()
        assert main.status.text() == Status.ON.value

        main.desktop.toggle_panel()
        assert main.desktop.panel_open
        main.toggle()
        main.desktop.close_panel()
        main.refresh()
        assert not main.simulation.controller.running
    finally:
        main.close()


def test_simulator_overlay_visibility_follows_window_not_focus(application, tmp_path):
    main = MainWindow(simulate=True, path=tmp_path / "simulator.json")
    try:
        main.show()
        main.open_test_window()
        application.processEvents()
        main.refresh()
        assert main.desktop.compact.isVisible()
        assert main.desktop.compact.windowFlags() & Qt.WindowType.WindowTransparentForInput
        assert main.desktop.compact.model[0] is Status.OFF
        main.toggle()
        assert main.desktop.compact.model[0] is Status.ON
        main.sim_focus.setChecked(False)
        main.refresh()
        assert main.desktop.compact.isVisible()
        assert main.desktop.compact.model[0] is Status.SUSPENDED
        assert len({LEVELS[s][1] for s in (Status.OFF, Status.ON, Status.SUSPENDED)}) == 3
        main.sim_minimized.setChecked(True)
        main.refresh()
        assert not main.desktop.compact.isVisible()
        main.sim_minimized.setChecked(False)
        main.refresh()
        assert main.desktop.compact.isVisible()
        main.desktop.edit_overlay()
        assert not main.desktop.compact.windowFlags() & Qt.WindowType.WindowTransparentForInput
        main.desktop.save_position(.12, .85)
        assert main.settings.desktop.x == .12 and main.settings.desktop.y == .85
        assert main.desktop.compact.windowFlags() & Qt.WindowType.WindowTransparentForInput
        main.sim_present.setChecked(False)
        main.refresh()
        assert not main.desktop.compact.isVisible()
        assert not main.simulation.controller.running
    finally:
        main.close()


def test_tray_minimize_close_and_restore(application, tmp_path):
    main = MainWindow(simulate=True, path=tmp_path / "tray.json")
    try:
        main.desktop.setup_tray()
        main.show()
        main.showMinimized()
        application.processEvents()
        assert not main.isVisible()
        assert (tmp_path / "tray-help-shown").is_file()
        from PySide6.QtWidgets import QSystemTrayIcon
        main.desktop.tray_activated(QSystemTrayIcon.ActivationReason.DoubleClick)
        assert main.isVisible()
        main.close()
        assert not main.isVisible() and not main.exiting
    finally:
        main.shutdown()
    assert not main.timer.isActive() and not main.desktop.tray.isVisible()
