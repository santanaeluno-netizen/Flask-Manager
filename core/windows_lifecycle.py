from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as wt

from core.window_detector import bind


def mark_simulator(widget):
    from PySide6.QtWidgets import QApplication
    if QApplication.platformName() == "windows":
        set_prop = bind(ct.WinDLL("user32"), "SetPropW", wt.BOOL, wt.HWND, wt.LPCWSTR, wt.HANDLE)
        set_prop(int(widget.winId()), "FlaskManager.Simulation", 1)


@contextmanager
def application_mutex(simulate=False):
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    create = bind(kernel, "CreateMutexW", wt.HANDLE, ct.c_void_p, wt.BOOL, wt.LPCWSTR)
    close = bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
    handle = create(None, False, "FlaskManager.Simulator" if simulate else "FlaskManager.App")
    error = ct.get_last_error()
    if not handle:
        raise ct.WinError(error)
    try:
        yield simulate or error != 183  # ERROR_ALREADY_EXISTS
    finally:
        close(handle)
