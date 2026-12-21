import ctypes as ct
import sys
from ctypes import wintypes as wt

from core.overlay_layout import Rect
from core.session_manager import Target

ENUM_CALLBACK = getattr(ct, "WINFUNCTYPE", ct.CFUNCTYPE)(wt.BOOL, wt.HWND, wt.LPARAM)


def bind(dll, name, result, *arguments):
    fn = getattr(dll, name)
    fn.argtypes = arguments
    fn.restype = result
    return fn


def enable_dpi_awareness():
    if sys.platform == "win32":
        set_context = bind(ct.WinDLL("user32"), "SetProcessDpiAwarenessContext", wt.BOOL, wt.HANDLE)
        set_context(ct.c_void_p(-4))  # PER_MONITOR_AWARE_V2, antes de crear QApplication.


class WindowDetector:
    def __init__(self, adapter):
        self.adapter = adapter
        self.user = ct.WinDLL("user32", use_last_error=True)
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        self.foreground = bind(self.user, "GetForegroundWindow", wt.HWND)
        self.window_text = bind(self.user, "GetWindowTextW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int)
        self.ui_handles = ()
        self.overlay = 0
        self.property = bind(self.user, "GetPropW", wt.HANDLE, wt.HWND, wt.LPCWSTR)
        self.root_owner = bind(self.user, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
        self.window_rect = bind(self.user, "GetWindowRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT))
        self.owner = bind(self.user, "GetWindow", wt.HWND, wt.HWND, wt.UINT)
        self.visible = bind(self.user, "IsWindowVisible", wt.BOOL, wt.HWND)
        self.iconic = bind(self.user, "IsIconic", wt.BOOL, wt.HWND)
        self.window_pid = bind(self.user, "GetWindowThreadProcessId", wt.DWORD, wt.HWND, ct.POINTER(wt.DWORD))
        self.client_rect = bind(self.user, "GetClientRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT))
        self.to_screen = bind(self.user, "ClientToScreen", wt.BOOL, wt.HWND, ct.POINTER(wt.POINT))
        self.dpi = bind(self.user, "GetDpiForWindow", wt.UINT, wt.HWND)
        self.monitor = bind(self.user, "MonitorFromWindow", wt.HANDLE, wt.HWND, wt.DWORD)
        self.monitor_dpi = bind(ct.WinDLL("shcore"), "GetDpiForMonitor", ct.c_long,
                                wt.HMONITOR, wt.UINT, ct.POINTER(wt.UINT), ct.POINTER(wt.UINT))
        self.cloaked = bind(ct.WinDLL("dwmapi"), "DwmGetWindowAttribute", ct.c_long,
                            wt.HWND, wt.DWORD, ct.c_void_p, wt.DWORD)
        self.enumerate = bind(self.user, "EnumWindows", wt.BOOL, ENUM_CALLBACK, wt.LPARAM)
        self.open_process = bind(kernel, "OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
        self.close_handle = bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
        self.process_path = bind(kernel, "QueryFullProcessImageNameW", wt.BOOL, wt.HANDLE,
                                 wt.DWORD, wt.LPWSTR, ct.POINTER(wt.DWORD))

    def simulator_foreground(self):
        hwnd = self.foreground()
        return bool(hwnd and self.property(self.root_owner(hwnd, 3) or hwnd, "FlaskManager.Simulation"))

    def pid(self, hwnd):
        value = wt.DWORD()
        return int(value.value) if self.window_pid(hwnd, ct.byref(value)) else 0

    def executable(self, pid):
        handle = self.open_process(0x1000, False, pid)  # Solo consulta de identidad.
        if not handle:
            return ""
        try:
            size = wt.DWORD(32768)
            buffer = ct.create_unicode_buffer(size.value)
            if self.process_path(handle, 0, buffer, ct.byref(size)):
                return buffer.value
            return ""
        finally:
            self.close_handle(handle)

    def bounds(self, hwnd):
        origin, rect = wt.POINT(), wt.RECT()
        cloak = wt.DWORD()
        self.cloaked(hwnd, 14, ct.byref(cloak), ct.sizeof(cloak))
        if (self.iconic(hwnd) or not self.client_rect(hwnd, ct.byref(rect))
                or not self.to_screen(hwnd, ct.byref(origin)) or cloak.value):
            return None
        if rect.right <= 0 or rect.bottom <= 0:
            return None
        return origin.x, origin.y, rect.right, rect.bottom

    def refresh(self, target):
        if self.pid(target.hwnd) != target.pid:
            return None
        return self.describe(target.hwnd, target.pid)

    def describe(self, hwnd, pid):
        bounds = self.bounds(hwnd) if self.visible(hwnd) else None
        monitor = self.monitor(hwnd, 2)
        x, y = wt.UINT(), wt.UINT()
        effective_dpi = x.value if monitor and self.monitor_dpi(monitor, 0, ct.byref(x), ct.byref(y)) == 0 else 0
        return Target(hwnd, pid, bounds, effective_dpi or self.dpi(hwnd) or 96, monitor or 0)

    def is_foreground(self, target):
        return (self.foreground() == target.hwnd and self.pid(target.hwnd) == target.pid
                and not self.iconic(target.hwnd))

    def foreground_bounds(self, target):
        return self.bounds(target.hwnd) if self.is_foreground(target) else None

    def capture_blocked(self, target, region):
        x, y, width, height = target.bounds
        dx, dy, rw, rh = region.pixels(width, height)
        requested = Rect(x + dx, y + dy, rw, rh)
        intersecting = set()
        for handle in (*self.ui_handles, self.overlay):
            if not handle or not self.visible(handle) or self.iconic(handle):
                continue
            bounds = wt.RECT()
            if not self.window_rect(handle, ct.byref(bounds)):
                return True
            rect = Rect(bounds.left, bounds.top, bounds.right-bounds.left, bounds.bottom-bounds.top)
            if rect.intersects(requested):
                if handle == self.overlay:
                    return True
                intersecting.add(handle)
        if intersecting:
            visited = set()
            current = self.owner(target.hwnd, 3)
            while current and current not in visited:
                if current in intersecting:
                    return True
                visited.add(current)
                current = self.owner(current, 3)
        return False

    def search(self):
        foreground = self.foreground()
        if foreground:
            selected = self._candidate(foreground, {})
            if selected:
                return selected

        candidates, executables = [], {}

        @ENUM_CALLBACK
        def visit(hwnd, _):
            target = self._candidate(hwnd, executables)
            if target:
                candidates.append(target)
            return True

        self.enumerate(visit, 0)
        return max(candidates, key=lambda item: item.bounds[2] * item.bounds[3] if item.bounds else 0,
                   default=None)

    def _candidate(self, hwnd, executables):
        if not self.visible(hwnd) or self.owner(hwnd, 4):  # GW_OWNER
            return None
        pid = self.pid(hwnd)
        if not pid:
            return None
        if pid not in executables:
            executables[pid] = self.executable(pid)
        if not self.adapter.matches(executables[pid]):
            return None
        title = ct.create_unicode_buffer(512)
        self.window_text(hwnd, title, len(title))
        if self.adapter.matches_window(executables[pid], title.value):
            return self.describe(hwnd, pid)
        return None
