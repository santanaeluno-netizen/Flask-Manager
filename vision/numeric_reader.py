import csv
import io
import re
import subprocess

from PIL import Image, ImageFilter, ImageOps

from vision.ocr_runtime import command, locate

NUMBER = r"(?:[0-9]{1,3}(?:[, .\u202f][0-9]{3})+|[0-9]{1,8})"
PAIR = re.compile(rf"({NUMBER})\s*/\s*({NUMBER})")
SINGLE = re.compile(NUMBER)
LABEL = re.compile(r"^(life|mana|vida|maná)\b\s*:?\s*", re.IGNORECASE)
RESOURCE = {"life": "life", "vida": "life", "mana": "mana", "maná": "mana"}


def parse_numbers(text, maximum=None):
    text = LABEL.sub("", text.strip())
    pair = PAIR.fullmatch(text)
    if pair:
        current, limit = (_integer(value) for value in pair.groups())
    elif maximum is not None and SINGLE.fullmatch(text):
        current, limit = _integer(text), maximum
    else:
        return None
    if 0 <= current <= limit <= 10_000_000 and limit > 0:
        return current * 100 / limit
    return None


def _integer(value):
    return int(re.sub(r"[^0-9]", "", value))


def prepare_text(image):
    import numpy as np
    gray = ImageOps.grayscale(image)
    pixels = np.asarray(gray)
    background = np.median(np.concatenate((pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1])))
    if background < 128:
        gray = ImageOps.invert(gray)
    # Recortar solamente el margen tonal. Mantener todas las líneas y etiquetas.
    gray = ImageOps.autocontrast(gray)
    ink = gray.point(lambda p: 255 if p < 105 else 0)
    bounds = ink.getbbox()
    if bounds:
        gray = gray.crop(bounds)
    scale = min(4., max(1., 48 / max(1, gray.height)))
    gray = gray.resize((round(gray.width*scale), round(gray.height*scale)), Image.Resampling.LANCZOS)
    return ImageOps.expand(gray.filter(ImageFilter.MedianFilter(3)), border=12, fill=255)


def interpret(words, maximum, resource):
    lines = {}
    for word in words:
        key = tuple(word.get(k) for k in ("block_num", "par_num", "line_num"))
        lines.setdefault(key, []).append(word)
    candidates = []
    for line in lines.values():
        text = " ".join(word["text"] for word in line).strip()
        label = LABEL.match(text)
        if len(lines) > 1 and not (label and resource and RESOURCE[label[1].lower()] == resource):
            continue
        if label and resource and RESOURCE[label[1].lower()] != resource:
            continue
        if any(float(word["conf"]) < 55 for word in line):
            return None, f"Confianza insuficiente · {text}"
        value = parse_numbers(text, maximum)
        if value is not None:
            candidates.append((value, text))
    if len(candidates) == 1:
        return candidates[0]
    return None, "Lectura ambigua, recurso incorrecto o valores inválidos."


def read(image, maximum=None, executable=None, cancel=None):
    value, detail = read_detail(image, maximum, executable, cancel)
    return value, detail if value is None else ""


def read_detail(image, maximum=None, executable=None, cancel=None, resource=None):
    executable = locate() if executable is None else executable
    if not executable:
        return None, "OCR interno no disponible. Consulta el diagnóstico."
    gray = prepare_text(image)
    payload = io.BytesIO()
    gray.save(payload, format="PNG")
    try:
        args, cwd, environment = command(executable)
        if cancel and cancel.is_set():
            return None, "Lectura OCR cancelada."
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              cwd=cwd, env=environment,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
            try:
                if cancel is None:
                    output, _ = process.communicate(input=payload.getvalue(), timeout=1.5)
                else:
                    output = _communicate(process, payload.getvalue(), cancel)
            except (subprocess.TimeoutExpired, InterruptedError):
                process.kill()
                process.communicate()
                return None, "La lectura OCR se canceló o agotó el tiempo."
            if process.returncode:
                return None, "Tesseract no pudo leer la región."
        words = [row for row in csv.DictReader(
            io.StringIO(output.decode("utf-8", errors="replace")), delimiter="\t"
        ) if row.get("level") == "5" and (row.get("text") or "").strip()]
        return interpret(words, maximum, resource)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
        return None, "Tesseract no pudo leer la región."
    return None, "Lectura OCR ambigua o inválida."


def _communicate(process, payload, cancel):
    from time import monotonic

    end = monotonic() + 1.5
    while not cancel.is_set() and monotonic() < end:
        try:
            return process.communicate(input=payload, timeout=0.075)[0]
        except subprocess.TimeoutExpired:
            payload = None
    raise InterruptedError
