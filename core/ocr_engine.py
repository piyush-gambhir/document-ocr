"""
RapidOCR wrapper. Accepts a preprocessed image, returns detected text regions.

Uses PP-OCRv5 models via ONNX Runtime — no PaddlePaddle dependency.
"""

from __future__ import annotations

import contextlib
import contextvars
import copy
import logging
import threading
from dataclasses import dataclass

import numpy as np

logger = logging.getLogger("document-ocr.ocr_engine")





@dataclass
class TextRegion:
    text: str
    bbox: list[list[int]]
    confidence: float


class OCRModelInitError(RuntimeError):
    """Raised when the RapidOCR models cannot be initialised.

    Surfaces a clear, actionable error instead of letting the first request
    hang until timeout when the model source (ModelScope) is unreachable or
    the local model cache cannot be written (e.g. disk full / read-only FS).
    """






_lock = threading.Lock()
_ocr_instances: dict[str, object] = {}







_BAND_DETECTOR_PARAMS = {"Det.limit_type": "min", "Det.limit_side_len": 576}


def _get_ocr(lang: str = "en", *, band: bool = False):
    """Get or create a cached RapidOCR instance.

    ``band=True`` returns a separate instance tuned for thin, already-cropped
    text bands (see ``_BAND_DETECTOR_PARAMS``); it shares model files, not state.

    Raises:
        OCRModelInitError: if RapidOCR model initialisation fails. A failed
            instance is never cached, so a subsequent call can retry once the
            underlying problem (network / disk) is resolved.
    """
    key = f"{lang}:band" if band else lang
    if key in _ocr_instances:
        return _ocr_instances[key]

    try:
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
    except Exception as exc:  # pragma: no cover - import failure is environmental
        logger.exception("Failed to import rapidocr")
        raise OCRModelInitError(f"MODEL_INIT_FAILED: rapidocr import failed: {exc}") from exc


    _lang_map = {
        "en": LangRec.EN,
        "latin": LangRec.LATIN,
        "ch": LangRec.CH,
        "chinese_cht": LangRec.CHINESE_CHT,
        "japan": LangRec.JAPAN,
        "korean": LangRec.KOREAN,
        "arabic": LangRec.ARABIC,
        "cyrillic": LangRec.CYRILLIC,
        "devanagari": LangRec.DEVANAGARI,
        "ka": LangRec.KA,
        "ta": LangRec.TA,
        "te": LangRec.TE,
    }

    with _lock:

        if key in _ocr_instances:
            return _ocr_instances[key]

        rec_lang = _lang_map.get(lang, LangRec.EN)
        try:
            instance = RapidOCR(params={
                "Global.use_cls": False,
                "Det.model_type": ModelType.MOBILE,
                "Det.ocr_version": OCRVersion.PPOCRV5,
                "Rec.lang_type": rec_lang,
                "Rec.model_type": ModelType.MOBILE,
                "Rec.ocr_version": OCRVersion.PPOCRV5,
                **(_BAND_DETECTOR_PARAMS if band else {}),
            })
        except Exception as exc:

            logger.exception("RapidOCR model initialisation failed (lang=%s)", key)
            raise OCRModelInitError(
                f"MODEL_INIT_FAILED: could not initialise OCR models for lang={key}: {exc}"
            ) from exc

        _ocr_instances[key] = instance

    return _ocr_instances[key]






def _parse_rapidocr_results(result) -> list[TextRegion]:
    """Parse RapidOCR output into TextRegion list."""
    regions: list[TextRegion] = []

    if result.boxes is None or result.txts is None:
        return regions

    for box, txt, score in zip(result.boxes, result.txts, result.scores):
        text = str(txt).strip()
        if text:
            bbox = [[int(pt[0]), int(pt[1])] for pt in box]
            regions.append(TextRegion(text=text, bbox=bbox, confidence=float(score)))

    return regions






def _is_likely_non_latin(regions: list[TextRegion]) -> bool:
    """Heuristic: if > 40% of characters in detected text are non-ASCII, re-run
    with multilingual model."""
    all_text = "".join(r.text for r in regions)
    if not all_text:
        return False
    non_ascii = sum(1 for c in all_text if ord(c) > 127)
    return (non_ascii / len(all_text)) > 0.4






