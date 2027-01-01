"""Pages photographed or scanned sideways or upside down."""
from __future__ import annotations

from dataclasses import replace

from .ocr_engine import TextRegion


def _box(region: TextRegion) -> tuple[int, int, int, int]:
    xs, ys = [p[0] for p in region.bbox], [p[1] for p in region.bbox]
    return min(xs), min(ys), max(xs), max(ys)


def is_sideways(regions: list[TextRegion]) -> bool:
    """True when most words and lines run up or down the page."""
    boxes = [_box(region) for region in regions if len(region.text.strip()) >= 4]
    tall = sum(bottom - top > right - left for left, top, right, bottom in boxes)
    return len(boxes) >= 3 and tall > len(boxes) / 2


def turn_boxes_upright(regions: list[TextRegion]) -> list[TextRegion]:
    """Boxes of a sideways page as if it had been turned a quarter, so that its text runs to the right.

    The recogniser turns tall boxes counterclockwise before it reads them, so their text
    runs down the page. Only a code line search turns the page the other way: its boxes
    then start at the bottom, with the first edge in reading direction.
    """
    width = max(_box(region)[2] for region in regions)
    height = max(_box(region)[3] for region in regions)
    upward = sum(region.bbox[1][1] - region.bbox[0][1] < -2 * abs(region.bbox[1][0] - region.bbox[0][0])
                 for region in regions)
    turned = []
    for region in regions:
        corners = [[height - y, x] if upward > len(regions) / 2 else [y, width - x] for x, y in region.bbox]
        first = min(range(len(corners)), key=lambda index: sum(corners[index]))
        turned.append(replace(region, bbox=corners[first:] + corners[:first]))
    return turned


def quarter_turns(regions: list[TextRegion]) -> tuple[int, ...]:
    """Counterclockwise quarter turns worth trying on a page that could not be read."""
    if not regions:
        return ()
    return (1, 3) if is_sideways(regions) else (2,)
