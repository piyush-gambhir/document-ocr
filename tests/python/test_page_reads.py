"""OCR work on one page is reused inside a scan and never outside it."""
import gc
import threading
import weakref
from types import SimpleNamespace

import numpy as np
import pytest
from rapidocr.ch_ppocr_det import TextDetOutput

from core import kyc_ocr, ocr_engine, pipeline
from core.ocr_engine import TextRegion, shared_page_reads
from core.preprocessor import ImageQualityError, PreprocessResult

TEXT = {'en': 'Hello', 'latin': 'Héllo', 'devanagari': 'नमस्ते'}


class FakeReader:
    """The parts of RapidOCR that matter here, including its in-place box rescale."""

    def __init__(self, lang, calls):
        self.lang, self.calls = lang, calls
        self.text_det = self._detect

    def _detect(self, image):
        self.calls.append(('detect', self.lang))
        boxes = np.array([[[1, 1], [9, 1], [9, 5], [1, 5]]], np.float32) + float(image.flat[0])
        return TextDetOutput(image, boxes, [.9])

    def __call__(self, image):
        found = self.text_det(image)
        self.calls.append(('recognize', self.lang))
        found.boxes *= 2
        return SimpleNamespace(boxes=found.boxes, txts=(TEXT[self.lang],), scores=(.95,))


@pytest.fixture
def calls(monkeypatch):
    made = []
    monkeypatch.setattr(ocr_engine, '_ocr_instances', {lang: FakeReader(lang, made) for lang in TEXT})
    monkeypatch.delenv('DOCUMENT_OCR_KYC_LANGS', raising=False)
    return made


def page(value=0):
    return np.full((1000, 800, 3), value, np.uint8)


def detections(calls):
    return sum(kind == 'detect' for kind, _ in calls)


def test_languages_share_one_detection_with_unchanged_regions(calls):
    image = page(3)
    languages = ('en', 'devanagari', 'latin')
    separate = [region for lang in languages for region in ocr_engine.run_ocr(image, lang=lang)]
    assert detections(calls) == 3
    calls.clear()
    assert kyc_ocr.run_kyc_ocr(image, languages=languages) == separate
    assert calls == [('detect', 'en'), *(('recognize', lang) for lang in languages)]


def test_multi_language_scan_reads_each_language_once(calls, monkeypatch):
    monkeypatch.setenv('DOCUMENT_OCR_KYC_LANGS', 'en,devanagari')
    monkeypatch.setattr(pipeline, 'preprocess', lambda _: PreprocessResult(page()))
    monkeypatch.setattr(pipeline, '_extract_targeted_regions', lambda _: [])
    monkeypatch.setattr(pipeline, 'quarter_turns', lambda *_: 0)
    pipeline.scan(b'synthetic')
    assert calls == [('detect', 'en'), ('recognize', 'en'), ('recognize', 'devanagari')]


def test_latin_fallback_still_runs_and_shares_detection(calls, monkeypatch):
    monkeypatch.setitem(TEXT, 'en', 'éééé')
    image = page()
    expected = ocr_engine.run_ocr(image)
    assert [region.text for region in expected] == ['Héllo']
    calls.clear()
    with shared_page_reads(image):
        assert ocr_engine.run_ocr(image) == expected
        assert [region.text for region in ocr_engine.run_ocr(image, lang='en')] == ['éééé']
    assert calls == [('detect', 'en'), ('recognize', 'en'), ('recognize', 'latin')]


def test_changing_a_result_does_not_change_the_next_read(calls):
    image = page()
    with shared_page_reads(image):
        first = ocr_engine.run_ocr(image)
        first[0].text = 'changed'
        first[0].bbox[0][0] = 999
        first.clear()
        assert ocr_engine.run_ocr(image) == [TextRegion('Hello', [[2, 2], [18, 2], [18, 10], [2, 10]], .95)]


def test_only_the_same_array_is_reused(calls):
    image = page()
    with shared_page_reads(image):
        ocr_engine.run_ocr(image)
        ocr_engine.run_ocr(image.copy())
        ocr_engine.run_ocr(image[450:, :])
    ocr_engine.run_ocr(image)
    assert detections(calls) == 4


@pytest.mark.parametrize('fails', [False, True])
def test_page_and_text_are_released_when_the_scan_ends(calls, monkeypatch, fails):
    monkeypatch.setenv('DOCUMENT_OCR_KYC_LANGS', 'en,devanagari')
    monkeypatch.setattr(pipeline, 'quarter_turns', lambda *_: 0)
    opened = []

    class Tracked(ocr_engine._PageReads):
        def __init__(self, image):
            super().__init__(image)
            opened.append(self)
    monkeypatch.setattr(ocr_engine, '_PageReads', Tracked)
    images = []

    def prepare(_):
        image = page()
        images.append(weakref.ref(image))
        return PreprocessResult(image)
    monkeypatch.setattr(pipeline, 'preprocess', prepare)

    def classify(_):
        assert opened[0]._regions
        if fails:
            raise RuntimeError('boom')
        return SimpleNamespace(document_type='unknown', confidence=0.0, reasons=[], probe_text=[])
    monkeypatch.setattr(pipeline, 'classify_document', classify)
    if fails:
        with pytest.raises(RuntimeError) as error:
            pipeline.scan(b'synthetic')
        # Even while the traceback is still held, the reads are gone.
        assert opened[0].image is None
        del error
    else:
        pipeline.scan(b'synthetic')
    gc.collect()
    assert images[0]() is None
    assert ocr_engine._page_reads.get() is None
    assert all(reads.image is None and not reads._regions and reads._detection is None for reads in opened)


def test_concurrent_scans_do_not_see_each_other(calls):
    ready = threading.Barrier(2, timeout=10)
    boxes, foreign = {}, {}
    images = {0: page(0), 50: page(50)}

    def scan(value):
        with shared_page_reads(images[value]):
            ocr_engine.run_ocr(images[value])
            ready.wait()
            foreign[value] = ocr_engine._active_page_reads(images[50 - value])
            boxes[value] = ocr_engine.run_ocr(images[value], lang='devanagari')[0].bbox[0]
            ready.wait()

    threads = [threading.Thread(target=scan, args=(value,)) for value in images]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert foreign == {0: None, 50: None}
    assert boxes == {0: [2, 2], 50: [102, 102]}
    assert detections(calls) == 2


def test_blur_check_probe_is_not_read_twice(monkeypatch):
    image = page()
    reads = []

    def blurry_until_forced(_source, blur_threshold=80):
        if blur_threshold:
            raise ImageQualityError('IMAGE_TOO_BLURRY')
        return PreprocessResult(image)

    def probe(_image):
        reads.append('probe')
        return [TextRegion(text, [[40, y], [740, y], [740, y + 30], [40, y + 30]], .98) for text, y in (
            ('P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<', 800),
            ('L898902C36UTO7408122F1204159ZE184226B<<<<<10', 850))]
    monkeypatch.setattr(pipeline, 'preprocess', blurry_until_forced)
    monkeypatch.setattr(pipeline, '_extract_targeted_regions', probe)
    monkeypatch.setattr(pipeline, 'run_ocr', lambda _: [])
    monkeypatch.setattr(pipeline, 'run_kyc_ocr', lambda _: [])
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert reads == ['probe']
