"""Public, read-only GitHub releases. All I/O runs outside Qt's event loop."""
from dataclasses import dataclass
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re
import shutil
import stat
import tempfile
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile

from config.version import VERSION
from vision.ocr_runtime import amd64_pe, validate_files

REPO = "santanaeluno-netizen/Flask-Manager"
HOME = f"https://github.com/{REPO}"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
MAX_ZIP = 256 * 1024**2
MAX_FILES = 5000
MAX_EXPANDED = 850 * 1024**2
MAX_JSON = 512 * 1024
EXE = "FlaskManager.exe"
FILES = ("_internal", "Calibración.txt", "Guía de usuario.txt", "version.txt", EXE)
VERSION_RE = re.compile(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", re.ASCII)


class UpdateError(Exception):
    """Short, safe messages for the update dialog."""


class Cancelled(UpdateError):
    pass


def parts(value):
    if not isinstance(value, str) or not VERSION_RE.fullmatch(value):
        raise UpdateError("La versión publicada tiene un formato desconocido.")
    return tuple(map(int, value.split(".")))


@dataclass(frozen=True)
class Release:
    version: str
    size: int
    digest: str

    @property
    def asset(self):
        return f"FlaskManager-{self.version}-Portable.zip"

    @property
    def url(self):
        return f"{HOME}/releases/download/v{self.version}/{self.asset}"

    def validate(self, current=VERSION):
        if (parts(self.version) <= parts(current) or type(self.size) is not int
                or not 0 < self.size <= MAX_ZIP or not isinstance(self.digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", self.digest)):
            raise UpdateError("GitHub no proporcionó una versión nueva verificable.")


def read_release(data, current=VERSION):
    if (not isinstance(data, dict) or data.get("draft") is not False
            or data.get("prerelease") is not False or not isinstance(data.get("tag_name"), str)
            or not data["tag_name"].startswith("v")):
        raise UpdateError("No se pudo identificar la publicación estable.")
    version = data["tag_name"][1:]
    if parts(version) <= parts(current):
        return None
    assets = data.get("assets")
    expected = f"FlaskManager-{version}-Portable.zip"
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == expected] if isinstance(assets, list) else []
    if len(matches) != 1:
        raise UpdateError("La publicación aún no tiene un único paquete de Windows x64.")
    asset = matches[0]
    release = Release(version, asset.get("size"), asset.get("digest"))
    release.validate(current)
    if asset.get("state") != "uploaded" or asset.get("browser_download_url") != release.url:
        raise UpdateError("El archivo publicado no corresponde al repositorio de Flask Manager.")
    return release


class ReleaseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if (not req.full_url.startswith(HOME + "/releases/download/")
                or dest.scheme != "https" or dest.netloc != "release-assets.githubusercontent.com"
                or dest.fragment or "\\" in newurl):
            raise UpdateError("Se rechazó una redirección fuera del canal de Flask Manager.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_github(url):
    accept = "application/vnd.github+json" if url == LATEST else "application/octet-stream"
    req = Request(url, headers={"Accept": accept, "Accept-Encoding": "identity",
                                "User-Agent": f"ExileForge-FlaskManager/{VERSION}"})
    try:
        return build_opener(ReleaseRedirect()).open(req, timeout=18)
    except HTTPError as e:
        e.close()
        if e.code in (403, 429):
            raise UpdateError("GitHub limitó la consulta. Vuelve a intentarlo más tarde.") from e
        if e.code == 404:
            raise UpdateError("La publicación estable aún no está disponible en GitHub.") from e
        raise UpdateError(f"GitHub no pudo atender la solicitud (HTTP {e.code}).") from e
    except (HTTPException, OSError) as e:
        raise UpdateError("No se pudo conectar con GitHub. Comprueba tu conexión.") from e


def check(current=VERSION, opener=open_github):
    try:
        with opener(LATEST) as response:
            data = response.read(MAX_JSON + 1)
            if response.status != 200 or len(data) > MAX_JSON:
                raise UpdateError("Respuesta inesperada de GitHub.")
        return read_release(json.loads(data), current)
    except (ValueError, RecursionError, HTTPException, OSError) as e:
        raise UpdateError("No se pudo leer la publicación de GitHub. Vuelve a intentarlo.") from e


def poll(cancel):
    if cancel.is_set():
        raise Cancelled("Actualización cancelada.")


def download(release, archive, cancel, progress, opener=open_github):
    release.validate()
    digest = hashlib.sha256()
    size = 0
    deadline = monotonic() + 600
    poll(cancel)
    with opener(release.url) as response, archive.open("xb") as out:
        reported = response.headers.get("Content-Length")
        if response.status != 200 or (reported and reported != str(release.size)):
            raise UpdateError("El tamaño de descarga difiere del publicado.")
        while True:
            poll(cancel)
            if monotonic() > deadline:
                raise UpdateError("La descarga tardó demasiado. Vuelve a intentarlo.")
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > release.size:
                raise UpdateError("Se superó el tamaño del paquete.")
            out.write(chunk)
            digest.update(chunk)
            progress(int(76 * size / release.size))
    if size != release.size or 'sha256:' + digest.hexdigest() != release.digest:
        raise UpdateError("El paquete no coincide con el tamaño o el SHA-256 publicado en GitHub.")


def members(z):
    files = {}
    seen = set()
    size = 0
    for entry in z.infolist():
        raw = entry.orig_filename
        bits = raw.split("/")
        key = raw.casefold()
        size += entry.file_size
        mode = stat.S_IFMT(entry.external_attr >> 16)
        if (len(files) >= MAX_FILES or size > MAX_EXPANDED or entry.flag_bits & 1
                or mode not in (0, stat.S_IFREG) or entry.external_attr & 0x400
                or key in seen or len(bits) < 2 or bits[0] != "FlaskManager"
                or not ((len(bits) == 2 and bits[1] in (*FILES[1:], "portable.flag"))
                        or (len(bits) > 2 and bits[1] == "_internal"))
                or any(not s or s.endswith((" ", ".")) or re.search(r'[\x00-\x1f<>:"\\|?*]', s)
                       or re.fullmatch(r'(?i:CON|NUL|AUX|PRN|COM[0-9¹²³]|LPT[0-9¹²³])', s.split(".")[0].strip())
                       for s in bits)):
            raise UpdateError("El ZIP contiene una ruta, un tipo de archivo o un tamaño no permitido.")
        files[Path(*bits[1:])] = entry
        seen.add(key)
    required = [*FILES[1:], "portable.flag", "_internal/python312.dll", "_internal/ocr/manifest.json",
                "_internal/config/profiles/poe1.json", "_internal/config/profiles/poe2.json"]
    if not all(Path(path) in files for path in required) or files[Path("portable.flag")].file_size:
        raise UpdateError("El paquete de Windows está incompleto.")
    return files, size


def unpack(archive, target, version, cancel, progress):
    with ZipFile(archive) as z:
        files, size = members(z)
        if shutil.disk_usage(target.parent).free < size * 2 + (64 << 20):
            raise UpdateError("Espacio insuficiente para instalar y poder volver a la versión anterior.")
        target.mkdir()
        for i, (relative, entry) in enumerate(files.items()):
            poll(cancel)
            path = target / relative
            path.parent.mkdir(exist_ok=True, parents=True)
            with z.open(entry) as source, path.open("xb") as dest:
                while chunk := source.read(512 * 1024):
                    poll(cancel)
                    dest.write(chunk)
            progress(77 + (i + 1) * 20 // len(files))
    if (not amd64_pe(target / EXE) or (target / 'version.txt').stat().st_size > 40
            or (target / 'version.txt').read_text(encoding='ascii').strip() != version):
        raise UpdateError("La versión o la arquitectura interna no coincide con la publicación.")
    validate_files(target / "_internal" / "ocr")


def prepare(release, directory, cancel, progress, opener=open_github):
    """Use the same volume for atomic renames. Keep data/ and portable.flag out of the swap."""
    poll(cancel)
    if shutil.disk_usage(directory).free < release.size + (64 << 20):
        raise UpdateError("No hay suficiente espacio en la unidad de Flask Manager.")
    working = Path(tempfile.mkdtemp(prefix=".fm-update-", dir=directory))
    try:
        archive = working / "release.zip"
        download(release, archive, cancel, progress, opener)
        source = working / "FlaskManager"
        unpack(archive, source, release.version, cancel, progress)
        archive.unlink()
        poll(cancel)
        # The independent process needs its own DLLs while replacing the live files.
        shutil.copytree(source, working / "runner")
        poll(cancel)
        progress(100)
        return working
    except Exception as e:
        shutil.rmtree(working, ignore_errors=True)
        if isinstance(e, UpdateError):
            raise
        if isinstance(e, (BadZipFile, UnicodeError, ValueError, KeyError, EOFError)):
            raise UpdateError("El ZIP o los componentes de OCR no superaron la verificación.") from e
        if isinstance(e, (HTTPException, TimeoutError)):
            raise UpdateError("Se interrumpió la descarga. Inténtalo de nuevo.") from e
        raise UpdateError("No se pudo preparar el paquete. Revisa la conexión, el espacio y los permisos.") from e
