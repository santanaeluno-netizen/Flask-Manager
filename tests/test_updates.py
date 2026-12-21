"""Release-selection, archive, transactional update and UI tests. No network or game."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request
from zipfile import ZipFile, ZipInfo

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtTest import QTest

from core import updates as u, upgrade as x
from config.version import VERSION
from gui.main_window import MainWindow

NEXT = f"{u.parts(VERSION)[0]+1}.0.0"


class Response(BytesIO):
    status = 200
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length":str(len(data))}


def mock_release(data=b'zip-test'):
    return u.Release(NEXT, len(data), 'sha256:'+sha256(data).hexdigest())


def metadata(info):
    return dict(tag_name='v'+info.version, draft=False, prerelease=False,
                assets=[dict(name=info.asset, browser_download_url=info.url, state='uploaded',
                             size=info.size, digest=info.digest)])


def test_real_endpoint_and_version_sort():
    response = metadata(mock_release())
    seen=[]
    def api(url):
        seen.append(url)
        return Response(json.dumps(response).encode())
    assert u.check(opener=api)==mock_release()
    assert seen==['https://api.github.com/repos/santanaeluno-netizen/Flask-Manager/releases/latest']
    assert u.parts('1.10.0') > u.parts('1.9.999')
    for v in (VERSION,'1.0.0'):
        response['tag_name']='v'+v
        assert u.check(opener=api) is None


@pytest.mark.parametrize('changes', [
    {'tag_name':'v0.00.1'}, {'tag_name': 'v2.0.0-rc1'}, {'tag_name':'v9.9/9'},
    {'tag_name':None}, {'draft':True}, {'prerelease':True}, {'assets':[]},
    {'assets': None}, {'tag_name': '9.0.0'}])
def test_bad_releases(changes):
    with pytest.raises(u.UpdateError):
        u.read_release(metadata(mock_release())|changes)


@pytest.mark.parametrize('key,value', [
    ('state','waiting'), ('name','FlaskManager-Source.zip'), ('digest',None),
    ('size',True), ('size',0), ('size',u.MAX_ZIP+1), ('digest','md5:'+'a'*32),
    ('browser_download_url','https://github.com/otro/Flask-Manager/releases/latest')])
def test_bad_assets(key,value):
    info=metadata(mock_release())
    info['assets'][0][key]=value
    with pytest.raises(u.UpdateError):
        u.read_release(info)


def test_bad_metadata_and_duplicate_asset():
    info=metadata(mock_release())
    info['assets']*=2
    with pytest.raises(u.UpdateError): u.read_release(info)
    for body in (b'x',b'x'*(u.MAX_JSON+1), b'[]'):
        with pytest.raises(u.UpdateError): u.check(opener=lambda _:Response(body))


@pytest.mark.parametrize('code', [403,404,429,503])
def test_http_errors_are_never_up_to_date(monkeypatch,code):
    def fail(*a,**k):
        raise HTTPError(u.LATEST,code,'error',{},None)
    monkeypatch.setattr(u,'build_opener',lambda *_:SimpleNamespace(open=fail))
    with pytest.raises(u.UpdateError): u.check()


def test_cdn_rules():
    redirect=u.ReleaseRedirect()
    def to(url,src=mock_release().url):
        return redirect.redirect_request(Request(src),None,302,'move',{},url)
    good='https://release-assets.githubusercontent.com/asset?q=test'
    assert to(good).full_url==good
    for url in ('https://example.org/file',good.replace('https:', 'http:'),
                good.replace('.com/', '.com.example.org/'),good.replace('https://','https://user@')):
        with pytest.raises(u.UpdateError): to(url)
    with pytest.raises(u.UpdateError): to(good,u.LATEST)
    with pytest.raises(u.UpdateError): to(good,good)


def pe_fixture():
    data=bytearray(110)
    data[:2]=b'MZ'
    data[60]=64
    data[64:70]=b'PE\0\0\x64\x86'
    return bytes(data)


def fixture(extra=None):
    f=BytesIO()
    ocr={'tesseract.exe':pe_fixture(),'tessdata/eng.traineddata':b'model','tessdata/configs/tsv':b'tsv'}
    manifest={'architecture':'amd64','files':{k:sha256(v).hexdigest() for k,v in ocr.items()}}
    with ZipFile(f,'w') as z:
        for n,b in {u.EXE:pe_fixture(),'portable.flag':b'', 'version.txt':NEXT.encode(),
                    'Calibración.txt':b'cal','Guía de usuario.txt':b'guide',
                    '_internal/python312.dll':pe_fixture(),
                    '_internal/config/profiles/poe1.json':b'{}','_internal/config/profiles/poe2.json':b'{}',
                    '_internal/ocr/manifest.json':json.dumps(manifest).encode(),
                    **{'_internal/ocr/'+k:v for k,v in ocr.items()}}.items():
            z.writestr('FlaskManager/'+n,b)
        if extra:
            # On Windows writestr normalizes backslashes to '/'. Keep a raw
            # invalid path in both ZIP headers on every test platform.
            z.writestr(extra.replace('\\', '~') if isinstance(extra, str) else extra,b'bad')
    data = f.getvalue()
    if isinstance(extra, str) and '\\' in extra:
        data = data.replace(extra.replace('\\', '~').encode(), extra.encode())
        with ZipFile(BytesIO(data)) as z:
            assert z.infolist()[-1].orig_filename == extra
    return data


@pytest.mark.parametrize('bad', ['../escape','FlaskManager/../outside','FlaskManager/_internal/../escape',
               'FlaskManager/data/settings.json','FlaskManager/_internal/COM1.txt',
               'FlaskManager/_internal/NUL','FlaskManager/_internal/a:stream','FlaskManager/_internal/A.',
               'FlaskManager/_internal/A\\B','FlaskManager/_internal/PYTHON312.DLL','/tmp/bad'])
def test_no_escape_or_overwriting_data(tmp_path,bad):
    with pytest.raises(u.UpdateError):
        u.prepare(mock_release(fixture(bad)),tmp_path,Event(),lambda _:None,lambda url:Response(fixture(bad)))
    assert not list(tmp_path.iterdir())


def test_no_links(tmp_path):
    info=ZipInfo('FlaskManager/_internal/link')
    info.external_attr=0o120777 << 16
    with ZipFile(BytesIO(fixture(info))) as z:
        with pytest.raises(u.UpdateError): u.members(z)


@pytest.mark.parametrize('modified',[b'',b'bad-test',b'wronglength'])
def test_wrong_size_or_hash_preserves_original(tmp_path,modified):
    src=tmp_path/u.EXE
    src.write_bytes(b'good')
    with pytest.raises(u.UpdateError):
        u.prepare(mock_release(),tmp_path,Event(),lambda _:None,lambda url:Response(modified))
    assert list(tmp_path.iterdir())==[src] and src.read_bytes()==b'good'


def test_cancel(tmp_path):
    b=fixture()
    stop=Event()
    with pytest.raises(u.Cancelled):
        u.prepare(mock_release(b),tmp_path,stop,lambda _:stop.set(),lambda _:Response(b))
    assert not list(tmp_path.iterdir())


def stage(root,portable=True):
    if portable:
        (root/'portable.flag').touch()
    for name in (u.EXE,'Guía de usuario.txt','Calibración.txt'):
        (root/name).write_text('old')
    (root/'_internal').mkdir()
    (root/'_internal'/'previous.dll').write_text('old')
    (root/'notes.txt').write_bytes(b'notes')
    (root/'data').mkdir()
    for name in ['settings.json','settings-poe2.json','simulator.json','simulator-poe2.json','juego.ini']:
        (root/'data'/name).write_bytes(b'private')
    payload=fixture()
    progress=[]
    path=u.prepare(mock_release(payload),root,Event(),progress.append,lambda _:Response(payload))
    assert progress==sorted(progress) and progress[-1]==100
    return path


@pytest.mark.parametrize('portable',[True,False])
@pytest.mark.parametrize('failure',['ok','swap','start'])
def test_transaction(tmp_path,monkeypatch,failure,portable):
    work=stage(tmp_path,portable)
    original_move=x.move
    def move(a,b):
        if failure=='swap' and a==work/'FlaskManager'/u.EXE:
            raise PermissionError('mocked lock')
        original_move(a,b)
    monkeypatch.setattr(x,'move',move)
    def start():
        if failure=='start': raise u.UpdateError('mocked crash')
    if failure=='ok':
        x.replace_files(tmp_path,work,start)
        assert (tmp_path/u.EXE).read_bytes()==pe_fixture()
        assert (work/'previous'/u.EXE).read_bytes()==b'old'
        assert (tmp_path/'version.txt').read_text()==NEXT
    else:
        with pytest.raises((PermissionError,u.UpdateError)):
            x.replace_files(tmp_path,work,start)
        assert not (tmp_path/'version.txt').exists()
        assert (tmp_path/u.EXE).read_bytes()==b'old'
        assert (tmp_path/'_internal'/'previous.dll').read_bytes()==b'old'
    assert (tmp_path/'portable.flag').exists()==portable
    assert (tmp_path/'notes.txt').read_bytes()==b'notes'
    assert len(list((tmp_path/'data').iterdir()))==5
    assert all(p.read_bytes()==b'private' for p in (tmp_path/'data').iterdir())


def test_startup_receipt_is_process_and_version_specific(tmp_path):
    class Child:
        pid=10
        ended=False
        def poll(self):return None
        def terminate(self):self.ended=True
        def wait(self,timeout):pass
    proc=Child()
    (tmp_path/'ready').write_text('10 '+VERSION)
    x.wait_ready(proc,tmp_path)
    assert not proc.ended
    (tmp_path/'ready').write_text('11 '+VERSION)
    with pytest.raises(u.UpdateError):x.wait_ready(proc,tmp_path,timeout=.05)
    assert proc.ended


@pytest.mark.parametrize('profile', ['poe1','poe2'])
def test_button_notifications_consent_and_error(tmp_path,profile,monkeypatch):
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    app=QApplication.instance() or QApplication([])
    w=MainWindow(True,tmp_path/'prefs.json',profile=profile)
    w.show()
    panel=w.updates
    events=[]
    monkeypatch.setattr(QMessageBox,'question',lambda *_:events.append('ask') or QMessageBox.StandardButton.No)
    monkeypatch.setattr(QMessageBox,'information',lambda *_:events.append('info'))
    monkeypatch.setattr(QMessageBox,'warning',lambda *_:events.append('warning'))
    monkeypatch.setattr(panel,'installable',lambda:True)
    def finish():
        for _ in range(100):
            QTest.qWait(15)
            if not panel.future:break
        assert panel.future is None and panel.button.isEnabled()
    try:
        monkeypatch.setattr(u,'check',lambda:mock_release())
        panel.lookup()
        finish()
        assert 'disponible' in panel.note.text() and not events
        panel.button.click()
        finish()
        assert events==['ask'] and not w.path.exists()
        monkeypatch.setattr(u,'check',lambda:None)
        panel.button.click()
        finish()
        assert events[-1]=='info' and panel.note.text()=='Al día'
        def failure(): raise u.UpdateError('Sin red')
        monkeypatch.setattr(u,'check',failure)
        panel.button.click()
        finish()
        assert events[-1]=='warning' and panel.button.text()=='Actualizar'
        assert not w.path.exists()
    finally:
        w.shutdown()
        w.close()
        app.processEvents()
