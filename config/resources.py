from pathlib import Path
import sys


def resource_root():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


def portable_directory():
    if getattr(sys, "frozen", False):
        directory = Path(sys.executable).resolve().parent
        if (directory / "portable.flag").is_file():
            return directory / "data"
    return None
