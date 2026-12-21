from types import SimpleNamespace

from core.keyboard_controller import TargetKeyboard
from core.session_manager import Target
from games.poe1 import ADAPTER

TARGET = Target(42, 123, None)


def keyboard_with_fakes(focus, pid, calls):
    keyboard = TargetKeyboard.__new__(TargetKeyboard)
    keyboard.window = SimpleNamespace(is_foreground=focus, pid=pid)
    keyboard.scan = lambda *_: 0x4B
    keyboard.post = lambda *args: calls.append(args) or True
    return keyboard


def test_native_input_contract_rejects_wrong_focus():
    calls = []
    keyboard = keyboard_with_fakes(lambda _: False, lambda _: 123, calls)
    assert not keyboard.send(TARGET, "3")
    assert calls == []


def test_native_input_contract_posts_only_to_selected_handle():
    calls = []
    keyboard = keyboard_with_fakes(lambda target: target is TARGET, lambda _: 123, calls)
    assert keyboard.send(TARGET, "3")
    assert [(hwnd, message, key) for hwnd, message, key, _ in calls] == [
        (42, 0x100, 0x33), (42, 0x101, 0x33)]
    assert TARGET.pid == 123


def test_native_input_contract_avoids_release_to_recycled_handle():
    calls = []
    keyboard = keyboard_with_fakes(lambda _: True, lambda _: 999, calls)
    assert not keyboard.send(TARGET, "3")
    assert len(calls) == 1


def test_adapter_recognizes_expected_clients():
    assert ADAPTER.matches("PathOfExileSteam.exe")
    assert ADAPTER.matches("PathOfExile_x64.exe")
    assert not ADAPTER.matches("PathOfExile2Steam.exe")
    assert not ADAPTER.matches("discord.exe")


def test_global_hotkeys_register_without_repeat_and_release_all():
    from core.keyboard_controller import GlobalHotkey

    registry = GlobalHotkey.__new__(GlobalHotkey)
    registry.keys = {}
    registrations, removals = [], []
    registry.register = lambda hwnd, ident, mods, key: registrations.append((ident, mods, key)) or True
    registry.unregister = lambda hwnd, ident: removals.append(ident)
    registry.poll = lambda: (0, 0)
    assert registry.change("F8", "F9") == ""
    assert registrations == [(1, 0x4000, 0x77), (2, 0x4000, 0x78)]
    assert registry.change("F8", "F9") == "" and len(registrations) == 2
    registry.close()
    assert removals == [1, 2] and not registry.keys
    registry.register = lambda hwnd, ident, mods, key: ident == 1
    assert "F9" in registry.change("F8", "F9")
    assert registry.keys == {1: "F8"}
