"""Localización y comprobación del OCR distribuido con Flask Manager."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys

from config.resources import resource_root


def private_root():
    if getattr(sys, "frozen", False):
        return resource_root() / "ocr"
    return resource_root() / "build" / "redistributable" / "ocr"


def locate():
    if sys.platform == "win32" or getattr(sys, "frozen", False) and private_root().exists():
        exe = private_root() / "tesseract.exe"
        return str(exe) if exe.is_file() else None
    return shutil.which("tesseract")


def command(executable):
    private = Path(executable).parent == private_root()
    cmd = [str(executable), "stdin", "stdout"]
    environment = dict(os.environ)
    environment["OMP_THREAD_LIMIT"] = "1"
    if private:
        environment.pop("TESSDATA_PREFIX", None)
        cmd += ["--tessdata-dir", "tessdata"]
    cmd += ["-l", "eng", "--psm", "6", "tsv"]
    return cmd, str(private_root()) if private else None, environment


def amd64_pe(path):
    with path.open("rb") as file:
        if file.read(2) != b"MZ":
            return False
        file.seek(0x3C)
        file.seek(struct.unpack("<I", file.read(4))[0])
        return file.read(6) == b"PE\0\0\x64\x86"


def validate_files(root):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["architecture"] != "amd64":
        raise ValueError("arquitectura OCR inesperada")
    for required in ("tesseract.exe", "tessdata/eng.traineddata", "tessdata/configs/tsv"):
        if required not in manifest["files"]:
            raise ValueError(f"recurso ausente del manifiesto ({required})")
    for name, expected in manifest["files"].items():
        path = root / name
        with path.open("rb") as file:
            actual = hashlib.file_digest(file, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"integridad incorrecta ({name})")
        if path.suffix.lower() in (".dll", ".exe") and not amd64_pe(path):
            raise ValueError(f"arquitectura incorrecta ({name})")
    return manifest


def self_test(cancel=None):
    from PIL import Image
    from vision.numeric_reader import read

    executable = locate()
    try:
        if sys.platform == "win32":
            validate_files(private_root())
        if not executable:
            raise ValueError("ejecutable de OCR ausente")
        with Image.open(resource_root() / "assets" / "ocr-probe.png") as image:
            value, detail = read(image, executable=executable, cancel=cancel)
        if value != 25:
            raise ValueError(detail or f"resultado de diagnóstico inesperado ({value})")
    except (OSError, ValueError, KeyError, struct.error, TypeError) as exc:
        return f"No funciona el OCR integrado ({exc}). Repara o reinstala Flask Manager."
    return ""
