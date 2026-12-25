"""
RapidOCR wrapper. Accepts a preprocessed image, returns detected text regions.

Uses PP-OCRv5 models via ONNX Runtime — no PaddlePaddle dependency.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

import numpy as np

from .cpu_quota import quota_threads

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


def _thread_params() -> dict[str, int]:
    """Match ONNX Runtime's thread pools to the container's CPU quota, if any."""
    threads = quota_threads()
    return {} if threads is None else {"EngineConfig.onnxruntime.intra_op_num_threads": threads}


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
                **_thread_params(),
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

    result = ocr(image)
    regions = _parse_rapidocr_results(result)


    if lang is None and _is_likely_non_latin(regions):
        return run_ocr(image, lang="latin")

    return regions
