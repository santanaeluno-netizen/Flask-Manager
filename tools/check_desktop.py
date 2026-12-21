"""Comprobaciones nativas de escritorio con preferencias desechables."""
from dataclasses import replace
import ctypes
from ctypes import wintypes as wt
import json
from pathlib import Path
import sys
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton, QSystemTrayIcon
from config.settings import load
from core.window_detector import enable_dpi_awareness
from gui.main_window import MainWindow


def wait(app, condition, seconds=4):
    end = monotonic()+seconds
    while monotonic()<end:
        app.processEvents()
        if condition():
            return True
        sleep(.015)
    return False


def main(output):
    enable_dpi_awareness()
    app = QApplication([])
    directory = output.parent
    app.setQuitOnLastWindowClosed(False)
    main_window = MainWindow(True, directory/"desktop-simulation.json")
    report = {}
    try:
        main_window.show()
        main_window.open_test_window()
        probe = main_window.test_window
        native = main_window.desktop.native
        native.focus(int(probe.winId()))
        report["ventana_con_foco"] = wait(app, lambda: native.foreground()==int(probe.winId()), 8)
        report["envio_a_ventana_propia"] = probe.send_probe()
        report["recepcion_1"] = wait(app, lambda: probe.count == 1)
        report["segunda_recepcion"] = probe.send_probe() and wait(app, lambda: probe.count==2)
        report["registro_recepcion"] = probe.log.toPlainText()
        main_window.restore()
        native.focus(int(main_window.winId()))
        wait(app, main_window.isActiveWindow)
        report["rechazo_fuera_de_foco"] = not probe.send_probe() and probe.count==2
        # Mantener la superficie de ensayo descubierta incluso si otra aplicación conserva
        # el foco en el monitor secundario. Esta marca sólo existe en este ensayo.
        probe.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        probe.show()
        screens = app.screens()
        report["monitores"] = []
        for screen in screens:
            area = screen.availableGeometry()
            probe.resize(min(800,area.width()-80),min(550,area.height()-80))
            probe.move(area.x()+30,area.y()+30)
            probe.raise_()
            native.focus(int(probe.winId()))
            wait(app, lambda: main_window.desktop.compact.isVisible() and probe.screen()==screen)
            main_window.refresh()
            compact = main_window.desktop.compact
            target = main_window.desktop.dashboard.target
            trace = {}
            if target and target.bounds and compact.area:
                from core.overlay_layout import anchor
                from ctypes import wintypes as wt
                width,height = compact.update_view(main_window.desktop.dashboard.state.status,main_window.settings.desktop)
                position = anchor(compact.area,width,height,main_window.settings.desktop.x,main_window.settings.desktop.y)
                trace["foco"] = main_window.test_detector.is_foreground(target)
                trace["area"] = str(compact.area)
                if position:
                    trace["oculta"] = native.occluders(target.hwnd,int(compact.winId()),position)[0]
                    cursor = native.window(target.hwnd,3)
                    classes=[]
                    visited=set()
                    while cursor and cursor not in visited:
                        visited.add(cursor)
                        rect = native.current_rect(cursor)
                        if rect and native.visible(cursor) and not native.iconic(cursor) and rect.intersects(position):
                            name=ctypes.create_unicode_buffer(128)
                            ctypes.windll.user32.GetClassNameW(wt.HWND(cursor),name,128)
                            classes.append((name.value,str(rect),hex(native.extended(cursor,-20)&0xffffffff)))
                        cursor=native.window(cursor,3)
                    trace["superpuestas"] = classes
            rect = native.current_rect(int(compact.winId()))
            report["monitores"].append(dict(nombre=screen.name(), dpi=screen.logicalDotsPerInch(),
                visible=compact.isVisible(), geometria=trace, en_el_monitor=bool(rect and screen.geometry().contains(
                    round(rect.x/screen.devicePixelRatio()),round(rect.y/screen.devicePixelRatio())))))
        main_window.desktop.toggle_panel()
        panel = main_window.desktop.panel
        wait(app, panel.isVisible)
        report["pie_visible"] = all(any(b.text()==name and b.isVisibleTo(panel) and panel.rect().contains(
            b.mapTo(panel,b.rect().center())) for b in panel.findChildren(QPushButton)) for name in ("Guardar","Cancelar","Aplicar"))
        get_affinity = ctypes.windll.user32.GetWindowDisplayAffinity
        get_affinity.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
        affinities = {}
        for include in (True,False):
            new = replace(main_window.settings,desktop=replace(main_window.settings.desktop,include_in_captures=include))
            main_window.apply_settings(new)
            main_window.refresh()
            value=wt.DWORD()
            ok=get_affinity(int(panel.winId()),ctypes.byref(value))
            affinities[str(include)] = value.value if ok else None
        report["afinidad_panel_Windows"] = affinities
        main_window.desktop.close_panel()
        if QSystemTrayIcon.isSystemTrayAvailable():
            main_window.desktop.setup_tray()
            main_window.showMinimized()
            report["minimizar_a_bandeja"] = wait(app,lambda: not main_window.isVisible())
            main_window.desktop.tray_activated(QSystemTrayIcon.ActivationReason.DoubleClick)
            report["restaurar"] = wait(app,main_window.isVisible)
    finally:
        main_window.shutdown()
        report["temporizadores_detenidos"] = not main_window.timer.isActive()
        output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    main(Path(sys.argv[1]))

