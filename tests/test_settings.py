from dataclasses import asdict, replace

import pytest

from config.settings import Reader, Region, Settings, load, parse, save


def test_persistence_and_fresh_session(tmp_path):
    path = tmp_path / "preferences" / "settings.json"
    default = Settings()
    slots = (replace(default.slots[0], key="A", enabled=False), *default.slots[1:])
    data = Settings(slots, life=Reader("ocr", 4210, Region(0.1, 0.2, 0.15, 0.04)), hotkey="F9", panel_key="F10")
    save(path, data)
    assert load(path) == (data, "")
    text = path.read_text()
    assert "active" not in text and "running" not in text
    assert not list(path.parent.glob("tmp*"))


@pytest.mark.parametrize("corrupt", ["{", "null", "[]", "{}", '{"profile":"poe2"}'])
def test_corrupt_file_uses_defaults_without_overwriting(tmp_path, corrupt):
    path = tmp_path / "settings.json"
    path.write_text(corrupt)
    result, notice = load(path)
    assert result == Settings() and notice
    assert path.read_text() == corrupt


@pytest.mark.parametrize("section, field, value", [
    ("slot", "interval", 0), ("slot", "interval", float("inf")),
    ("slot", "threshold", 101), ("slot", "enabled", 1),
    ("slot", "key", "F8"), ("life", "maximum", True),
    ("life", "text_region", {"x": 0.8, "y": 0.1, "w": 0.4, "h": 0.2}),
    ("life", "full", 0.01),
])
def test_bad_values_rejected(section, field, value):
    data = asdict(Settings())
    target = data["slots"][0] if section == "slot" else data[section]
    target[field] = value
    with pytest.raises(ValueError):
        parse(data)


def test_reference_profile_matches_application_defaults():
    from pathlib import Path

    profile = Path(__file__).resolve().parents[1] / "config" / "profiles" / "poe1.json"
    assert load(profile) == (Settings(), "")
