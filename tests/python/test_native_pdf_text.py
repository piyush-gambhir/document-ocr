"""The bulk PDF text reader must return exactly what per-character reads return."""
import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
import pytest

from core import document_input
from core.barcodes import _channel_mean
from core.document_input import pdf_pages
from core.ocr_engine import TextRegion
from core.preprocessor import ImageQualityError

PLAIN = b'BT /F1 16 Tf 60 700 Td 26 TL (Name: JANE SAMPLE) Tj T* (second line-) Tj T* (end) Tj ET'
CODES = b'BT /F1 16 Tf 60 700 Td 26 TL (xABCDEy ABCDE) Tj T* (A) Tj T* (plain) Tj T* (BA end) Tj ET'
TILTED = (b'BT /F1 14 Tf 0.8 0.6 -0.6 0.8 90 300 Tm (tilted text) Tj ET '
          b'BT /F1 14 Tf 0 1 -1 0 300 200 Tm (upward) Tj ET BT /F1 0 Tf 1 0 0 1 90 90 Tm (no box) Tj ET '
          b'BT /F1 14 Tf 1 0 0 1 -20 500 Tm (past the edge) Tj ET')


def make_pdf(content, unicode_map=None, page_attributes=b''):
    """One Helvetica page; unicode_map sets the text each character code reads as."""
    def stream(data):
        return b'<< /Length %d >>\nstream\n' % len(data) + data + b'\nendstream'

    entries = b''.join(b'<%02X> <%s>\n' % (ord(code), text.encode('utf-16-be', 'surrogatepass').hex().encode())
                       for code, text in (unicode_map or {}).items())
    cmap = (b'/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /X def /CMapType 2 def '
            b'1 begincodespacerange <00> <FF> endcodespacerange\n%d beginbfchar\n' % len(unicode_map or {})
            + entries + b'endbfchar endcmap end end')
    to_unicode = b' /ToUnicode 4 0 R' if unicode_map else b''
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [5 0 R] /Count 1 >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica' + to_unicode + b' >>', stream(cmap),
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> '
               b'/Contents 6 0 R ' + page_attributes + b' >>', stream(content)]
    data, offsets = b'%PDF-1.4\n', []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += b'%d 0 obj\n' % number + obj + b'\nendobj\n'
    start = len(data)
    data += b'xref\n0 7\n0000000000 65535 f \n' + b''.join(b'%010d 00000 n \n' % offset for offset in offsets)
    return data + b'trailer << /Size 7 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF' % start


def reference_regions(textpage, converter, width, height):
    """The original reader: pypdfium2 helpers, one character and four corners at a time."""
    regions, chars, boxes = [], [], []

    def flush():
        text = ''.join(chars).strip()
        if text and boxes:
            x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
            x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
            regions.append(TextRegion(text, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], 1.0))
        chars.clear()
        boxes.clear()

    for index in range(textpage.count_chars()):
        char = textpage.get_text_range(index, 1)
        if not char or char in '\r\n':
            flush()
            continue
        if char.isspace():
            chars.append(' ')
            continue
        left, bottom, right, top = textpage.get_charbox(index)
        corners = [converter.to_bitmap(x, y) for x in (left, right) for y in (bottom, top)]
        box = [max(0, min(p[0] for p in corners)), max(0, min(p[1] for p in corners)),
               min(width, max(p[0] for p in corners)), min(height, max(p[1] for p in corners))]
        if box[0] >= box[2] or box[1] >= box[3]:
            continue
        if boxes and (box[1] > max(b[3] for b in boxes) + 3 or box[3] < min(b[1] for b in boxes) - 3
                      or box[0] < boxes[-1][0] - 5):
            flush()
        chars.append(char)
        boxes.append(box)
    flush()
    return regions


