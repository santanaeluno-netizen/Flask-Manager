import argparse
import sys

from config.version import VERSION
from core.window_detector import enable_dpi_awareness


def main():
    if sys.argv[1:2] == ["--fm-apply"]:
        from core.upgrade import helper_main
        return helper_main(sys.argv[2:])
    parser = argparse.ArgumentParser(description=f"Flask Manager {VERSION}")
    parser.add_argument("--simulador", action="store_true", help="Probar sin enviar teclas.")
    parser.add_argument("--bandeja", action="store_true", help="Arrancar en la bandeja si está disponible.")
    parser.add_argument("--diagnostico", action="store_true", help="Abrir el diagnóstico de la instalación.")
    parser.add_argument("--config", help="Ruta alternativa a un archivo JSON de preferencias.")
    parser.add_argument("--perfil", choices=("poe1", "poe2"), help="Abrir directamente el perfil de este juego.")
    parser.add_argument("--verificar-distribucion", metavar="INFORME", help=argparse.SUPPRESS)
    parser.add_argument("--monitorizacion", action="store_true", help="Abrir en modo exclusivo de lectura visual.")
    args = parser.parse_args()
    from config.resources import portable_directory
    from config.settings import default_path
    from pathlib import Path
    from logging.handlers import RotatingFileHandler
    import logging
    base = Path(args.config).parent if args.config else portable_directory() or default_path().parent
    if getattr(sys, "frozen", False):
        def log_exception(kind, error, traceback):
            try:
                base.mkdir(parents=True, exist_ok=True)
                handler = RotatingFileHandler(base / "errores.log", maxBytes=262144, backupCount=2, encoding="utf-8")
                logger = logging.getLogger("FlaskManager")
                logger.addHandler(handler)
                try:
                    logger.error("Error de aplicación", exc_info=(kind, error, traceback))
                finally:
                    logger.removeHandler(handler)
                    handler.close()
            except OSError:
                pass
        sys.excepthook = log_exception
    enable_dpi_awareness()
    if args.verificar_distribucion:
        from core.diagnostics import write_distribution_report

        return write_distribution_report(args.verificar_distribucion)
    simulate = args.simulador or sys.platform != "win32"
    if sys.platform != "win32":
        from gui.main_window import run

        return run(True, args.config, diagnostic=args.diagnostico, profile=args.perfil)
    from core.windows_lifecycle import application_mutex
    from gui.main_window import run

    with application_mutex(simulate) as available:
        if not available:
            from PySide6.QtWidgets import QApplication, QMessageBox

            application = QApplication([sys.argv[0]])
            QMessageBox.information(None, "Flask Manager", "Ya hay una instancia de Flask Manager. Busca su icono en la bandeja.")
            return 1
        return run(simulate, args.config, args.bandeja, args.diagnostico, args.monitorizacion, args.perfil)


if __name__ == "__main__":
    sys.exit(main())
