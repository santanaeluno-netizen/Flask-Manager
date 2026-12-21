import ctypes as ct
from ctypes import wintypes as wt

from core.keys import KEYS
from core.window_detector import bind


class TargetKeyboard:
    """Publica eventos únicamente en la ventana identificada, tras verificar el foco."""

    def __init__(self, window):
        self.window = window
        self.post = bind(window.user, "PostMessageW", wt.BOOL, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        self.scan = bind(window.user, "MapVirtualKeyW", wt.UINT, wt.UINT, wt.UINT)

    def send(self, target, key):
        code = KEYS[key]
        scan = self.scan(code, 4)
        flags = 1 | ((scan & 0xFF) << 16)
        if scan >> 8 in (0xE0, 0xE1):
            flags |= 1 << 24
        if not self.window.is_foreground(target) or not self.post(target.hwnd, 0x0100, code, flags):
            return False
        # Completar la pareja en el HWND original aunque el foco haya cambiado.
        return (self.window.pid(target.hwnd) == target.pid
                and bool(self.post(target.hwnd, 0x0101, code, flags | (3 << 30))))


class GlobalHotkey:
    WM_HOTKEY = 0x0312

    def __init__(self, user):
        self.register = bind(user, "RegisterHotKey", wt.BOOL, wt.HWND, ct.c_int, wt.UINT, wt.UINT)
        self.unregister = bind(user, "UnregisterHotKey", wt.BOOL, wt.HWND, ct.c_int)
        self.peek = bind(user, "PeekMessageW", wt.BOOL, ct.POINTER(wt.MSG), wt.HWND,
                         wt.UINT, wt.UINT, wt.UINT)
        self.keys = {}

    def change(self, key, panel_key):
        requested = {1: key, 2: panel_key}
        if requested == self.keys:
            return ""
        self.close()
        self.poll()
        failed = []
        for identifier, name in requested.items():
            if self.register(None, identifier, 0x4000, KEYS[name]):  # MOD_NOREPEAT.
                self.keys[identifier] = name
            else:
                failed.append(name)
        return "Teclas globales ocupadas o no disponibles: " + ", ".join(failed) if failed else ""

    def poll(self):
        toggle = panel = 0
        message = wt.MSG()
        while self.peek(ct.byref(message), None, self.WM_HOTKEY, self.WM_HOTKEY, 1):
            if message.wParam == 1:
                toggle += 1
            elif message.wParam == 2:
                panel += 1
        return toggle, panel

    def close(self):
        for identifier in self.keys:
            self.unregister(None, identifier)
        self.keys.clear()
