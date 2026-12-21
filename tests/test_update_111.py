from concurrent.futures import Future
from dataclasses import asdict, replace
import os
from time import monotonic, sleep

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
import pytest

from config.settings import Reader, Region, Settings, load, parse
from core import runtime
from core.session_manager import Sample, Target
from gui.calibration_window import CalibrationDialog
from gui.main_window import MainWindow
from vision.comparison import compare, reference
from vision.numeric_reader import read_detail, interpret
from vision.orb_reader import raw_level


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("size,factor", [((800,600), 1), ((2560,1440), 1.5), ((1080,1920), 2)])
def test_zoom_refresh_pixel_edits_and_undo(app, size, factor):
    region = Region(.2,.25,.1,.15)
    settings = replace(Settings(), life=Reader(text_region=region))
    old = Image.new("RGB",size,"red")
    fresh = Future()
    fresh.set_result(Image.new("RGB",size,"blue"))
    dialog = CalibrationDialog(old,settings,capture=lambda _:fresh)
    try:
        dialog.show()
        app.processEvents()
        canvas = dialog.canvas
        point = QPointF(180,160)
        def source_point():
            f = canvas.frame
            return ((point.x()-f.x())/f.width(), (point.y()-f.y())/f.height())
        before = source_point()
        canvas.magnify(2.5*factor,point)
        assert source_point() == pytest.approx(before)
        frame = canvas.frame
        dialog.snap.click()
        dialog.poll_capture()
        assert dialog.image.getpixel((0,0)) == (0,0,255)
        assert canvas.frame == frame and dialog.result_settings().life.text_region == region
        QTest.keyClick(canvas,Qt.Key.Key_Right)
        first = dialog.result_settings().life.text_region.pixels(*size)
        assert first[0] == region.pixels(*size)[0]+1
        QTest.keyClick(canvas,Qt.Key.Key_Right,Qt.KeyboardModifier.ShiftModifier)
        assert dialog.result_settings().life.text_region.pixels(*size)[2] == first[2]+1
        canvas.undo()
        canvas.undo()
        assert dialog.result_settings().life.text_region == region
    finally:
        dialog.reject()


@pytest.mark.parametrize("text,size,background,kind,expected", [
    ("Life: 608/608",(400,95),"#312628","life",100),
    ("Mana 19/323",(320,60),"#1c2834","mana",19*100/323),
    ("9/1000",(420,110),"#504942","life",.9),
    ("Shield: 50/50",(360,72),"#29292a","life",None),
    ("Mana: 323/323",(320,68),"#222222","life",None)])