@pytest.mark.parametrize('page_attributes', [
    b'', b'/CropBox [33.3 41.7 377.1 760.9]', b'/CropBox [-20.5 -7.25 500 800]',
    b'/Rotate 90', b'/Rotate 180 /CropBox [33.3 41.7 377.1 760.9]', b'/Rotate 270'])
@pytest.mark.parametrize('content, unicode_map', [
    (PLAIN, None), (TILTED, None), (b'', None),
    (CODES, {'A': '\U0001F600'}), (CODES, {'A': 'a\U0001F600b'}),  # outside the BMP
    (CODES, {'A': '\ud83d', 'B': '\ude00'}),  # one pair split over two codes
    (CODES, {'A': '\ufb01', 'B': 'ffi', 'C': 'e\u0301', 'D': '\u0301'}),  # ligatures, marks
    (CODES, {'A': '\u200b', 'B': '\u200d', 'C': '\ufeff', 'D': '\xad'}),  # zero width
    (CODES, {'A': '\0', 'B': '\x02', 'C': '\ufffe', 'D': '\r', 'E': '\n'}),  # left out by PDFium
    (CODES, {'A': '\u0928', 'B': '\u093f', 'C': '\u0915\u094d\u0937'}),  # Devanagari
    (CODES, {'A': '\u0633', 'B': '\u0644', 'C': '\u05e9', 'D': '\u05dc'}),  # right to left
])
def test_regions_match_per_character_reads(content, unicode_map, page_attributes):
    document = pdfium.PdfDocument(make_pdf(content, unicode_map, page_attributes))
    page = document[0]
    bitmap = page.render(scale=1600 / page.get_width())
    textpage = page.get_textpage()
    try:
        arguments = textpage, bitmap.get_posconv(page), bitmap.width, bitmap.height
        expected = reference_regions(*arguments)
        assert document_input._native_regions(*arguments) == expected
        assert bool(expected) == bool(content)
    finally:
        for handle in (textpage, bitmap, page, document):
            handle.close()


def test_plain_page_reads_text_once_and_two_corners_per_character(monkeypatch):
    calls = {}
    for name in ('FPDFText_GetText', 'FPDFText_GetCharBox', 'FPDF_PageToDevice'):
        def counted(*args, _name=name, _call=getattr(pdfium_c, name)):
            calls[_name] = calls.get(_name, 0) + 1
            return _call(*args)
        monkeypatch.setattr(pdfium_c, name, counted)
    regions = pdf_pages(make_pdf(PLAIN))[0].regions
    visible = sum(not char.isspace() for region in regions for char in region.text)
    assert calls == {'FPDFText_GetText': 1, 'FPDFText_GetCharBox': visible, 'FPDF_PageToDevice': 2 * visible}


@pytest.mark.parametrize('name', ['FPDFText_GetCharBox', 'FPDF_PageToDevice'])
def test_pdfium_failure_is_reported_and_closes_every_handle(monkeypatch, name):
    closed = []
    for close in ('FPDFText_ClosePage', 'FPDFBitmap_Destroy', 'FPDF_ClosePage', 'FPDF_CloseDocument'):
        def recorded(*args, _name=close, _call=getattr(pdfium_c, close)):
            closed.append(_name)
            return _call(*args)
        monkeypatch.setattr(pdfium_c, close, recorded)
    monkeypatch.setattr(pdfium_c, name, lambda *_: 0)
    with pytest.raises(ImageQualityError, match='INVALID_PDF'):
        pdf_pages(make_pdf(PLAIN))
    assert closed == ['FPDFText_ClosePage', 'FPDFBitmap_Destroy', 'FPDF_ClosePage', 'FPDF_CloseDocument']


def test_channel_mean_matches_numpy_for_every_sum():
    totals = np.arange(766)
    blue = np.minimum(totals, 255)
    green = np.minimum(totals - blue, 255)
    image = np.stack([blue, green, totals - blue - green], axis=1).astype(np.uint8)[None]
    np.testing.assert_array_equal(_channel_mean(image), np.mean(image, axis=2).astype(np.uint8))
