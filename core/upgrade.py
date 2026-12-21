"""Transactional Windows update using an independent copy of the verified application."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from time import monotonic, sleep

from config.version import VERSION
from core.updates import EXE, FILES, UpdateError

STAGE = re.compile(r"\.fm-update-[a-zA-Z0-9_-]{8,32}")
READY = "FLASK_MANAGER_READY"
MODES = {"main": [], "monitor": ["--monitorizacion"], "simulator": ["--simulador"]}


def regular(path):
    return not path.is_symlink() and not path.is_junction()


def check_layout(root, work):
    if (work.parent != root or not STAGE.fullmatch(work.name) or not regular(work)
            or not regular(root) or not (root / EXE).is_file()
            or not (root / "_internal").is_dir() or not regular(work / "FlaskManager")
            or not regular(work / "runner")):
        raise UpdateError("No se reconoció la carpeta de Flask Manager.")
    for folder in (root, work / "FlaskManager"):
        if any(not regular(folder / name) for name in FILES):
            raise UpdateError("La instalación contiene vínculos que no se pueden reemplazar.")
    if any(not (work / "FlaskManager" / name).exists() for name in FILES):
        raise UpdateError("No se completó la preparación de la versión nueva.")


def move(source, target):
    for attempt in range(41):
        try:
            source.rename(target)
            return
        except PermissionError:
            if attempt == 40:
                raise
            sleep(.15)


class RollbackError(UpdateError):
    pass


def replace_files(root, work, launch):
    """Replace only the application. Neither profiles nor installer metadata are part of FILES."""
    check_layout(root, work)
    previous = work / "previous"
    previous.mkdir()
    saved, moved = [], []
    try:
        for name in FILES:
            if (root / name).exists():
                move(root / name, previous / name)
                saved.append(name)
        for name in FILES:
            move(work / "FlaskManager" / name, root / name)
            moved.append(name)
        launch()
    except Exception:
        try:
            for name in reversed(moved):
                move(root / name, work / "FlaskManager" / name)
            for name in reversed(saved):
                move(previous / name, root / name)
        except OSError as recovery:
            raise RollbackError(f"Se requiere recuperación manual. Copia de seguridad en {previous}") from recovery
        raise


def run_exe(exe, args, marker=None):
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    env.pop(READY, None)
    if marker:
        env[READY] = marker
    return subprocess.Popen([str(exe), *args], cwd=exe.parent, env=env, close_fds=True)


def start_helper(work, profile, mode):
    root = Path(sys.executable).resolve().parent
    check_layout(root, work)
    if mode not in MODES or profile not in ("poe1","poe2"):
        raise UpdateError("El perfil de reinicio es desconocido.")
    return run_exe(work / "runner" / EXE, ["--fm-apply", str(os.getpid()), profile, mode])


def wait_parent(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel.OpenProcess
    handle.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    handle.restype = wintypes.HANDLE
    proc = handle(0x00100000, False, pid)  # SYNCHRONIZE only
    if not proc:
        if ctypes.get_last_error() == 87:  # Process already gone.
            return
        raise UpdateError("No se pudo comprobar el cierre de Flask Manager.")
    try:
        wait = kernel.WaitForSingleObject
        wait.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        wait.restype = wintypes.DWORD
        if wait(proc, 60000) != 0:
            raise UpdateError("Flask Manager sigue abierto. Cierra sus ventanas e inténtalo de nuevo.")
    finally:
        kernel.CloseHandle(wintypes.HANDLE(proc))


def wait_ready(child, work, timeout=45):
    end = monotonic() + timeout
    try:
        while monotonic() < end and child.poll() is None:
            ready = work / "ready"
            if ready.is_file() and ready.read_text("ascii") == f"{child.pid} {VERSION}":
                return
            sleep(.15)
    except OSError:
        pass
    if child.poll() is None:
        child.terminate()
        child.wait(timeout=10)
    raise UpdateError("La ventana nueva no confirmó su inicio.")


def update_root():
    return Path(sys.executable).resolve().parent


def mark_ready():
    """Called by the event loop once the selected profile's main window is visible."""
    name = os.environ.pop(READY, "")
    if not STAGE.fullmatch(name):
        return
    root = update_root()
    work = root / name
    if not regular(work) or not (work / "previous").is_dir():
        return
    tmp = work / "started.tmp"
    tmp.write_text(f"{os.getpid()} {VERSION}", encoding="ascii")
    tmp.replace(work / "ready")
    from PySide6.QtCore import QTimer
    def tidy(retries=30):
        if not regular(work) or not (work / "done").is_file():
            if retries:
                QTimer.singleShot(1000, lambda: tidy(retries-1))
            return
        shutil.rmtree(work, ignore_errors=True)
        if work.exists() and retries:
            QTimer.singleShot(1000, lambda: tidy(retries-1))
    QTimer.singleShot(2000, tidy)


def helper_main(argv):
    if sys.platform != "win32" or not getattr(sys, "frozen", False) or len(argv) != 3:
        return 2
    runner = update_root()
    work = runner.parent
    root = work.parent
    pid, profile, mode = argv
    if (runner.name != "runner" or not STAGE.fullmatch(work.name) or not pid.isdecimal()
            or mode not in MODES or profile not in ("poe1", "poe2")):
        return 2
    args = ["--perfil", profile, *MODES[mode]]
    def launch():
        child = run_exe(root / EXE, args, work.name)
        wait_ready(child, work)
    def warn(msg):
        ctypes.windll.user32.MessageBoxW(None, str(msg), "Actualizar Flask Manager", 0x30)
    try:
        check_layout(root, work)
        if (work / "FlaskManager" / "version.txt").read_text("ascii").strip() != VERSION:
            raise UpdateError("La copia auxiliar y el paquete son de versiones diferentes.")
        wait_parent(int(pid))
    except Exception as exc:
        warn(f"No se inició la instalación. {exc}")
        return 1
    try:
        replace_files(root, work, launch)
    except RollbackError as exc:
        warn(str(exc))
        return 1
    except Exception as exc:
        warn(f"No se completó la actualización. Se conservó la versión anterior. {exc}")
        run_exe(root / EXE, args)
        return 1
    (work / "done").touch()
    return 0
