"""Bounded PDF page loading and native text geometry in rendered-page coordinates.

PDFium is not thread-safe. Every PDF operation, including object disposal, runs
under the same process-wide lock. Native text is extraction evidence, not a
claim that a PDF is authentic or that its hidden text matches its visible ink.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
from pathlib import Path
import threading
import math

import cv2
import numpy as np

from .ocr_engine import TextRegion

PDF_LOCK = threading.RLock()
MAX_PAGES = 10
MAX_PAGE_PIXELS = 20_000_000
MAX_DOCUMENT_PIXELS = 40_000_000
MAX_TEXT_CHARS = 100_000
PDF_WIDTH = 1600


@dataclass
class InputPage:
    image: np.ndarray
    regions: list[TextRegion]
    number: int
    total: int


def input_bytes(source: str | bytes | Path) -> bytes:
    return Path(source).read_bytes() if isinstance(source, (str, Path)) else source


def pdf_pages(data: bytes, *, first_only: bool = False) -> list[InputPage]:
    from .preprocessor import ImageQualityError
    import pypdfium2 as pdfium

    with PDF_LOCK:
        try:
            doc = pdfium.PdfDocument(data)
        except pdfium.PdfiumError as exc:
            raise ImageQualityError('INVALID_PDF') from exc
        try:
            total = len(doc)
            if not total:
                raise ImageQualityError('PDF_HAS_NO_PAGES')
            if total > MAX_PAGES and not first_only:
                raise ImageQualityError('TOO_MANY_PAGES')
            output = []
            total_pixels = 0
            for index in range(1 if first_only else total):
                page = doc[index]
                textpage = bitmap = None
                try:
                    width, height = page.get_size()
                    if width <= 0 or height <= 0:
                        raise ImageQualityError('INVALID_PDF_PAGE_SIZE')
                    scale = PDF_WIDTH / width
                    pixels = math.ceil(width * scale) * math.ceil(height * scale)
                    if pixels > MAX_PAGE_PIXELS:
                        raise ImageQualityError('PDF_PAGE_TOO_LARGE')
                    total_pixels += pixels
                    if total_pixels > MAX_DOCUMENT_PIXELS:
                        raise ImageQualityError('PDF_DOCUMENT_TOO_LARGE')
                    bitmap = page.render(scale=scale)
                    image = cv2.cvtColor(np.array(bitmap.to_pil().convert('RGB')), cv2.COLOR_RGB2BGR)
                    textpage = page.get_textpage()
                    regions = _native_regions(textpage, bitmap.get_posconv(page), image.shape[1], image.shape[0])


                    if page.get_rotation():
                        regions = []
                    output.append(InputPage(image, regions, index + 1, total))
                finally:
                    if textpage is not None:
                        textpage.close()
                    if bitmap is not None:
                        bitmap.close()
                    page.close()
            return output
        except pdfium.PdfiumError as exc:
            raise ImageQualityError('INVALID_PDF') from exc
        finally:
            doc.close()


def _native_chars(textpage, count: int) -> list[str]:
    """Return textpage.get_text_range(index, 1) for every index, read in bulk.

    Characters PDFium leaves out of its text have no text index and read as ''.
    """
    import pypdfium2.raw as pdfium_c

    handle, text_index = textpage.raw, pdfium_c.FPDFText_GetTextIndexFromCharIndex
    positions = [text_index(handle, index) for index in range(count)]
    present = [index for index, position in enumerate(positions) if position >= 0]
    if not present:
        return [''] * count
    first, last = present[0], present[-1]
    start = positions[first]
    text = textpage.get_text_range(first, last - first + 1)
    if len(text) == positions[last] - start + 1:
        return [text[position - start] if position >= 0 else '' for position in positions]
    # PDFium drops characters outside the BMP and lone surrogates do not decode,
    # so the bulk text no longer lines up with its indices. Read one at a time.
    return [textpage.get_text_range(index, 1) for index in range(count)]


def _native_regions(textpage, converter, width: int, height: int) -> list[TextRegion]:
    from .preprocessor import ImageQualityError
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c

    count = textpage.count_chars()
    if count > MAX_TEXT_CHARS:
        raise ImageQualityError('PDF_TEXT_TOO_LARGE')
    regions, chars, boxes = [], [], []
    line_top = line_bottom = None
    # The pypdfium2 wrappers allocate their out-parameters on every call, which
    # dominates dense pages, so the per-character calls share these instead.
    textpage_raw, page_raw, pos_args = textpage.raw, converter.page.raw, converter.pos_args
    left, bottom, right, top = (ctypes.c_double() for _ in range(4))
    left_ref, bottom_ref, right_ref, top_ref = map(ctypes.byref, (left, bottom, right, top))
    device_x, device_y = ctypes.c_int(), ctypes.c_int()
    x_ref, y_ref = ctypes.byref(device_x), ctypes.byref(device_y)

    def to_bitmap(x, y):
        if not pdfium_c.FPDF_PageToDevice(page_raw, *pos_args, x, y, x_ref, y_ref):
            raise pdfium.PdfiumError('Failed to translate to bitmap coordinates.')
        return device_x.value, device_y.value

    def flush():
        nonlocal line_top, line_bottom
        text = ''.join(chars).strip()
        if text and boxes:
            x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
            x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
            regions.append(TextRegion(text, [[x0,y0],[x1,y0],[x1,y1],[x0,y1]], 1.0))
        chars.clear()
        boxes.clear()
        line_top = line_bottom = None

    for index, char in enumerate(_native_chars(textpage, count)):
        if not char or char in '\r\n':
            flush()
            continue
        if char.isspace():
            chars.append(' ')
            continue
        if not pdfium_c.FPDFText_GetCharBox(textpage_raw, index, left_ref, right_ref, bottom_ref, top_ref):
            raise pdfium.PdfiumError('Failed to get charbox.')
        # Page rotation is a multiple of 90 degrees, so each bitmap axis depends
        # on one page axis only and two opposite corners bound the box.
        xa, ya = to_bitmap(left.value, bottom.value)
        xb, yb = to_bitmap(right.value, top.value)
        box = [max(0, min(xa, xb)), max(0, min(ya, yb)),
               min(width, max(xa, xb)), min(height, max(ya, yb))]
        if box[0] >= box[2] or box[1] >= box[3]:
            continue
        if boxes and (box[1] > line_bottom+3 or box[3] < line_top-3 or box[0] < boxes[-1][0]-5):
            flush()
        chars.append(char)
        boxes.append(box)
        line_top = min(line_top, box[1]) if line_top is not None else box[1]
        line_bottom = max(line_bottom, box[3]) if line_bottom is not None else box[3]
    flush()
    return regions
