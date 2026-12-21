from dataclasses import replace
from threading import Event
from time import monotonic, sleep

import pytest

from config.settings import Settings
from core import runtime
from core.session_manager import Sample, Status, Target


def until(predicate, timeout=2):
    end = monotonic() + timeout
    while monotonic() < end:
        if predicate():
            return
        sleep(0.005)
    pytest.fail("El estado esperado no se observó a tiempo.")


def test_runtime_latches_window_and_discards_visual_result_after_changing_session(monkeypatch):
    class Window:
        user = object()
        target = Target(3, 11, (0, 0, 500, 500))
        focused = True

        def search(self):
            return self.target

        def refresh(self, target):
            return target if target == self.target else None

        def is_foreground(self, target):
            return self.focused and target == self.target

    class Hotkey:
        presses = 0

        def __init__(self, user):
            pass

        def change(self, key, panel_key):
            return ""

        def poll(self):
            value, self.presses = self.presses, 0
            return value, 0

        def close(self):
            pass

    window, hotkey, dispatches = Window(), Hotkey(None), []
    first_read = Event()
    unblock = Event()
    count = 0

    def sample(*_, **kwargs):
        nonlocal count
        count += 1
        if count == 1:
            first_read.set()
            unblock.wait(timeout=2)
            return Sample(life=0)
        return Sample(life=100)

    class Keyboard:
        def __init__(self, window):
            pass

        def send(self, target, key):
            assert window.is_foreground(target)
            dispatches.append((target, key))
            return True

    monkeypatch.setattr(runtime, "WindowDetector", lambda _: window)
    monkeypatch.setattr(runtime, "TargetKeyboard", Keyboard)
    monkeypatch.setattr(runtime, "GlobalHotkey", lambda _: hotkey)
    monkeypatch.setattr(runtime, "sample_window", sample)
    settings = Settings()
    settings = replace(settings, slots=(settings.slots[0], *(replace(slot, enabled=False)
                                                              for slot in settings.slots[1:])))
    worker = runtime.Runtime(settings)
    try:
        until(lambda: worker.dashboard.detected)
        hotkey.presses = 1
        assert first_read.wait(timeout=2)
        window.focused = False
        until(lambda: worker.dashboard.state.status is Status.SUSPENDED)
        window.focused = True
        unblock.set()
        until(lambda: worker.dashboard.sample is not None)
        assert worker.dashboard.sample.life == 100
        assert dispatches == []
        window.target = None
        until(lambda: worker.dashboard.state.status is Status.OFF)
        hotkey.presses = 1
        until(lambda: not worker.dashboard.detected)
        assert dispatches == []
    finally:
        unblock.set()
        worker.close()


