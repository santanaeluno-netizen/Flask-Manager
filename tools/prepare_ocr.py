"""Verifica y extrae el redistribuible Windows x64 incluido en el código fuente."""
from hashlib import file_digest, sha256 as digest_bytes
from io import BytesIO
from pathlib import Path, PurePosixPath
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision.ocr_runtime import validate_files


def sha256(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def prepare(base=None):
    archive = ROOT / "assets" / "ocr-win64.zip"
    expected = archive.with_suffix(".sha256").read_text(encoding="ascii").split()[0]
    # Combine the repository parts in memory, before unpacking any file.
    parts = sorted(archive.parent.glob("ocr-win64-*.part"))
    payload = b"".join(p.read_bytes() for p in parts) if parts else archive.read_bytes()
    if digest_bytes(payload).hexdigest() != expected:
        raise ValueError("El paquete interno de OCR no coincide con su suma SHA-256.")
    base = base or ROOT / "build" / "redistributable"
    base.mkdir(parents=True, exist_ok=True)
    destination = base / "ocr"
    marker = base / "ocr.archive.sha256"
    if marker.exists() and marker.read_text(encoding="ascii") == expected:
        try:
            return validate_files(destination)
        except (OSError, ValueError, KeyError):
            pass
    with TemporaryDirectory(dir=base) as temporary:
        candidate = Path(temporary) / "ocr"
        with ZipFile(BytesIO(payload)) as files:
            for name in files.namelist():
                path = PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
                    raise ValueError("Ruta inesperada en el paquete OCR.")
            files.extractall(candidate)
        manifest = validate_files(candidate)
        if destination.exists():
            shutil.rmtree(destination)
        candidate.rename(destination)
        marker.write_text(expected, encoding="ascii")
    return manifest


if __name__ == "__main__":
    try:
        print("OCR interno verificado. Tesseract " + prepare()["tesseract"] + " para Windows x64.")
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"No se pudieron preparar los recursos OCR: {exc}")
