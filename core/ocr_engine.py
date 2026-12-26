"""
RapidOCR wrapper. Accepts a preprocessed image, returns detected text regions.

Uses PP-OCRv5 models via ONNX Runtime — no PaddlePaddle dependency.
"""

from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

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


_PROC_CGROUP = Path("/proc/self/cgroup")
_CGROUP_ROOT = Path("/sys/fs/cgroup")
_CPU_ROOT = Path("/sys/devices/system/cpu")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii")
    except (OSError, ValueError):
        return ""


def _ratio(quota: str, period: str) -> float | None:
    """CPUs granted by a quota/period pair; None for "max", -1 or bad values."""
    try:
        quota_us, period_us = int(quota), int(period)
    except ValueError:
        return None
    return quota_us / period_us if quota_us > 0 and period_us > 0 else None


def _v2_quota(group: Path) -> float | None:
    fields = _read(group / "cpu.max").split()
    return _ratio(*fields) if len(fields) == 2 else None


def _v1_quota(group: Path) -> float | None:
    return _ratio(_read(group / "cpu.cfs_quota_us"), _read(group / "cpu.cfs_period_us"))


def cpu_quota(proc_cgroup: Path = _PROC_CGROUP, root: Path = _CGROUP_ROOT) -> float | None:
    """Tightest CPU quota on this process, in CPUs, or None when there is none.

    A parent group's quota also binds its children, so every ancestor counts.
    Inside a container the listed path may not exist under the mount; the walk
    then still ends at the mount root, which is the container's own group.
    """
    mount_roots = {}
    for entry in _read(proc_cgroup.with_name("mountinfo")).splitlines():
        fields = entry.split()
        if len(fields) >= 6:
            mount_roots[Path(fields[4])] = PurePosixPath(fields[3])

    quotas = []
    for line in _read(proc_cgroup).splitlines():
        fields = line.split(":", 2)  # hierarchy:controllers:path
        if len(fields) != 3:
            continue
        _, controllers, name = fields
        if not controllers:
            mounts, read_quota = [root], _v2_quota
        elif "cpu" in controllers.split(","):
            mounts, read_quota = [root / "cpu", root / controllers], _v1_quota
        else:
            continue
        for mount in set(mounts):
            # A bind mount can expose only a subtree of the host hierarchy.
            membership = PurePosixPath(name)
            base = mount_roots.get(mount, PurePosixPath("/"))
            path = PurePosixPath()
            if ".." not in membership.parts and membership.is_relative_to(base):
                path = membership.relative_to(base)
            quotas.extend(read_quota(mount / group) for group in (path, *path.parents))
    return min((quota for quota in quotas if quota is not None), default=None)


def _physical_cores(cpu_root: Path = _CPU_ROOT) -> int:
    """Physical host cores, ONNX Runtime's default pool size; 0 when unknown."""
    return len({_read(path) for path in cpu_root.glob("cpu[0-9]*/topology/thread_siblings_list")} - {""})


def quota_threads() -> int | None:
    """Threads that fit the CPU quota, or None to keep ONNX Runtime's default.

    ONNX Runtime starts one thread per physical host core and does not see a
    cgroup CPU quota (``docker --cpus``, Compose ``cpus``, Kubernetes limits), so
    the extra threads busy-wait and the kernel then throttles all of them.

    Returns a value only when it is below that default, so a quota never adds
    threads. Fractional quotas round down: a thread the quota cannot keep
    running costs more in waiting than it adds.
    """
    quota = cpu_quota()
    if quota is None:
        return None
    cores = _physical_cores()
    if cores <= 1 or quota >= cores:
        return None
    return max(1, min(int(quota), os.process_cpu_count() or 1))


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
