"""Pages photographed or scanned sideways or upside down."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .ocr_engine import TextRegion, read_lines_both_ways

LINES_TO_TRY = 4


def _box(region: TextRegion) -> tuple[int, int, int, int]:
    xs, ys = [p[0] for p in region.bbox], [p[1] for p in region.bbox]
    return min(xs), min(ys), max(xs), max(ys)


def is_sideways(regions: list[TextRegion], at_least: int = 3) -> bool:
    """True when most words and lines run up or down the page."""
    boxes = [_box(region) for region in regions if len(region.text.strip()) >= 4]
    tall = sum(bottom - top > right - left for left, top, right, bottom in boxes)
    return len(boxes) >= at_least and tall > len(boxes) / 2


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


def quarter_turns(image: np.ndarray, regions: list[TextRegion]) -> int:
    """Counterclockwise quarter turns that put a page upright which could not be read, 0 if it is.

    Reading the page again costs as much as the first time, so a few of its longest lines decide.
    """
    def length(region: TextRegion) -> int:
        left, top, right, bottom = _box(region)
        return max(right - left, bottom - top)

    longest = sorted(regions, key=length, reverse=True)[:LINES_TO_TRY]
    scores = read_lines_both_ways(image, [region.bbox for region in longest])
    upside_down = sum(turned - as_it_lies for as_it_lies, turned in scores) > 0
    if is_sideways(regions):
        return 3 if upside_down else 1    # The recogniser turns tall boxes counterclockwise before it reads them.
    return 2 if upside_down else 0
