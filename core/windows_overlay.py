"""Composición de escritorio de Windows, con seguimiento por rectángulos físicos."""
import ctypes as ct
from ctypes import wintypes as wt

from core.overlay_layout import Rect
from core.window_detector import bind


class MonitorInfo(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("monitor", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]


def rect_from(native):
    return Rect(native.left, native.top, native.right - native.left, native.bottom - native.top)


class WindowsOverlay:
    def __init__(self):
        user = ct.WinDLL("user32", use_last_error=True)
        dwm = ct.WinDLL("dwmapi")
        self.position = bind(user, "SetWindowPos", wt.BOOL, wt.HWND, wt.HWND, ct.c_int, ct.c_int,
                             ct.c_int, ct.c_int, wt.UINT)
        self.window = bind(user, "GetWindow", wt.HWND, wt.HWND, wt.UINT)
        self.visible = bind(user, "IsWindowVisible", wt.BOOL, wt.HWND)
        self.iconic = bind(user, "IsIconic", wt.BOOL, wt.HWND)
        self.extended = bind(user, "GetWindowLongPtrW", ct.c_ssize_t, wt.HWND, ct.c_int)
        self.rect = bind(user, "GetWindowRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT))
        self.monitor = bind(user, "GetMonitorInfoW", wt.BOOL, wt.HMONITOR, ct.POINTER(MonitorInfo))
        self.affinity = bind(user, "SetWindowDisplayAffinity", wt.BOOL, wt.HWND, wt.DWORD)
        self.focus = bind(user, "SetForegroundWindow", wt.BOOL, wt.HWND)
        self.foreground = bind(user, "GetForegroundWindow", wt.HWND)
        self.cursor = bind(user, "GetCursorPos", wt.BOOL, ct.POINTER(wt.POINT))
        self.attribute = bind(dwm, "DwmGetWindowAttribute", ct.c_long, wt.HWND, wt.DWORD,
                              ct.c_void_p, wt.DWORD)
        self.composition = bind(dwm, "DwmIsCompositionEnabled", ct.c_long, ct.POINTER(wt.BOOL))

    def composited(self):
        value = wt.BOOL()
        return self.composition(ct.byref(value)) == 0 and bool(value.value)

    def pointer(self):
        point = wt.POINT()
        self.cursor(ct.byref(point))
        return point.x, point.y

    def available(self, target):
        area = Rect(*target.bounds)
        info = MonitorInfo()
        info.size = ct.sizeof(info)
        return area.intersection(rect_from(info.monitor)) if self.monitor(target.monitor, ct.byref(info)) else area

    def current_rect(self, hwnd):
        native = wt.RECT()
        return rect_from(native) if self.rect(hwnd, ct.byref(native)) else None

    def occluders(self, target, overlay, proposed):
        """Busca ventanas visibles situadas por encima del juego en la pila de composición."""
        preceding = None
        topmost = bool(self.extended(target, -20) & 8)
        visited = {target}
        current = self.window(target, 3)  # GW_HWNDPREV
        while current and current not in visited:
            visited.add(current)
            if current != overlay:
                if preceding is None and bool(self.extended(current, -20) & 8) == topmost:
                    preceding = current
                if self.visible(current) and not self.iconic(current):
                    cloak, native = wt.DWORD(), wt.RECT()
                    self.attribute(current, 14, ct.byref(cloak), ct.sizeof(cloak))
                    if not cloak.value:
                        result = self.attribute(current, 9, ct.byref(native), ct.sizeof(native))
                        if (result == 0 or self.rect(current, ct.byref(native))) and rect_from(native).intersects(proposed):
                            return True, preceding, topmost
            current = self.window(current, 3)
        return False, preceding, topmost

    def place(self, hwnd, rect, target=None, above=None, topmost=False):
        if target is None:
            above, topmost = -1, True  # panel interactivo
        current_topmost = bool(self.extended(hwnd, -20) & 8)
        if current_topmost != topmost:
            self.position(hwnd, -1 if topmost else -2, 0, 0, 0, 0, 0x0013)
        sibling = above if above is not None else (-1 if topmost else 0)
        if self.current_rect(hwnd) != rect or (target and self.window(hwnd, 2) != target):
            return bool(self.position(hwnd, sibling, rect.x, rect.y, rect.w, rect.h, 0x0010))
        return True

    def exclude_from_capture(self, hwnd, exclude=True):
        return bool(self.affinity(hwnd, 0x00000011 if exclude else 0))  # WDA_EXCLUDEFROMCAPTURE
