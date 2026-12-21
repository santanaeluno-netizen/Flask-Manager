from core.window_detector import enable_dpi_awareness

enable_dpi_awareness()

from gui.main_window import run

raise SystemExit(run(simulate=True))
