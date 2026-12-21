from config.settings import Region


def relative(x1, y1, x2, y2, width, height):
    if width <= 0 or height <= 0:
        raise ValueError("Captura sin dimensiones válidas.")
    left, right = sorted(max(0, min(width, x)) for x in (x1, x2))
    top, bottom = sorted(max(0, min(height, y)) for y in (y1, y2))
    if right - left < 4 or bottom - top < 4:
        raise ValueError("Dibuja un rectángulo de al menos 4 × 4 píxeles.")
    return Region(left / width, top / height, (right - left) / width, (bottom - top) / height)


def crop(image, region):
    left, top, width, height = region.pixels(*image.size)
    return image.crop((left, top, left + width, top + height))
