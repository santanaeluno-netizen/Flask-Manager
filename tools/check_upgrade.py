"""Use a disposable Windows installation to test the actual packaged updater."""
import ctypes
from ctypes import wintypes
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config.version import VERSION
from core import updates, upgrade


def check(archive):
    with TemporaryDirectory(prefix="fm-check-") as temp:
        base = Path(temp)
        root = base / "Flask Manager"
        work = root / ".fm-update-selftest01"
        work.mkdir(parents=True)
        payload = work / "FlaskManager"
        updates.unpack(archive, payload, VERSION, Event(), lambda _: None)
        shutil.copytree(payload, work / "runner")
        # This tests the real on-disk handoff, not version discovery or the network.
        shutil.copytree(payload, root, dirs_exist_ok=True)
        (root/"version.txt").write_text("old", encoding="ascii")
        (root/"_internal"/"old-runtime.txt").touch()
        (root/"data").mkdir()
        preferences = root/"data"/"settings-poe2.json"
        preferences.write_bytes(b'{"profile":"poe2"}')
        saved = preferences.read_bytes()
        # Use our own short-lived process as the waiting target. The new
        # frozen instance uses only the simulator, with an isolated profile.
        env = os.environ.copy()
        env.pop("QT_QPA_PLATFORM", None)
        with subprocess.Popen([sys.executable, "-c", "import time;time.sleep(2)"]) as parent:
            p = subprocess.Popen([work / "runner" / updates.EXE,"--fm-apply",str(parent.pid),
                                  "poe2","simulator"],cwd=work/"runner",env=env)
            try:
                end=monotonic()+90
                while monotonic()<end and p.poll() is None and not (work/"ready").is_file():
                    sleep(.05)
                receipt=(work/"ready").read_text(encoding="ascii").split()
                pid=int(receipt[0])
                assert receipt[1]==VERSION
                kernel=ctypes.WinDLL("kernel32")
                kernel.OpenProcess.restype=wintypes.HANDLE
                handle=kernel.OpenProcess(0x00100001,False,pid)
                assert handle
                try:
                    assert p.wait(timeout=30)==0
                    assert (root/"version.txt").read_text().strip()==VERSION
                    assert not (root/"_internal"/"old-runtime.txt").exists()
                    assert (root/"portable.flag").exists() and preferences.read_bytes()==saved
                    for _ in range(100):
                        if not work.exists():break
                        sleep(.1)
                    assert not work.exists()
                    print("Actualizador de Windows verificado. Se conservó el perfil de PoE 2.")
                finally:
                    kernel.TerminateProcess(wintypes.HANDLE(handle),0)
                    kernel.WaitForSingleObject(wintypes.HANDLE(handle),10000)
                    kernel.CloseHandle(wintypes.HANDLE(handle))
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()


if __name__=="__main__":
    check(ROOT/"release"/VERSION/f"FlaskManager-{VERSION}-Portable.zip")
