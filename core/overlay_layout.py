from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    def intersects(self, other):
        return self.x < other.right and other.x < self.right and self.y < other.bottom and other.y < self.bottom

    def intersection(self, other):
        if not self.intersects(other):
            return None
        x, y = max(self.x, other.x), max(self.y, other.y)
        return Rect(x, y, min(self.right, other.right) - x, min(self.bottom, other.bottom) - y)


def anchor(area, width, height, x, y, blockers=()):
    if width > area.w or height > area.h:
        return None
    preferred = (area.x + round((area.w - width) * x), area.y + round((area.h - height) * y))
    xs, ys = {preferred[0], area.x, area.right - width}, {preferred[1], area.y, area.bottom - height}
    for item in blockers:
        xs.update((item.x - width, item.right))
        ys.update((item.y - height, item.bottom))
    candidates = (Rect(left, top, width, height) for left in xs for top in ys
                  if area.x <= left <= area.right - width and area.y <= top <= area.bottom - height)
    return min((r for r in candidates if not any(r.intersects(item) for item in blockers)),
               key=lambda r: ((r.x - preferred[0]) ** 2 + (r.y - preferred[1]) ** 2, r.y, r.x),
               default=None)


def capture_regions(settings, bounds):
    result = []
    for kind in ("life", "mana"):
        reader = getattr(settings, kind)
        use_text = reader.method != "orb"
        use_orb = reader.method != "ocr"
        for region in (reader.text_region if use_text else None, reader.orb_region if use_orb else None):
            if region:
                x, y, w, h = region.pixels(bounds.w, bounds.h)
                result.append(Rect(bounds.x + x - 3, bounds.y + y - 3, w + 6, h + 6))
    return result
