import json
from pathlib import Path
import struct
import sys
from threading import Event, Thread

import pytest
from PIL import Image

from config import resources
from vision import numeric_reader, ocr_runtime
from tools.prepare_ocr import prepare


@pytest.fixture(scope="module")
def private(tmp_path_factory):
    temp = tmp_path_factory.mktemp("Tesseráct interno")
    manifest = prepare(temp)
    return temp / "ocr", manifest


def test_private_bundle_hashes_arch_and_dependency_inventory(private):
    root, manifest = private
    assert manifest["tesseract"] == "5.5.4"
    assert manifest["architecture"] == "amd64"
    assert "tessdata/eng.traineddata" in manifest["files"]
    assert len({path.name for path in root.glob("*.dll")}) > 20
    assert ocr_runtime.amd64_pe(root / "tesseract.exe")
    assert ocr_runtime.validate_files(root) == manifest


def test_missing_and_corrupt_internal_assets_are_detected(tmp_path):
    root = tmp_path / "build" / "ocr"
    root.mkdir(parents=True)
    exe = root / "tesseract.exe"
    exe.write_bytes(b"MZ")
    (root / "manifest.json").write_text(json.dumps({
        "architecture": "amd64",
        "files": {"tesseract.exe": "deadbeef", "tessdata/eng.traineddata": "0", "tessdata/configs/tsv": "0"},
    }))
    with pytest.raises(ValueError, match="integridad incorrecta"):
        ocr_runtime.validate_files(root)
    exe.unlink()
    with pytest.raises(FileNotFoundError):
        ocr_runtime.validate_files(root)


def test_private_ocr_location_without_path_or_external_tessdata(private, monkeypatch):
    root, _ = private
    monkeypatch.setattr(ocr_runtime.sys, "platform", "win32")
    monkeypatch.setattr(ocr_runtime, "private_root", lambda: root)
    monkeypatch.setenv("TESSDATA_PREFIX", "incorrecto")
    monkeypatch.setenv("PATH", "")
    executable = ocr_runtime.locate()
    assert executable == str(root / "tesseract.exe")
    command, cwd, environment = ocr_runtime.command(executable)
    assert command[0] == executable
    assert command[3:5] == ["--tessdata-dir", "tessdata"]
    assert cwd == str(root)
    assert "TESSDATA_PREFIX" not in environment


def test_frozen_resource_resolution_and_portable_marker(tmp_path, monkeypatch):
    bundle = tmp_path / "Mi carpeta á"
    bundle.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle / "_internal"), raising=False)
    monkeypatch.setattr(sys, "executable", str(bundle / "FlaskManager.exe"))
    assert ocr_runtime.private_root() == bundle / "_internal" / "ocr"
    assert resources.portable_directory() is None
    (bundle / "portable.flag").touch()
    assert resources.portable_directory() == bundle / "data"


def test_real_ocr_child_is_killed_and_reaped_on_cancel(monkeypatch):
    import subprocess

    started, cancel = Event(), Event()
    processes = []
    original = subprocess.Popen

    def start(*args, **kwargs):
        process = original(*args, **kwargs)
        processes.append(process)
        started.set()
        return process

    monkeypatch.setattr(numeric_reader.subprocess, "Popen", start)
    monkeypatch.setattr(numeric_reader, "command", lambda _: (
        [sys.executable, "-c", "import time; time.sleep(30)"], None, None))
    result = []
    thread = Thread(target=lambda: result.append(numeric_reader.read(
        Image.new("RGB", (200, 50)), executable="fake", cancel=cancel)))
    thread.start()
    try:
        assert started.wait(3)
    finally:
        cancel.set()
        thread.join(3)
    assert not thread.is_alive()
    assert processes[0].poll() is not None
    assert result[0][0] is None and "canceló" in result[0][1]


def test_actual_startup_probe_when_ocr_is_available():
    if not ocr_runtime.locate():
        pytest.skip("OCR no disponible en el host de pruebas")
    assert ocr_runtime.self_test() == ""