def test_background_detection_lifecycle_panel_hotkey_and_graceful_close(monkeypatch):
    from collections import deque

    class Window:
        user = object()
        current = None
        focus = True

        def search(self):
            return self.current

        def refresh(self, target):
            return self.current if self.current and target.identity == self.current.identity else None

        def is_foreground(self, target):
            return self.focus

    class Hotkeys:
        messages = deque()
        closed = False

        def change(self, toggle, panel):
            assert (toggle, panel) == ("F8", "F9")
            return ""

        def poll(self):
            return self.messages.popleft() if self.messages else (0, 0)

        def close(self):
            self.closed = True

    presses = []
    class Keyboard:
        def send(self, target, key):
            presses.append((target.identity, key))
            return True

    window, hotkeys = Window(), Hotkeys()
    monkeypatch.setattr(runtime, "WindowDetector", lambda _: window)
    monkeypatch.setattr(runtime, "TargetKeyboard", lambda _: Keyboard())
    monkeypatch.setattr(runtime, "GlobalHotkey", lambda _: hotkeys)
    monkeypatch.setattr(runtime, "self_test", lambda _: "")
    settings = replace(Settings(), slots=tuple(replace(s, enabled=s.kind == "utility")
                                               for s in Settings().slots))
    worker = runtime.Runtime(settings)
    try:
        assert not worker.dashboard.detected
        first = Target(50, 70, (-1200, 40, 1200, 700), 144, 2)
        window.current = first
        until(lambda: worker.dashboard.target == first)
        assert not worker.dashboard.state.running and not presses
        hotkeys.messages.append((1, 0))
        until(lambda: worker.dashboard.state.running)
        assert len(presses) == 3
        hotkeys.messages.append((0, 1))
        until(lambda: worker.dashboard.panel_sequence == 1)
        assert worker.dashboard.state.status is Status.CONFIG and worker.dashboard.state.running
        hotkeys.messages.append((0, 1))
        until(lambda: worker.dashboard.panel_sequence == 2)
        worker.request("interaction", False)
        until(lambda: worker.dashboard.state.status is Status.ON)
        window.current = replace(first, bounds=None)
        until(lambda: worker.dashboard.target and worker.dashboard.target.bounds is None)
        assert worker.dashboard.state.status is Status.SUSPENDED
        assert worker.dashboard.detected
        window.current = replace(first, bounds=(0, 0, 1920, 1080), dpi=96, monitor=1)
        until(lambda: worker.dashboard.state.status is Status.ON)
        assert len(presses) == 3
        window.current = None
        until(lambda: worker.dashboard.closed)
        assert not worker.dashboard.state.running
        second = Target(52, 72, (0, 0, 1920, 1080))
        window.current = second
        until(lambda: worker.dashboard.target == second)
        assert not worker.dashboard.state.running and len(presses) == 3
    finally:
        worker.close()
    assert hotkeys.closed and not worker.thread.is_alive()


def test_grouped_runtime_reconfigures_suspends_and_stops_in_monitor(monkeypatch):
    target = Target(41, 73, (0, 0, 240, 180))
    sends = []
    now = [0.]

    class Window:
        user = None

        def search(self):
            return target

        def refresh(self, previous):
            return target

        def is_foreground(self, current):
            return current == target

    class Receiver:
        def send(self, current, key):
            assert current == target
            sends.append(key)
            return True

    monkeypatch.setattr(runtime, "WindowDetector", lambda _: Window())
    monkeypatch.setattr(runtime, "GlobalHotkey", lambda _: runtime.PassiveKeys())
    monkeypatch.setattr(runtime, "TargetKeyboard", lambda _: Receiver())
    monkeypatch.setattr(runtime, "self_test", lambda _: "")
    monkeypatch.setattr(runtime, "sample_window", lambda *args, **kwargs: Sample(100, 100))
    monkeypatch.setattr(runtime, "monotonic", lambda: now[0])
    settings = Settings()
    slots = tuple(replace(slot, enabled=slot.kind == "utility",
                          group="E" if slot.key in ("3", "4") else None) for slot in settings.slots)
    worker = runtime.Runtime(replace(settings, slots=slots))
    try:
        until(lambda: worker.dashboard.detected)
        worker.request("toggle")
        until(lambda: worker.dashboard.state.status is Status.ON)
        assert sends == ["3", "5"]
        worker.request("interaction", True)
        until(lambda: worker.dashboard.state.status is Status.CONFIG)
        now[0] = 50
        worker.request("interaction", False)
        until(lambda: worker.dashboard.state.status is Status.ON)
        assert sends == ["3", "5"]
        now[0] = 60
        until(lambda: worker.dashboard.state.remaining[2] == 6)
        assert sends == ["3", "5", "4", "5"]
        slots = tuple(replace(s, enabled=False) if s.key == "3" else s for s in slots)
        worker.request("settings", replace(settings, slots=slots))
        until(lambda: worker.dashboard.state.remaining[3] == 6)
        now[0] = 66
        until(lambda: len(sends) >= 6)
        assert sends == ["3", "5", "4", "5", "4", "5"]
        worker.request("monitor", True)
        until(lambda: worker.dashboard.monitoring)
        recorded = list(sends)
        now[0] = 100
        worker.request("toggle")
        worker.request("monitor", False)
        until(lambda: worker.dashboard.state.status is Status.OFF)
        assert sends == recorded
    finally:
        worker.close()
