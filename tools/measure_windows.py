"""Medición nativa. Abre un monitor visual en la segunda pantalla, sin emisor de teclado."""
import argparse
import ctypes
from ctypes import wintypes as wt
from dataclasses import replace
from pathlib import Path
from statistics import median
import json
import sys
from time import monotonic, perf_counter, process_time, sleep

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PIL import Image
from core.window_detector import WindowDetector, enable_dpi_awareness
from games.poe1 import ADAPTER
from gui.main_window import MainWindow
from vision.capture import grab
from vision.numeric_reader import read_detail
from vision.orb_reader import raw_level


class Memory(ctypes.Structure):
    _fields_ = [("cb",wt.DWORD),("faults",wt.DWORD)] + [
        (name,ctypes.c_size_t) for name in ("peak","working","a","b","c","d","e","f")]


def working_set():
    data = Memory()
    data.cb = ctypes.sizeof(data)
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(wt.HANDLE(-1),ctypes.byref(data),data.cb)
    return round(data.working/1048576,2) if ok else None


def distribution(data):
    if not data:
        return {"n":0}
    ordered = sorted(data)
    return dict(n=len(data),min=round(min(data),3),mediana=round(median(data),3),
                p95=round(ordered[round((len(data)-1)*.95)],3),max=round(max(data),3))


def measure(config, output, seconds):
    enable_dpi_awareness()
    app = QApplication([])
    main = MainWindow(False,config,monitor_only=True)
    main.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    if len(app.screens())>1:
        main.move(app.screens()[1].availableGeometry().topLeft())
    main.show()
    metrics = {}
    try:
        main.runtime.request("monitor",False)
        for name, method, period in (("inactivo",None,8),("esfera","orb",seconds),("ocr","ocr",seconds)):
            if method:
                if main.runtime.dashboard.target:
                    main.desktop.focus_target(main.runtime.dashboard.target)
                settings = main.settings
                main.runtime.request("settings",replace(settings,life=replace(settings.life,method=method),
                                                         mana=replace(settings.mana,method=method)))
                main.runtime.request("monitor",True)
            start, cpu = monotonic(),process_time()
            latencies, processing, ram = [],[],[]
            previous = None
            states = {}
            while monotonic()-start < period:
                app.processEvents()
                state = main.desktop.dashboard.state.status.value
                states[state] = states.get(state, 0) + 1
                sample = main.desktop.dashboard.sample
                if sample and previous!=sample.observed:
                    previous = sample.observed
                    latencies.append((monotonic()-sample.observed)*1000)
                    processing.append(sample.duration_ms)
                if not ram or monotonic()-start >=len(ram):
                    ram.append(working_set())
                sleep(.01)
            elapsed = monotonic()-start
            metrics[name] = dict(estados=states,segundos=round(elapsed,2),cpu_porcentaje_un_nucleo=round(100*(process_time()-cpu)/elapsed,2),
                ram_MiB=distribution([m for m in ram if m]),latencia_hasta_panel_ms=distribution(latencies),
                procesamiento_ms=distribution(processing))
        main.runtime.request("monitor",False)
        detector=WindowDetector(ADAPTER)
        target=detector.search()
        if target and detector.is_foreground(target):
            region = main.settings.life.text_region
            times=[]
            for _ in range(30):
                if not detector.is_foreground(target):
                    break
                start=perf_counter()
                grab(target.bounds,region)
                times.append((perf_counter()-start)*1000)
            metrics["captura_region_ms"]=distribution(times)
        times=[]
        with Image.open(ROOT/"assets"/"ocr-probe.png") as image:
            for _ in range(20):
                start=perf_counter()
                value,_=read_detail(image)
                assert value==25
                times.append((perf_counter()-start)*1000)
        metrics["ocr_privado_imagen_ms"]=distribution(times)
        times=[]
        image=Image.new("RGB",(150,150),"#af2431")
        for _ in range(300):
            start=perf_counter()
            raw_level(image,"life")
            times.append((perf_counter()-start)*1000)
        metrics["esfera_sintetica_ms"]=distribution(times)
    finally:
        main.shutdown()
        metrics["hilo_finalizado"]=not main.runtime.thread.is_alive()
        output.write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--segundos",type=int,default=45)
    args=parser.parse_args()
    measure(args.config,args.output,args.segundos)

