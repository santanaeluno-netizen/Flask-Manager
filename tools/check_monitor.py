"""Muestreo reproducible del HUD con el runtime exclusivo de monitorización."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys
from time import monotonic, process_time, sleep

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config.settings import load
from core.runtime import Runtime
from core.window_detector import enable_dpi_awareness


def record(settings, seconds, output):
    worker = Runtime(settings, monitor_only=True)
    started, cpu = monotonic(), process_time()
    last = None
    samples = []
    states = {}
    try:
        while monotonic() - started < seconds:
            dashboard = worker.dashboard
            tag = dashboard.state.status.value
            states[tag] = states.get(tag, 0) + 1
            sample = dashboard.sample
            if sample is not None and sample.observed != last:
                last = sample.observed
                samples.append(dict(t=round(monotonic()-started, 3), vida=sample.life, mana=sample.mana,
                                    detalle=sample.error or sample.detail, ms=round(sample.duration_ms, 2)))
            sleep(.1)
    finally:
        worker.close()
    result = dict(segundos=round(monotonic()-started, 2), cpu_proceso_segundos=round(process_time()-cpu, 3),
                  estados_por_sondeo=states, muestras=samples, hilo_finalizado=not worker.thread.is_alive())
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--segundos", type=float, default=90)
    parser.add_argument("--metodo", choices=["ocr", "orb", "auto"])
    args = parser.parse_args()
    enable_dpi_awareness()
    settings, error = load(args.config)
    if error or not args.config.is_file():
        raise SystemExit(error or "Falta la configuración de prueba.")
    if args.metodo:
        settings = replace(settings, life=replace(settings.life, method=args.metodo),
                           mana=replace(settings.mana, method=args.metodo))
    record(settings, args.segundos, args.output)

