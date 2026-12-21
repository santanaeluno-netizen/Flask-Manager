from dataclasses import asdict, replace
from pathlib import Path
import os

import pytest
from PySide6.QtWidgets import QApplication

from config.settings import Region, defaults, load, parse, profile_filename, save
from core.flask_controller import FlaskController
from core.session_manager import Sample, Target
from games import ADAPTERS
from gui.main_window import MainWindow


@pytest.mark.parametrize("folder,title,expected", [
    ("Path of Exile 2", "Path of Exile 2", "poe2"),
    ("Path of Exile", "Path of Exile", "poe1"),
    ("Path of Exile 2", "", "poe2"),
    ("Custom", "Path of Exile 2", "poe2"),
    ("Custom", "Path of Exile", "poe1"),
    ("Path of Exile 2", "Path of Exile", None),
    ("Custom", "", None),
])
def test_windows_with_shared_executable(folder, title, expected):
    exe = rf"C:\Games\{folder}\PathOfExileSteam.exe"
    matches = [key for key, adapter in ADAPTERS.items() if adapter.matches_window(exe, title)]
    assert matches == ([expected] if expected else [])
    assert not any(adapter.matches_window("unrelated.exe", title) for adapter in ADAPTERS.values())


def test_poe2_profile_files_and_calibration_are_isolated(tmp_path):
    reference = Path(__file__).resolve().parents[1] / "config/profiles/poe2.json"
    assert load(reference) == (defaults("poe2"), "")
    assert len({profile_filename(p, sim) for p in ADAPTERS for sim in (False, True)}) == 4
    old = tmp_path / profile_filename("poe1")
    one = defaults("poe1")
    save(old, replace(one, life=replace(one.life, text_region=Region(.1, .2, .1, .03))))
    before = old.read_bytes()
    new = tmp_path / profile_filename("poe2")
    two, error = load(new, "poe2")
    assert not error and two.life.text_region is None and not new.exists()
    save(new, replace(two, mana=replace(two.mana, maximum=345)))
    assert load(new, "poe2")[0].mana.maximum == 345 and old.read_bytes() == before
    with pytest.raises(ValueError):
        load(old, "poe2")


def test_poe2_enforces_two_resource_slots():
    s = defaults("poe2")
    assert [slot.kind for slot in s.slots] == ["life", "mana"]
    data = asdict(s)
    data["slots"][1]["kind"] = "life"
    assert parse(data).slots[1].kind == "life"
    data["slots"][1]["kind"] = "utility"
    with pytest.raises(ValueError):
        parse(data)
    with pytest.raises(ValueError):
        parse(asdict(replace(s, slots=defaults("poe1").slots)))


def test_poe2_dispatches_only_configured_resources():
    events = []

    class Receiver:
        def send(self, target, key):
            events.append(key)
            return True

    motor = FlaskController(defaults("poe2").slots, Receiver())
    target = Target(8, 9, (0, 0, 100, 100))
    motor.toggle(target)
    motor.tick(0, target, True, Sample(100, 100))
    assert not events
    motor.tick(1, target, True, Sample(30, 100))
    motor.tick(2, target, True, Sample(100, 20))
    motor.tick(3, target, False, Sample(10, 10))
    assert events == ["1", "2"]


def test_runtime_selects_only_poe2_and_monitors_two_slots(monkeypatch):
    from threading import Event
    from time import monotonic, sleep
    from core import runtime

    ready = Event()
    selected = []
    target = Target(13, 17, (0, 0, 100, 100))

    class Window:
        def __init__(self, adapter):
            selected.append(adapter.profile)
        def search(self):
            ready.set()
            return target
        def refresh(self, previous):
            return target
        def is_foreground(self, current):
            return True

    monkeypatch.setattr(runtime, "WindowDetector", Window)
    monkeypatch.setattr(runtime, "self_test", lambda *_: "")
    monkeypatch.setattr(runtime, "sample_window", lambda *a, **kw: Sample(75, 45))
    monkeypatch.setattr(runtime, "TargetKeyboard", lambda *_: pytest.fail("Emisor en monitorización"))
    worker = runtime.Runtime(defaults("poe2"), monitor_only=True)
    try:
        assert ready.wait(2)
        end = monotonic() + 3
        while worker.dashboard.sample is None and monotonic() < end:
            sleep(.01)
        dash = worker.dashboard
        assert selected == ["poe2"] and dash.monitoring and len(dash.state.remaining) == 2
        assert (dash.sample.life, dash.sample.mana) == (75, 45)
    finally:
        worker.close()


def test_poe2_main_f9_and_child_simulator_use_same_profile(tmp_path, monkeypatch):
    from core.runtime import Dashboard, State
    from core.session_manager import Status

    class StubRuntime:
        dashboard = Dashboard(State(Status.OFF, False, (None, None)))
        def __init__(self, settings, *_):
            assert settings.profile == "poe2"
        def request(self, *_):
            pass
        def close(self):
            pass

    monkeypatch.setattr("gui.main_window.Runtime", StubRuntime)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    window = MainWindow(False, tmp_path / "settings-poe2.json", profile="poe2")
    try:
        assert len(window.cards) == len(window.desktop.panel.form.slots) == 2
        for row in window.desktop.panel.form.slots:
            assert row[2].count() == 2 and row[3].isHidden()
        assert window.desktop.panel.apply()
        window.open_simulator()
        child = window.simulator_window
        assert child.settings.profile == "poe2" and len(child.cards) == 2
        child.copy_main_slots.click()
        assert child.path == tmp_path / "simulator-poe2.json"
        child.toggle()
        assert "Ranura" not in child.log.toPlainText()
        child.sim_life.setValue(20)
        child.refresh()
        assert "Ranura 1" in child.log.toPlainText()
    finally:
        window.shutdown()
        app.processEvents()