def test_private_ocr_labels_and_margins(text,size,background,kind,expected):
    image = Image.new("RGB",size,background)
    ImageDraw.Draw(image).text((size[0]//2,size[1]//2),text,font=ImageFont.load_default(size=28),
                               anchor="mm",fill="white")
    value, detail = read_detail(image,resource=kind)
    assert detail
    assert value == expected


def test_only_explicit_resource_with_multiple_lines():
    def word(text,line):
        return {"conf":"98","text":text,"line_num":line}
    both = [word("Life: 200/400",1),word("Energy Shield: 95/95",2)]
    assert interpret(both,None,"life")[0] == 50
    assert interpret([word("200/400",1),both[1]],None,"life")[0] is None
    assert interpret([both[0],word("Life: 20/20",2)],None,"life")[0] is None


@pytest.mark.parametrize("kind", ["life","mana"])
@pytest.mark.parametrize("fraction", [.12,.33,.55,.79,.97])
def test_orb_range_and_reference(kind,fraction):
    im = Image.new("RGB",(160,160),"#252528")
    ImageDraw.Draw(im).rectangle((0,round(160*(1-fraction)),160,160),
                                 fill="#ac2231" if kind=="life" else "#264fa3")
    assert raw_level(im,kind) == pytest.approx(fraction,abs=.065)
    assert reference("known",.49,.03,1,50) == pytest.approx((.03,.95))
    assert reference("empty",.05,0,.96)==(.05,.96)
    assert reference("full",.984,0,1)==(0,.984)
    with pytest.raises(ValueError):
        reference("full",.02,.1,1)


def test_comparison_uses_both_methods_without_mutating_settings():
    image = Image.new("RGB",(300,100),"#222222")
    ImageDraw.Draw(image).text((10,8),"30/100",font=ImageFont.load_default(size=29),fill="white")
    ImageDraw.Draw(image).rectangle((200,52,300,100),fill="#af2431")
    settings = replace(Settings(), life=Reader("orb",None,Region(0,0,.5,1),Region(.67,0,.33,1)))
    result = compare(image,settings)
    assert len(result)==4 and settings.life.method=="orb"
    assert result["life","ocr"][0].percent==30
    assert result["life","orb"][0].percent==pytest.approx(48,abs=5)
    assert set(compare(image,settings,("life","orb")))=={("life","orb")}


def test_old_settings_preserve_calibration_and_desktop_when_migrated():
    region = Region(.01,.8,.13,.2)
    old = asdict(replace(Settings(),life=Reader("orb",None,None,region,.03,.984)))
    del old["desktop"]["include_in_captures"]
    restored = parse(old)
    assert restored.life.orb_region==region and restored.life.full==.984
    assert not restored.desktop.include_in_captures


def test_footer_state_and_sync(app,tmp_path,monkeypatch):
    main = MainWindow(True,tmp_path/"simulation.json")
    try:
        main.desktop.toggle_panel()
        panel = main.desktop.panel
        panel.form.slots[0][-1].setValue(2.5)
        assert panel.form.dirty() and panel.pending.text()
        monkeypatch.setattr(QMessageBox,"question",lambda *_:QMessageBox.StandardButton.Cancel)
        main.desktop.close_panel()
        assert main.desktop.panel_open
        panel.apply()
        assert not panel.form.dirty()
        assert load(main.path)[0].slots[0].interval==2.5
        updated = replace(main.settings, desktop=replace(main.settings.desktop,include_in_captures=True))
        main.apply_settings(updated)
        assert panel.form.desktop["include_in_captures"].isChecked()
        assert panel.scroll.widget() is panel.form
    finally:
        main.shutdown()


def test_open_simulator_separates_files_and_event_stream(app,tmp_path,monkeypatch):
    class FakeRuntime:
        dashboard = runtime.Dashboard(runtime.State(runtime.Status.OFF,False,(None,)*5))
        def __init__(self,*_): self.requests=[]
        def request(self,*args): self.requests.append(args)
        def close(self): pass
    monkeypatch.setattr("gui.main_window.Runtime",FakeRuntime)
    main = MainWindow(False,tmp_path/"real.json")
    try:
        main.open_simulator()
        child = main.simulator_window
        assert child.runtime is None and child.path!=main.path
        child.toggle()
        child.toggle()
        assert "Ranura 3" in child.events.toPlainText() and "INACTIVO" in child.events.toPlainText()
        child.apply_settings(child.settings)
        assert child.path.is_file() and not main.path.exists()
        child.clear_log()
        assert not child.events.toPlainText() and not child.log.toPlainText()
    finally:
        main.shutdown()


@pytest.mark.parametrize("exclusive",[True,False])
def test_monitor_blocks_all_dispatch_and_collects_disabled_resources(monkeypatch, exclusive):
    target = Target(7,23,(0,0,200,200))
    class Window:
        user=None
        def refresh(self,_): return target
        def search(self): return target
        def is_foreground(self,_): return True
    class Hotkeys(runtime.PassiveKeys):
        presses=0
        def poll(self):
            count,self.presses=self.presses,0
            return count,0
    keys=Hotkeys()
    dispatch=[]
    readers=[]
    class Sink:
        def send(self,*args):
            dispatch.append(args)
            return True
    def keyboard(_):
        assert not exclusive
        return Sink()
    def sample(window,target,requested,*args,**kwargs):
        readers.extend(requested)
        return Sample(30,60,detail="OCR")
    monkeypatch.setattr(runtime,"WindowDetector",lambda _:Window())
    monkeypatch.setattr(runtime,"GlobalHotkey",lambda _:keys)
    monkeypatch.setattr(runtime,"TargetKeyboard",keyboard)
    monkeypatch.setattr(runtime,"self_test",lambda _:"")
    monkeypatch.setattr(runtime,"sample_window",sample)
    settings=Settings()
    worker=runtime.Runtime(replace(settings,slots=tuple(replace(s,enabled=s.kind=="utility") for s in settings.slots)),exclusive)
    try:
        worker.request("monitor",True)
        end=monotonic()+2
        while not worker.dashboard.sample and monotonic()<end: sleep(.01)
        assert set(readers)=={"life","mana"}
        assert worker.dashboard.sample.life==30 and worker.dashboard.state.status is runtime.Status.MONITOR
        keys.presses=1
        worker.request("toggle")
        sleep(.12)
        assert not dispatch and not worker.dashboard.state.running
        worker.request("monitor",False)
        sleep(.12)
        assert worker.dashboard.state.status is runtime.Status.OFF and not dispatch
    finally:
        worker.close()
    assert not worker.thread.is_alive()

