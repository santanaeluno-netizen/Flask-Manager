from dataclasses import asdict, replace
import json
import os

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from config.settings import Settings, Slot, load, parse, save
from core.flask_controller import FlaskController
from core.session_manager import Status, Target
from gui.main_window import MainWindow
from simulator.model import Simulation


def members(*groups):
    return tuple(Slot(str(i), "utility", interval=i, group=group) for i, group in enumerate(groups, 1))


class Session:
    def __init__(self, slots):
        self.now = 0
        self.events = []
        self.sim = Simulation(replace(Settings(), slots=slots), self.events.append, lambda: self.now)
        self.sim.toggle()

    def at(self, now):
        self.now = now
        start = len(self.events)
        self.state, _ = self.sim.tick()
        return [line.split("Tecla ")[-1] for line in self.events[start:]]


@pytest.mark.parametrize("group", list("ABCDE"))
def test_each_group_persists(group, tmp_path):
    path = tmp_path / "simulator.json"
    settings = replace(Settings(), slots=members(group, None, group, None, None))
    assert save(path, settings) == settings
    assert load(path) == (settings, "")


def test_old_file_migrates_only_in_memory_until_save(tmp_path):
    data = asdict(Settings())
    for slot in data["slots"]:
        del slot["group"]
    data["slots"][3].update(key="W", interval=4.25)
    data["desktop"].update(panel_x=.37, include_in_captures=True)
    data["life"].update(maximum=999, text_region=dict(x=.2, y=.1, w=.1, h=.1))
    data["mana"].update(method="orb", empty=.1, full=.85, orb_region=dict(x=.7,y=.5,w=.1,h=.3))
    path = tmp_path / "old.json"
    raw = json.dumps(data)
    path.write_text(raw)
    migrated, error = load(path)
    assert not error and path.read_text() == raw
    assert all(slot.group is None for slot in migrated.slots)
    save(path, migrated)
    after = json.loads(path.read_text())
    for slot in after["slots"]:
        assert slot.pop("group") is None
    assert after == json.loads(raw)


@pytest.mark.parametrize("kind", ["life", "mana"])
def test_resources_discard_stale_group(kind, tmp_path):
    original = Settings()
    slots = (replace(original.slots[0], kind=kind, group="B"), *original.slots[1:])
    path = tmp_path / "settings.json"
    assert save(path, replace(original, slots=slots)).slots[0].group is None
    assert json.loads(path.read_text())["slots"][0]["group"] is None


def test_unknown_group_rejected():
    data = asdict(Settings())
    data["slots"][2]["group"] = "F"
    with pytest.raises(ValueError, match="Grupo"):
        parse(data)


def test_three_members_unequal_intervals_and_two_independents():
    s = Session(members("A","A","A",None,None))
    assert s.at(0) == ["1","4","5"]
    assert s.state.remaining[:3] == (None,1,None)
    assert s.at(.99) == []
    assert s.at(1) == ["2"]
    assert s.at(2.99) == []
    assert s.at(3) == ["3"]
    assert s.at(6) == ["1","4","5"]
    assert "t=6.000000" in s.events[-3] and "Ranura 1 · Grupo A" in s.events[-3]
    assert "Independiente" in s.events[-1]
    assert s.at(60) == ["2","4","5"]
    assert s.at(60) == []


def test_two_groups_and_singleton_are_independent():
    s = Session(members("A","B","A","B","E"))
    assert s.at(0) == ["1","2","5"]
    assert s.at(1) == ["3"]
    assert s.at(2) == ["4"]
    assert s.at(4) == ["1"]
    assert s.at(5) == ["3","5"]


def test_live_edits_keep_current_turn_and_remove_empty_groups():
    slots = list(members("A","A","B","B","A"))
    s = Session(slots.copy())
    assert s.at(0) == ["1","3"]
    slots[0] = replace(slots[0], enabled=False)
    slots[1] = replace(slots[1], group="B")
    slots[4] = replace(slots[4], interval=1.5)
    s.sim.controller.configure(tuple(slots))
    assert s.at(.5) == []
    assert s.at(1) == ["5"]
    assert s.at(2.5) == ["5"]
    slots[4] = replace(slots[4], group=None)
    s.sim.controller.configure(tuple(slots))
    assert "A" not in s.sim.controller.turns and s.at(3) == ["4","5"]
    slots[4] = replace(slots[4], group="A")
    s.sim.controller.configure(tuple(slots))
    assert s.at(3.1) == ["5"]


def test_suspend_resume_stop_and_reenable():
    s = Session(members("A","A"))
    assert s.at(0) == ["1"]
    s.sim.focused = False
    assert s.at(20) == [] and s.state.status is Status.SUSPENDED
    s.sim.focused = True
    assert s.at(21) == []
    assert s.at(22) == ["2"]
    s.sim.toggle()
    assert s.at(100) == [] and s.state.remaining == (None,None)
    s.sim.toggle()
    assert s.at(101) == ["1"]


def test_disabling_all_members_cancels_turn_until_reenabled():
    slots = members("E", "E")
    s = Session(slots)
    assert s.at(0) == ["1"]
    s.sim.controller.configure(tuple(replace(slot, enabled=False) for slot in slots))
    assert s.at(10) == [] and not s.sim.controller.turns
    s.sim.controller.configure(slots)
    assert s.at(11) == ["1"]


