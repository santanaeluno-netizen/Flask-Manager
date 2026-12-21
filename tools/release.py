"""Construye el instalador, la versión portátil y el código fuente."""
from argparse import ArgumentParser
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.prepare_ocr import prepare, sha256
from config.version import VERSION
from vision.ocr_runtime import amd64_pe


IGNORED = {".git", ".venv", ".pytest_cache", "__pycache__", "build", "dist", "release", ".ruff_cache"}
OUTPUT_NAMES = ("FlaskManager-Setup.exe", "FlaskManager-Portable.zip", "FlaskManager-Source.zip",
                "SHA256SUMS.txt", "RELEASE-NOTES.txt", "MANIFEST.json", "DIAGNOSTICO-COMPILADO.json")


def compression_zip(source, destination, prefix="", source_only=False):
    count = 0
    with ZipFile(destination, mode="w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        def files():
            for parent, directories, names in source.walk():
                directories[:] = sorted(name for name in directories
                                        if name not in IGNORED and not name.endswith(".egg-info"))
                for name in sorted(names):
                    yield parent / name
        for path in files():
            relative = path.relative_to(source)
            if (not path.is_file() or any(part in IGNORED or part.endswith(".egg-info") for part in relative.parts)
                    or path.suffix in (".pyc", ".pyo")):
                continue
            if source_only and (path.name in OUTPUT_NAMES or path.name == ".DS_Store"):
                continue
            archive.write(path, (Path(prefix) / relative).as_posix())
            count += 1
    with ZipFile(destination) as archive:
        if not count or archive.testzip() is not None:
            raise ValueError(f"El ZIP generado está vacío o dañado ({destination.name}).")


def find_iscc(explicit):
    if explicit:
        candidate = Path(explicit).resolve()
        if candidate.is_file():
            return str(candidate)
        raise FileNotFoundError(f"No se encontró ISCC en {candidate}.")
    discovered = shutil.which("ISCC.exe")
    if discovered:
        return discovered
    roots = (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
             str(Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs"))
    for root in roots:
        if root:
            for edition in ("Inno Setup 6", "Inno Setup 7"):
                iscc = Path(root) / edition / "ISCC.exe"
                if iscc.is_file():
                    return str(iscc)
    raise FileNotFoundError("Instala Inno Setup 6.4 o superior, o especifica construir.cmd --iscc RUTA.")


def prepare_version():
    major, minor, patch = map(int, VERSION.split("."))
    fixed = (major, minor, patch, 0)
    template = f'''VSVersionInfo(
  ffi=FixedFileInfo(filevers={fixed!r}, prodvers={fixed!r}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('0c0a04b0', [
    StringStruct('CompanyName', 'Flask Manager'),
    StringStruct('FileDescription', 'Flask Manager'),
    StringStruct('FileVersion', '{VERSION}'),
    StringStruct('InternalName', 'FlaskManager'),
    StringStruct('OriginalFilename', 'FlaskManager.exe'),
    StringStruct('ProductName', 'Flask Manager'),
    StringStruct('ProductVersion', '{VERSION}')
  ])]), VarFileInfo([VarStruct('Translation', [3082, 1200])])]
)'''
    (ROOT / "build" / "redistributable" / "version.txt").write_text(template, encoding="utf-8")


def build_windows(stage, output, installer, makensis=None):
    if sys.platform != "win32" or struct.calcsize("P") != 8 or platform.machine().upper() != "AMD64":
        raise ValueError("La compilación del instalador y la versión portátil requiere Windows x64.")
    ocr = prepare()
    prepare_version()
    environment = dict(os.environ)
    environment["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, env=environment, check=True)
    dist = stage / "Distribución de prueba"
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm",
                    "--workpath", str(ROOT / "build" / "pyinstaller"), "--distpath", str(dist),
                    str(ROOT / "FlaskManager.spec")], cwd=ROOT, check=True)
    bundle = dist / "FlaskManager"
    executable = bundle / "FlaskManager.exe"
    if not amd64_pe(executable):
        raise ValueError("El ejecutable generado no es PE x64.")
    report = stage / "diagnóstico interno.json"
    subprocess.run([str(executable), "--verificar-distribucion", str(report)],
                   cwd=stage, check=True, timeout=40)
    data = json.loads(report.read_text(encoding="utf-8"))
    if not data.get("OCR operativo"):
        raise ValueError("La comprobación de OCR del ejecutable falló.")
    shutil.copy2(report, output / "DIAGNOSTICO-COMPILADO.json")
    (bundle / "version.txt").write_text(VERSION + "\n", encoding="ascii")
    if installer:
        subprocess.run([installer, f"/DAppVersion={VERSION}", f"/DAppBuildDir={bundle}",
                        f"/DAppOutputDir={output}", str(ROOT / "installer" / "FlaskManager.iss")],
                       cwd=ROOT, check=True)
        installer_file = output / "FlaskManager-Setup.exe"
        with installer_file.open("rb") as file:
            if file.read(2) != b"MZ":
                raise ValueError("El instalador generado no tiene formato ejecutable.")
    (bundle / "portable.flag").touch()
    shutil.copy2(ROOT / "docs" / "usuario.md", bundle / "Guía de usuario.txt")
    shutil.copy2(ROOT / "docs" / "calibracion-y-windows.md", bundle / "Calibración.txt")
    compression_zip(bundle, output / "FlaskManager-Portable.zip", "FlaskManager")
    portable = output / f"FlaskManager-{VERSION}-Portable.zip"
    (output / "FlaskManager-Portable.zip").rename(portable)
    setup = output / f"FlaskManager-{VERSION}-Setup.exe"
    if makensis:
        from tools.build_nsis import build as build_nsis
        build_nsis(portable, setup, makensis)
    elif installer:
        (output / "FlaskManager-Setup.exe").rename(setup)
    return ocr, {package: version(package) for package in ("PyInstaller", "PySide6-Essentials", "shiboken6",
                                                          "Pillow", "mss", "numpy", "opencv-python-headless")}


def build(destination, source_only=False, skip_installer=False, iscc=None, makensis=None):
    destination.mkdir(parents=True, exist_ok=True)
    if destination.resolve() == ROOT:
        raise ValueError("Elige una carpeta de distribución distinta de la raíz del código fuente.")
    with TemporaryDirectory(prefix="fm-build-") as temp:
        stage = Path(temp)
        output = stage / "release"
        output.mkdir()
        if not source_only:
            compiler = None if skip_installer or makensis else find_iscc(iscc)
            ocr, versions = build_windows(stage, output, compiler, None if skip_installer else makensis)
        else:
            ocr, versions = prepare(), {}
        compression_zip(ROOT, output / "FlaskManager-Source.zip", "FlaskManager", source_only=True)
        notes = [f"Flask Manager {VERSION}", "Perfiles de PoE 1 y PoE 2 con cinco y dos ranuras, respectivamente, y calibraciones independientes.",
                 "El motor inicia desactivado. Consulta la guía de usuario antes de usar el juego.",
                 "Compilación sin firma digital." if not source_only else "Paquete de código fuente.",
                 "Las pruebas en Windows limpio y los modos gráficos se validan con docs/aceptacion-windows.md."]
        (output / "RELEASE-NOTES.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")
        manifest = {
            "version": VERSION, "host": platform.platform(), "python": platform.python_version(),
            "build_environment": os.environ.get("FLASKMANAGER_BUILD_ENVIRONMENT", platform.platform()),
            "mode": "codigo-fuente" if source_only else "windows-x64",
            "signed": False, "installer": ("NSIS" if makensis else "Inno Setup" if not (skip_installer or source_only) else None),
            "dependencies": versions, "tesseract": ocr["tesseract"],
            "tesseract_model": ocr["model"], "tesseract_packages": ocr["packages"],
            "artifacts": {path.name: {"size_bytes": path.stat().st_size, "sha256": sha256(path)}
                          for path in sorted(output.iterdir())},
        }
        (output / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                              encoding="utf-8")
        lines = [f"{sha256(path)}  {path.name}" for path in sorted(output.iterdir())]
        if not source_only:
            reports = ROOT / "docs" / VERSION
            if reports.is_dir():
                for report in sorted(reports.iterdir()):
                    if report.is_file():
                        target = destination / "Informes" / report.name
                        target.parent.mkdir(exist_ok=True)
                        shutil.copy2(report, target)
                        lines.append(f"{sha256(target)}  Informes/{report.name}")
            portable = output / f"FlaskManager-{VERSION}-Portable.zip"
            with ZipFile(portable) as archive:
                # Sólo se descomprime el ZIP que acaba de generar y comprobar esta compilación.
                archive.extractall(destination)
            executable = destination / "FlaskManager" / "FlaskManager.exe"
            lines.append(f"{sha256(executable)}  FlaskManager/FlaskManager.exe")
        (output / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="ascii")
        for path in output.iterdir():
            target = destination / path.name
            temporary = target.with_suffix(target.suffix + ".tmp")
            shutil.copy2(path, temporary)
            temporary.replace(target)
        print(f"Archivos verificados en {destination.absolute()}")


def main():
    parser = ArgumentParser(description=f"Distribución de Flask Manager {VERSION}")
    parser.add_argument("--solo-fuentes", action="store_true")
    parser.add_argument("--sin-instalador", action="store_true")
    parser.add_argument("--iscc")
    parser.add_argument("--makensis", help="Compilador nativo de NSIS para la familia de instaladores NSIS 1.1.0.")
    parser.add_argument("--salida", type=Path, default=ROOT / "release" / VERSION)
    args = parser.parse_args()
    try:
        build(args.salida, args.solo_fuentes, args.sin_instalador, args.iscc, args.makensis)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError) as exc:
        print(f"Fallo en la compilación o distribución: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
