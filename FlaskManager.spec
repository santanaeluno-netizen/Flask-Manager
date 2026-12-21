# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata, get_package_paths

root = Path(SPECPATH)
assets = root / "assets"
prepared = root / "build" / "redistributable"
datas = [
    (str(root / "gui/exile_forge/forge.qss"), "gui/exile_forge"),
    (str(root / "gui/exile_forge/art"), "gui/exile_forge/art"),
    (str(assets / "flaskmanager.ico"), "assets"),
    (str(assets / "ocr-probe.png"), "assets"),
    (str(assets / "licenses"), "licenses"),
    (str(root / "docs" / "licencias.md"), "licenses"),
    (str(root / "config" / "profiles"), "config/profiles"),
]
for distribution in ("PySide6-Essentials", "shiboken6", "Pillow", "mss", "numpy", "opencv-python-headless"):
    datas += copy_metadata(distribution)

binaries = []
version = None
if sys.platform == "win32":
    if not (prepared / "ocr" / "manifest.json").is_file():
        raise SystemExit("Ejecuta construir.cmd para preparar el OCR privado.")
    # Mantener las DLL del OCR junto a su ejecutable, como datos separados de las DLL de Python/Qt.
    datas += [(str(prepared / "ocr"), "ocr")]
    qt_folder = Path(get_package_paths("PySide6")[1])
    for name in ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_codecvt_ids.dll",
                 "vcruntime140.dll", "vcruntime140_1.dll"):
        crt = qt_folder / name
        if not crt.is_file():
            raise SystemExit(f"Falta el runtime privado incluido en el wheel de PySide6: {name}")
        binaries.append((str(crt), "."))
    version = str(prepared / "version.txt")

a = Analysis(
    [str(root / "app.py")], pathex=[str(root)], binaries=binaries, datas=datas,
    hiddenimports=["PySide6.QtSvg"], excludes=["tkinter", "pytest", "PyQt5", "PyQt6"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="FlaskManager", console=False,
          icon=str(assets / "flaskmanager.ico") if sys.platform == "win32" else None,
          version=version, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="FlaskManager", upx=False)
