from zipfile import ZipFile

from tools.release import compression_zip


def test_source_and_portable_zips_filter_development_files(tmp_path):
    source = tmp_path / "carpeta á"
    source.mkdir()
    (source / "app.py").write_text("version = '1.1.0'\n", encoding="utf-8")
    (source / "config ñ.json").write_text("{}", encoding="utf-8")
    (source / "__pycache__").mkdir()
    (source / "__pycache__" / "app.pyc").write_bytes(b"no")
    (source / "release").mkdir()
    (source / "release" / "FlaskManager-Setup.exe").write_bytes(b"no")
    target = tmp_path / "FlaskManager-Source.zip"
    compression_zip(source, target, "FlaskManager", source_only=True)

    with ZipFile(target) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {"FlaskManager/app.py", "FlaskManager/config ñ.json"}

    (source / "portable.flag").touch()
    portable = tmp_path / "FlaskManager-Portable.zip"
    compression_zip(source, portable, "FlaskManager")
    with ZipFile(portable) as archive:
        assert archive.testzip() is None and "FlaskManager/portable.flag" in archive.namelist()
