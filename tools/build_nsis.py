"""Compila un instalador autónomo a partir de la distribución portátil de Windows."""
from argparse import ArgumentParser
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.version import VERSION
from vision.ocr_runtime import amd64_pe, validate_files


def build(portable, output, compiler):
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="fm-installer-") as temp:
        root = Path(temp)
        with ZipFile(portable) as archive:
            for name in archive.namelist():
                path = PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
                    raise ValueError("La portátil contiene una ruta inválida.")
            archive.extractall(root)
        payload = root / "FlaskManager"
        if not amd64_pe(payload / "FlaskManager.exe"):
            raise ValueError("La distribución portátil debe contener FlaskManager.exe para Windows x64.")
        validate_files(payload / "_internal" / "ocr")
        (payload / "portable.flag").unlink()
        shutil.copy2(ROOT / "assets" / "licenses" / "nsis.txt", payload / "Licencia de NSIS.txt")
        paths = sorted(payload.rglob("*"), key=lambda path: (len(path.parts), str(path)), reverse=True)
        commands = []
        for path in paths:
            name = str(path.relative_to(payload)).replace("/", "\\").replace("$", "$$")
            if '"' in name:
                raise ValueError("El nombre de un archivo interno contiene comillas.")
            operation = "Delete" if path.is_file() else "RMDir"
            commands.append(f'  {operation} "$INSTDIR\\{name}"')
        removal = root / "RemoveFiles.nsh"
        removal.write_text("\n".join(commands) + "\n", encoding="utf-8-sig")
        candidate = root / "FlaskManager-Setup.exe"
        prefix = "/" if sys.platform == "win32" else "-"
        subprocess.run([compiler, prefix + "V3", f"{prefix}DAPP_VERSION={VERSION}",
                        f"{prefix}DAPP_OUTPUT={candidate}", f"{prefix}DAPP_BUILD={payload}",
                        f"{prefix}DAPP_REMOVE={removal}",
                        f"{prefix}DAPP_ICON={ROOT / 'assets' / 'flaskmanager.ico'}",
                        str(ROOT / "installer" / "FlaskManager.nsi")], check=True)
        if not amd64_pe(candidate):
            raise ValueError("El instalador de NSIS generado no es PE x64.")
        temporary = output.with_suffix(".tmp")
        shutil.copy2(candidate, temporary)
        temporary.replace(output)


def main():
    parser = ArgumentParser(description="Ensamblar el instalador x64 sin conexión con NSIS 3.11.")
    parser.add_argument("portable", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--makensis", default="makensis")
    args = parser.parse_args()
    build(args.portable, args.output, args.makensis)


if __name__ == "__main__":
    main()
