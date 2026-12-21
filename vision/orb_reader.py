from functools import lru_cache


@lru_cache(maxsize=1)
def _geometry():
    import numpy as np

    mask = np.zeros((64, 72), dtype=bool)
    for row, y in enumerate(range(4, 68)):
        normalized_y = (y + 0.5 - 36) / 36
        half_width = 0.82 * 36 * (1 - normalized_y ** 2) ** 0.5
        mask[row, round(36 - half_width):round(36 + half_width)] = True
    return mask, mask.sum(axis=1)


def raw_level(image, resource):
    """Busca la línea de llenado en el interior elíptico de la esfera."""
    if min(image.size) < 12:
        return None

    import cv2
    import numpy as np

    pixels = cv2.resize(np.asarray(image.convert("RGB")), (72, 72), interpolation=cv2.INTER_LINEAR)[4:68]
    r, g, b = np.moveaxis(pixels, -1, 0)
    mask, width = _geometry()
    if resource == "life":
        colored = (r > 45) & (r > 1.28 * np.maximum(g, b))
    else:
        colored = (b > 50) & (b > 1.26 * r) & (b > 1.04 * g)
    rows = (colored & mask).sum(axis=1) / width >= 0.42

    # Ajustar una frontera horizontal con área coloreada debajo.
    errors = (~rows).sum() + np.cumsum(np.r_[0, np.where(rows, 1, -1)])
    boundary = int(errors.argmin())
    if errors[boundary] / len(rows) > 0.19 or not rows.any():
        return None
    if boundary >= len(rows) - 2:
        darkness = ((pixels.max(axis=2) <= 67) & mask).sum(axis=1) / width
        if darkness.mean() < 0.65:
            return None
    return (len(rows) - boundary) / len(rows)


def calibrated(level, empty, full):
    if level is None:
        return None
    return max(0.0, min(100.0, 100 * (level - empty) / (full - empty)))