def run_line_ocr(image: np.ndarray) -> list[TextRegion]:
    """Recognize one already-localized Latin text line without running detection.

    Calling the recognizer directly avoids changing the cached RapidOCR object's
    persistent ``use_det`` flag, which would break subsequent full-page scans.
    """
    result = _get_ocr("en").recognize_txt([image])
    if not result.txts or not result.scores or not result.txts[0].strip():
        return []
    height, width = image.shape[:2]
    return [TextRegion(result.txts[0].strip(),
                       [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
                       float(result.scores[0]))]


def run_band_ocr(image: np.ndarray) -> list[TextRegion]:
    """Detect and recognize Latin text in a thin, already-cropped band.

    Used for MRZ band re-reads, which the default reader enlarged to a detector
    input several times the band's own size.
    """
    return _parse_rapidocr_results(_get_ocr("en", band=True)(image))


class _PageReads:
    """What one scan has already read from one page image.

    With several KYC languages a page is read more than once. The recognition
    models differ, but every page reader uses the same text detector with the
    same settings, so detection runs once and no language runs twice.
    """

    def __init__(self, image: np.ndarray) -> None:
        self.image = image
        self._regions: dict[str, list[TextRegion]] = {}
        self._detection = None

    def regions(self, lang: str, read) -> list[TextRegion]:
        """Regions for ``lang``, calling ``read`` the first time only.

        Callers get their own copies, so changing one cannot alter a later read.
        """
        if lang not in self._regions:
            self._regions[lang] = read()
        return copy.deepcopy(self._regions[lang])

    def share_detection(self, ocr):
        """A view of a page reader that detects text on this page only once.

        Everything except the detector call is RapidOCR's own code. The cached
        reader is shared between threads, so it is copied rather than changed.
        """
        view = copy.copy(ocr)
        view.text_det = lambda image: self._detect(ocr.text_det, image)
        return view

    def _detect(self, detector, image):
        if self._detection is None:
            self._detection = detector(image)
            self._detection.img = None
        # RapidOCR rescales the boxes in place, so each reader gets its own.
        return copy.deepcopy(self._detection)

    def clear(self) -> None:
        self.image = self._detection = None
        self._regions = {}


_page_reads: contextvars.ContextVar[_PageReads | None] = contextvars.ContextVar(
    "document_ocr_page_reads", default=None)


def _active_page_reads(image: np.ndarray) -> _PageReads | None:
    """Reads of exactly this array, if the current scan is sharing them."""
    reads = _page_reads.get()
    return reads if reads is not None and reads.image is image else None


@contextlib.contextmanager
def shared_page_reads(image: np.ndarray):
    """Reuse ``run_ocr`` work on ``image`` within this block, for one scan.

    Reads are visible only to this thread of execution and are dropped when the
    block ends, on success or error. Only the exact array is matched, and nothing
    in a scan writes to it. A nested block for the same array joins the outer one.
    """
    if _active_page_reads(image) is not None:
        yield
        return
    reads = _PageReads(image)
    token = _page_reads.set(reads)
    try:
        yield
    finally:
        _page_reads.reset(token)
        reads.clear()


def run_ocr(
    image: np.ndarray,
    *,
    lang: str | None = None,
) -> list[TextRegion]:
    """
    Run OCR on a preprocessed image.

    Args:
        image: BGR numpy array (preprocessed).
        lang: Force a language. If None, starts with 'en' and falls back to
              'latin' if non-Latin script is detected.

    Returns:
        List of TextRegion with text, bounding box, and confidence.
    """
    use_lang = lang or "en"
    ocr = _get_ocr(use_lang)

    reads = _active_page_reads(image)
    if reads is None:
        regions = _parse_rapidocr_results(ocr(image))
    else:
        regions = reads.regions(
            use_lang, lambda: _parse_rapidocr_results(reads.share_detection(ocr)(image)))


    if lang is None and _is_likely_non_latin(regions):
        return run_ocr(image, lang="latin")

    return regions
