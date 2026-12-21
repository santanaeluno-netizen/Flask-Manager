"""Themed Qt integration verified without opening or sending input to a game."""
from dataclasses import replace
from pathlib import Path
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QWidget
from gui.exile_forge import ART, STYLE, Brand, FlaskCard, artwork, install
from gui.main_window import MainWindow
from gui.flask_settings import SettingsDialog
from config.settings import Settings, load


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    install(app)
    return app


@pytest.fixture
def window(tmp_path,app):
    main = MainWindow(simulate=True, path=tmp_path / "Prueba ñ" / "simulador.json")
    main.resize(900,835)
    main.show()
    main.activateWindow()
    app.processEvents()
    try:
        yield main
    finally:
        main.shutdown()
        main.close()
        app.processEvents()


def test_graphic_assets_and_distribution(app, window):
    assert 'Cinzel' in QFontDatabase.families()
    assert window.findChild(Brand).mark.isValid()
    for name in ("forge.jpg","flasks.png"):
        assert not artwork(name).isNull()
    assert (ART / "OFL.txt").is_file()
    assert all(("__"+k+"__") not in STYLE for k in ("CHECK","UP","DOWN"))
    package = Path(__file__).resolve().parents[1]
    for f in ("FlaskManager.spec","pyproject.toml"):
        assert "exile_forge" in (package/f).read_text(encoding="utf-8")


@pytest.mark.parametrize('count', [2,5])
def test_art_layout_follows_slot_count_not_process_identity(app,count):
    # This only exercises drawing for N inputs, it does not enable a game adapter.
    row = QWidget()
    box = QHBoxLayout(row)
    for i, slot in enumerate(Settings().slots[:count],1):
        card = FlaskCard(i)
        card.configure(slot,slot.kind)
        box.addWidget(card,1)
    row.resize(780,230)
    row.show()
    app.processEvents()
    cards = row.findChildren(FlaskCard)
    assert len(cards)==count and len({i.icon.index for i in cards}) == count
    assert all(i.width()<=row.width() and i.width()>=120 for i in cards)
    assert not row.grab().isNull()
    row.close()


@pytest.mark.parametrize("width",[720,900,1160])
def test_window_scales_and_keeps_live_values(app,window,width):
    window.resize(width,660)
    window.sim_life.setValue(24)
    window.sim_mana.setValue(72)
    window.refresh()
    app.processEvents()
    assert window.centralWidget().horizontalScrollBar().maximum()==0
    assert window.centralWidget().verticalScrollBar().maximum()>0
    assert [b.value() for _,b in window.resources] == [24,72]
    assert [c.icon.index for c in window.flask_cards] == [0,1,2,3,4]
    assert not any(c.geometry().intersects(d.geometry())
                   for c,d in zip(window.flask_cards,window.flask_cards[1:]))
    assert window.status.text()=="INACTIVO" and not window.log.toPlainText()
    assert not window.grab().isNull()


def test_custom_settings_render_and_survive_reload(app,window):
    first = replace(window.settings.slots[0],key="IZQUIERDA",kind="mana",enabled=False)
    changed = replace(window.settings,slots=(first,*window.settings.slots[1:]),hotkey="F12",panel_key="F11")
    assert window.apply_settings(changed)
    app.processEvents()
    card=window.flask_cards[0]
    assert not card.icon.lit and card.icon.index==1 and card.kind.text()=="Maná"
    assert card.key.text()=="IZQUIERDA" and card.key.width()>=card.key.fontMetrics().horizontalAdvance("IZQUIERDA")
    assert card.enabled.text()=="Deshabilitada"
    assert load(window.path)[0] == changed
    assert SettingsDialog(changed,window).result_settings()==changed
    window.open_test_window()
    assert "F11" in window.sim_instructions.text() and "F12" in window.sim_instructions.text()
    updated = replace(changed,hotkey="F6")
    assert window.apply_settings(updated)
    assert "F6" in window.sim_instructions.text() and "F12" not in window.sim_instructions.text()


def test_activation_still_requires_command_and_focus(app,window):
    window.sim_life.setValue(30)
    window.refresh()
    assert window.log.toPlainText()==""
    QTest.keyClick(window,Qt.Key.Key_F8)
    window.refresh()
    assert window.status.text()=="ACTIVO"
    window.sim_focus.setChecked(False)
    window.refresh()
    assert "PÉRDIDA DE FOCO" in window.status.text()
    assert all(label.text()=="—" for label,_ in window.resources)
    window.sim_focus.setChecked(True)
    window.sim_error.setChecked(True)
    window.refresh()
    assert "ERROR DE CAPTURA" in window.status.text()
    window.toggle()
    assert window.status.text()=="INACTIVO"