def test_copy_from_main_is_explicit_isolated_and_updates_simulator(tmp_path, monkeypatch):
    from core.runtime import Dashboard, State

    class PassiveRuntime:
        dashboard = Dashboard(State(Status.OFF, False, (None,) * 5))
        def __init__(self, *_): pass
        def request(self, *_): pass
        def close(self): pass

    monkeypatch.setattr("gui.main_window.Runtime", PassiveRuntime)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "settings.json"
    source = replace(Settings(), slots=members("D", "D", None, None, None))
    save(path, source)
    original = path.read_bytes()
    main = MainWindow(False, path)
    try:
        main.open_simulator()
        child = main.simulator_window
        assert child.settings.slots == Settings().slots
        child.copy_main_slots.click()
        assert load(child.path)[0].slots == source.slots
        child.toggle()
        assert "Ranura 1 · Grupo D" in child.events.toPlainText()
        assert "Ranura 2" not in child.events.toPlainText()
        assert path.read_bytes() == original
    finally:
        main.shutdown()
        app.processEvents()


def test_main_engine_rotates_and_group_edits_preserve_active_group_deadline():
    slots = members("A","A")
    events = []
    class ControlledSink:
        def send(self, target, key):
            events.append(key)
            return True
    controller = FlaskController(slots, ControlledSink())
    target = Target(1,1,None)
    controller.toggle(target)
    controller.tick(0,target,True)
    assert events == ["1"]
    controller.configure((replace(slots[0], group="B"),slots[1]))
    controller.tick(.5,target,True)
    assert events == ["1","1"]
    controller.tick(1,target,True)
    assert events == ["1","1","2"]


def test_group_keeps_its_next_member_when_keyboard_rejects_focus_race():
    target = Target(11, 22, None)
    accepted = []

    class Receiver:
        focused = True

        def send(self, current, key):
            if self.focused:
                accepted.append(key)
            return self.focused

    receiver = Receiver()
    motor = FlaskController(members("B", "B"), receiver)
    motor.toggle(target)
    motor.tick(0, target, True)
    receiver.focused = False
    assert motor.tick(1, target, True).status is Status.SUSPENDED
    receiver.focused = True
    motor.tick(10, target, True)
    assert accepted == ["1"]
    motor.tick(11, target, True)
    assert accepted == ["1", "2"]


def test_main_window_and_f9_save_the_same_groups_and_calibration(tmp_path, monkeypatch):
    from config.settings import Region
    from core.runtime import Dashboard, State

    class LocalRuntime:
        dashboard = Dashboard(State(Status.OFF, False, (None,) * 5))
        def __init__(self, *_):
            self.updates = []
        def request(self, command, payload=None):
            if command == "settings":
                self.updates.append(payload)
        def close(self):
            pass

    monkeypatch.setattr("gui.main_window.Runtime", LocalRuntime)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "settings.json"
    original = Settings()
    reader = replace(original.life, method="ocr", maximum=1234, text_region=Region(.1, .2, .1, .05))
    save(path, replace(original, life=reader))
    main = MainWindow(False, path)
    try:
        def group_main():
            form = main.settings_dialog
            form.slots[2][3].setCurrentText("Grupo C")
            form.accept()
        QTimer.singleShot(0, group_main)
        main.edit_settings()
        panel = main.desktop.panel
        panel.reset()
        assert panel.form.slots[2][3].currentText() == "Grupo C"
        panel.form.slots[3][3].setCurrentText("Grupo C")
        assert panel.apply()
        assert all("por turno" in main.cards[i][1].text() for i in (2, 3))
        stored, error = load(path)
        assert not error and stored == main.runtime.updates[-1] == main.settings
        assert stored.life == reader and stored.mana == original.mana
        assert [s.group for s in stored.slots] == [None, None, "C", "C", None]
    finally:
        main.shutdown()
        app.processEvents()


def test_main_form_f9_restart_and_simulation_without_keyboard(tmp_path, monkeypatch):
    def unexpected_runtime(*args):
        pytest.fail("El simulador intentó abrir el runtime real")
    monkeypatch.setattr("gui.main_window.Runtime", unexpected_runtime)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "simulator.json"
    main = MainWindow(True, path)
    try:
        def edit():
            form = main.settings_dialog
            assert form.slots[0][3].isHidden() and form.slots[1][3].isHidden()
            for row in form.slots[2:4]:
                row[3].setCurrentText("Grupo A")
            form.accept()
        QTimer.singleShot(0, edit)
        main.edit_settings()
        main.desktop.toggle_panel()
        panel = main.desktop.panel
        row = panel.form.slots[3]
        assert row[3].currentText() == "Grupo A"
        for kind in ("Vida", "Maná"):
            row[2].setCurrentText(kind)
            assert row[3].isHidden() and row[3].currentText() == "Independiente"
            row[2].setCurrentText("Utilidad")
            assert not row[3].isHidden()
        row[3].setCurrentText("Grupo E")
        panel.save_close()
        assert "Grupo E" in main.cards[3][1].text()
    finally:
        main.shutdown()
    reopened = MainWindow(True, path)
    try:
        assert [s.group for s in reopened.settings.slots] == [None,None,"A","E",None]
        assert reopened.simulation.controller.keyboard is reopened.simulation
        reopened.toggle()
        assert "Ranura 4 · Grupo E" in reopened.events.toPlainText()
    finally:
        reopened.shutdown()
        app.processEvents()