def test_no_persistent_changes_from_opening_theme(window):
    assert window.settings==Settings()
    assert not window.path.exists()
    window.shutdown()
    assert not window.path.exists()


def test_error_reports_timers_and_current_shortcut_only_if_relevant(app,window):
    assert window.apply_settings(replace(window.settings, hotkey='F6'))
    window.sim_error.setChecked(True)
    window.toggle()
    window.refresh()
    assert "siguen activos" in window.notice.text() and 'F6' in window.notice.text()
    assert [line[-1] for line in window.log.toPlainText().splitlines()] == ['3','4','5']
    window.sim_focus.setChecked(False)
    window.refresh()
    assert "siguen activos" not in window.notice.text()
    window.sim_focus.setChecked(True)
    window.refresh()
    window.toggle()
    assert "siguen activos" not in window.notice.text()
    disabled = tuple(replace(s,enabled=False) if s.kind=='utility' else s for s in window.settings.slots)
    assert window.apply_settings(replace(window.settings,slots=disabled))
    window.toggle()
    assert "siguen activos" not in window.notice.text()


@pytest.mark.parametrize("start,other", [("poe1","poe2"),("poe2","poe1")])
def test_profile_picker_selection_and_keyboard(app,start,other):
    from gui.exile_forge import ProfileDialog
    from games import ADAPTERS
    from config.version import VERSION
    from config.settings import defaults
    dialog = ProfileDialog(VERSION,{code: a.name for code,a in ADAPTERS.items()},start)
    dialog.show()
    app.processEvents()
    assert dialog.selector.currentData() == start
    assert dialog.hint.text().startswith(str(len(defaults(start).slots)))
    dialog.selector.setCurrentIndex(dialog.selector.findData(other))
    assert dialog.hint.text().startswith(str(len(defaults(other).slots)))
    QTest.keyClick(dialog,Qt.Key.Key_Return)
    assert dialog.result() == dialog.DialogCode.Accepted
    assert dialog.selector.currentData() == other
    dialog.show()
    QTest.keyClick(dialog,Qt.Key.Key_Escape)
    assert dialog.result() == dialog.DialogCode.Rejected
    dialog.close()


@pytest.mark.parametrize("profile,slots", [("poe1",5),("poe2",2)])
@pytest.mark.parametrize("width", [720, 900])
def test_actual_profile_cards_and_shortcuts(app,tmp_path,profile,slots,width):
    from config.settings import profile_filename
    from games import ADAPTERS
    win = MainWindow(True, tmp_path/profile_filename(profile,True),profile=profile)
    try:
        win.resize(width,820)
        win.show()
        win.sim_life.setValue(68)
        win.sim_mana.setValue(41)
        win.refresh()
        app.processEvents()
        assert win.simulation.controller.keyboard is win.simulation
        assert win.centralWidget().horizontalScrollBar().maximum()==0
        assert len(win.flask_cards)==len(win.desktop.panel.form.slots)==slots
        assert ADAPTERS[profile].name in win.game.text()
        assert [b.value() for _,b in win.resources]==[68,41]
        assert not win.path.exists() and not win.log.toPlainText()
        assert all(card.width() > 115 and card.rule.isVisible() for card in win.flask_cards)
        assert not win.grab().isNull()
        if profile=="poe2":
            assert [c.kind.text() for c in win.flask_cards]==["Vida","Maná"]
            assert all(c.icon.width()>=100 for c in win.flask_cards)
            assert all(not c.icon.geometry().intersects(c.kind.geometry()) for c in win.flask_cards)
            win.sim_error.setChecked(True)
            win.toggle()
            win.refresh()
            assert "utilidad" not in win.notice.text()
            assert win.log.toPlainText()==""
    finally:
        win.shutdown()
        win.close()
        app.processEvents()


def test_resizing_after_wide_windows_button_metrics(app, window):
    from PySide6.QtWidgets import QPushButton
    buttons = window.brand.findChildren(QPushButton)
    for action in buttons:
        action.setMinimumWidth(143)
    app.processEvents()
    for width in (720, 900, 720):
        window.resize(width,660)
        app.processEvents()
        assert window.centralWidget().horizontalScrollBar().maximum() == 0
        QTest.qWait(35)
        assert window.centralWidget().horizontalScrollBar().maximum() == 0
        assert all(window.brand.rect().contains(action.geometry()) for action in buttons)
        assert all(not a.geometry().intersects(b.geometry()) for a,b in zip(buttons, buttons[1:]))
