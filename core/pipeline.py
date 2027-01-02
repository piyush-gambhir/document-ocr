"""
Passport OCR pipeline — single entry point.

Orchestrates: preprocessing → page classification → targeted OCR →
MRZ parsing → validation.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field, fields as dataclass_fields
from datetime import date
from pathlib import Path

import numpy as np

from .aadhaar_extractor import AadhaarFields, extract_aadhaar
from .back_page_extractor import BackPageFields, extract_back_page
from .document_classifier import _MIN_PASSPORT_BACK_LABELS, classify_document
from .driving_licence_extractor import DrivingLicenceFields, extract_driving_licence
from .kyc_ocr import run_kyc_ocr
from .kyc_validation import (
    MIN_OCR_GEOMETRY_CONFIDENCE_FOR_SUCCESS,
    assess_kyc_extraction,
)
from .mrz_parser import MRZResult, parse_mrz
from .mrz_recovery import has_mrz_anchor, recover_passport_mrz
from .form_recovery import recover_form_fields
from .card_recovery import recover_card_fields
from .travel_recovery import recover_travel_mrz
from .recovery_budget import recovery_allowed, recovery_deadline
from .ead_recovery import recover_ead_fields
from . import second_reader
from .npr_extractor import NprLetterFields, extract_npr_letter
from .nrega_extractor import NregaFields, extract_nrega
from .ocr_engine import TextRegion, run_band_ocr, run_line_ocr, run_ocr, shared_page_reads
from .page_classifier import classify_passport_page, count_back_labels
from .pan_extractor import PanFields, extract_pan
from .passport_names import printed_names
from .preprocessor import ImageQualityError, PreprocessResult, _load_image, enhance_contrast, preprocess
from .document_registry import validate_document_hint
from .barcodes import decode_barcodes
from .document_input import input_bytes, pdf_pages
from .evidence import camel as _snake_to_camel, document_fields as collect_fields, field_evidence as collect_evidence
from .turned_page import is_sideways, quarter_turns, turn_boxes_upright
from .validator import full_date, validate, find_visual_field, find_visual_value_near, has_own_label, names_field
from .voter_id_extractor import VoterIdFields, extract_voter_id

TARGETED_CROP_TOP_RATIO = 0.45
SECOND_READER_CONFIRMED = "SECOND_READER_CONFIRMED"
READABLE_DESPITE_BLUR = "BLUR_CHECK_OVERRIDDEN_BY_READABLE_PAGE"
# A value read from a blurry page needs at least this confidence, as a whole scan does.
MIN_BLURRY_TEXT_CONFIDENCE = 0.7


@dataclass
class PassportFields:
    surname: str | None = None
    given_names: str | None = None
    full_name: str | None = None
    passport_number: str | None = None
    nationality: str | None = None
    date_of_birth: str | None = None
    sex: str | None = None
    expiry_date: str | None = None
    issue_date: str | None = None
    place_of_birth: str | None = None
    country_code: str | None = None


@dataclass
class DocumentScanResult:
    status: str
    document_type: str
    page_type: str
    confidence: float
    fields: PassportFields | None = None
    back_page_fields: BackPageFields | None = None
    pan_fields: PanFields | None = None
    aadhaar_fields: AadhaarFields | None = None
    driving_licence_fields: DrivingLicenceFields | None = None
    voter_id_fields: VoterIdFields | None = None
    nrega_job_card_fields: NregaFields | None = None
    npr_letter_fields: NprLetterFields | None = None
    mrz_raw: tuple[str, str] | None = None
    mrz_valid: bool = False
    low_confidence: bool = False
    unsupported_reason: str | None = None
    identifier_valid: bool | None = None
    missing_required_fields: list[str] = field(default_factory=list)
    probe_text: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    processing_ms: int = 0

    document_fields: dict | None = None
    issuing_country: str | None = None
    issuing_region: str | None = None
    field_evidence: dict | None = None
    checks: dict | None = None
    image_size: list[int] | None = None
    # Text of the whole page, for later steps of the same scan. Removed before the result is returned.
    page_regions: list[TextRegion] | None = field(default=None, repr=False, compare=False)

    def to_dict(self) -> dict:
        result = {
            "status": self.status,
            "documentType": self.document_type,
            "pageType": self.page_type,
            "confidence": self.confidence,
            "fields": _dataclass_to_camel_dict(self.fields),
            "backPageFields": _dataclass_to_camel_dict(self.back_page_fields),
            "panFields": _dataclass_to_camel_dict(self.pan_fields),
            "aadhaarFields": _dataclass_to_camel_dict(self.aadhaar_fields),
            "drivingLicenceFields": _dataclass_to_camel_dict(self.driving_licence_fields),
            "voterIdFields": _dataclass_to_camel_dict(self.voter_id_fields),
            "nregaJobCardFields": _dataclass_to_camel_dict(self.nrega_job_card_fields),
            "nprLetterFields": _dataclass_to_camel_dict(self.npr_letter_fields),
            "mrzRaw": list(self.mrz_raw) if self.mrz_raw else None,
            "mrzValid": self.mrz_valid,
            "lowConfidence": self.low_confidence,
            "unsupportedReason": self.unsupported_reason,
            "identifierValid": self.identifier_valid,
            "missingRequiredFields": [_snake_to_camel(name) for name in self.missing_required_fields],
            "probeText": self.probe_text,
            "errors": self.errors,
            "warnings": self.warnings,
            "processingMs": self.processing_ms,
        }
        if self.document_fields is not None:
            result.update({
                "schemaVersion": 1,
                "documentFields": {_snake_to_camel(k): _serialise_dataclass_value(v) for k, v in self.document_fields.items()},
                "issuingCountry": self.issuing_country,
                "issuingRegion": self.issuing_region,
                "checks": {_snake_to_camel(k): v for k, v in (self.checks or {}).items()},
            })
        if self.field_evidence is not None:
            result["fieldEvidence"] = {_snake_to_camel(k): v for k, v in self.field_evidence.items()}
            result["imageSize"] = self.image_size
        return result


def scan(
    image_input: str | bytes | Path, *, document_type: str | None = None,
    country: str | None = None, include_evidence: bool = False,
) -> DocumentScanResult:
    """Scan one image/PDF page. Use scan_document for grouped images/all PDF pages.

    Hints restrict routing; they never make an unidentified document valid.
    Evidence coordinates refer to the normalized image from preview_image().
    """
    document_type, country = validate_document_hint(document_type, country)
    start = time.monotonic()
    try:
        data = input_bytes(image_input)
        if data.startswith(b"%PDF-"):
            page = pdf_pages(data, first_only=True)[0]
            warnings = ["PDF_ADDITIONAL_PAGES_IGNORED"] if page.total > 1 else []
            prep = PreprocessResult(page.image, warnings)
            return _without_page_text(
                _scan_page(prep, start, document_type, country, include_evidence, native=page.regions))
        try:
            prep = preprocess(data)
        except ImageQualityError as exc:
            prep = _prepare_blurry(data, exc)
            prep.load_original = lambda: _load_image(data)
            if not _admit_valid_code_line(prep):
                if include_evidence:    # its coordinates belong to preview_image(), which refuses this page
                    raise
                return _without_page_text(_scan_blurry(prep, exc, start, document_type, country))
    except ImageQualityError as exc:
        return DocumentScanResult("failure", "unknown", "unknown", 0.0,
                                  errors=[str(exc)], processing_ms=_elapsed_ms(start))
    prep.load_original = lambda: _load_image(data)
    return _without_page_text(_scan_page(prep, start, document_type, country, include_evidence))


def _without_page_text(result: DocumentScanResult) -> DocumentScanResult:
    result.page_regions = None
    return result


def _prepare_image(image_input) -> PreprocessResult:
    """Preprocess an image exactly as scans do, so previews and redaction match them."""
    try:
        return preprocess(image_input)
    except ImageQualityError as exc:
        prep = _prepare_blurry(image_input, exc)
        if not _admit_valid_code_line(prep):
            raise
        return prep


def _prepare_blurry(image_input, exc: ImageQualityError) -> PreprocessResult:
    """Prepare an image that only the blur gate refused; raise ``exc`` for any other problem.

    The gate scores sharpness over the whole frame, so a sharp passport that
    fills part of a large photo can fall below it.
    """
    if str(exc) != "IMAGE_TOO_BLURRY":
        raise exc
    try:
        prep = preprocess(image_input, blur_threshold=0)
    except ImageQualityError:
        raise exc from None
    prep.targeted_regions = _extract_targeted_regions(prep.image)
    return prep


def _admit_valid_code_line(prep: PreprocessResult) -> bool:
    """Check digits cannot validate on an unreadable image, so they overrule the gate."""
    mrz = parse_mrz(prep.targeted_regions)
    if not (mrz and mrz.overall_checksum_valid):
        return False
    prep.warnings.append("BLUR_CHECK_OVERRIDDEN_BY_VALID_MRZ")
    return True


def _scan_blurry(prep, exc, start, document_type, country) -> DocumentScanResult:
    """Read the whole page once before refusing it as too blurry.

    That doubles the time of a refusal, so the part read so far has to promise a passport:
    a label of a back page, which a page on its side does not show whole, or a code line.
    """
    probe = prep.targeted_regions
    if not (count_back_labels(probe) or is_sideways(probe, at_least=1) or _second_reader_finds_a_front(prep)):
        raise exc
    prep.warnings.append(READABLE_DESPITE_BLUR)
    result = _scan_page(prep, start, document_type, country, False)
    if result.status == "success" and (_is_readable_back(result) or _is_confirmed_front(result)):
        return result
    raise exc


def _second_reader_finds_a_front(prep) -> bool:
    reading = second_reader.read_code_line(prep.load_original()) if second_reader.enabled() else None
    return bool(reading and reading[0])


def _is_confirmed_front(result: DocumentScanResult) -> bool:
    """A front page backed by the second reader, with its names printed on the page as well."""
    if SECOND_READER_CONFIRMED not in result.warnings:
        return False
    printed = printed_names(_clear_text(result.page_regions or []))
    return all(name in printed for name in (result.fields.surname, result.fields.given_names) if name)


def _clear_text(regions: list[TextRegion]) -> list[TextRegion]:
    return [region for region in regions if region.confidence >= MIN_BLURRY_TEXT_CONFIDENCE]


def _is_readable_back(result: DocumentScanResult) -> bool:
    return (result.page_type == "passport_non_biodata"
            and count_back_labels(_clear_text(result.page_regions or [])) >= _MIN_PASSPORT_BACK_LABELS)


def _extract_blurry_back(regions: list[TextRegion]) -> BackPageFields:
    """Only the values that stay the same without the uncertain text; the others are left empty."""
    values, certain = extract_back_page(regions), extract_back_page(_clear_text(regions))
    _drop_uncertain(values, certain, [item.name for item in dataclass_fields(values)])
    return values


def _drop_uncertain(values, certain, names) -> None:
    for name in names:
        if getattr(values, name) != getattr(certain, name):
            setattr(values, name, None)


def preview_image(image_input: str | bytes | Path):
    """Return the exact coordinate plane used for first-page extraction evidence."""
    data = input_bytes(image_input)
    if data.startswith(b"%PDF-"):
        return pdf_pages(data, first_only=True)[0].image
    return _prepare_image(data).image


def _structured(regions, prep, start, *, document_type=None, country=None, barcodes=None):
    from .structured_documents import extract_structured_document
    extraction = extract_structured_document(regions, document_type=document_type,
                                             country=country, barcodes=barcodes)
    if extraction is None:
        return None
    if prep.unenhanced_image is not None:
        recovered = recover_ead_fields(prep.unenhanced_image, extraction, run_ocr, run_line_ocr)
        if recovered is not None:
            extraction = recovered
    return DocumentScanResult(
        "success" if extraction.complete else "failure", extraction.document_type,
        extraction.document_type, extraction.confidence,
        document_fields=extraction.fields, issuing_country=extraction.issuing_country,
        issuing_region=extraction.issuing_region, field_evidence=extraction.field_evidence,
        checks=extraction.checks, missing_required_fields=extraction.missing_required_fields,
        errors=extraction.errors, warnings=prep.warnings + extraction.warnings,
    )


def _prepare_pdf_ocr(prep):


    return PreprocessResult(enhance_contrast(prep.image), prep.warnings, prep.image)


def _scan_page(prep, start, document_type, country, include_evidence, *, native=None):


    with recovery_deadline(start):
        return _scan_page_bounded(prep, start, document_type, country, include_evidence, native=native)


def _scan_page_bounded(prep, start, document_type, country, include_evidence, *, native=None):
    barcodes = decode_barcodes(prep.image)
    full = None
    source = "ocr"


    if native and sum(len(r.text) for r in native) >= 30:
        full = native
        source = "pdf_text"
        prep.warnings.append("PDF_NATIVE_TEXT_NOT_VISUALLY_VERIFIED")
    if native is not None and source == "ocr":
        prep = _prepare_pdf_ocr(prep)
    needs_full = bool(full or barcodes or document_type or country or include_evidence)
    if needs_full:
        full = full if full is not None else recover_passport_mrz(prep.image,
            recover_travel_mrz(prep.image, run_kyc_ocr(prep.image), run_line_ocr), run_ocr, run_line_ocr,
            band_ocr=run_band_ocr)
        full = recover_form_fields(prep.image, full, run_line_ocr) if source == "ocr" else full
        full = recover_card_fields(prep.image, full, run_ocr, run_line_ocr,
                                   unenhanced_image=prep.unenhanced_image) if source == "ocr" else full
        result = _structured(full, prep, start, document_type=document_type, country=country, barcodes=barcodes)
        if result is None:
            result = _scan_non_passport(prep, start, full_regions=full, try_structured=False)
        if source == "pdf_text" and (result.document_type == "unknown" or "DOCUMENT_TYPE_NOT_CONFIRMED" in result.errors):
            prep = _prepare_pdf_ocr(prep)
            full = recover_passport_mrz(prep.image,
                recover_travel_mrz(prep.image, run_kyc_ocr(prep.image), run_line_ocr), run_ocr, run_line_ocr,
            band_ocr=run_band_ocr)
            full = recover_form_fields(prep.image, full, run_line_ocr)
            full = recover_card_fields(prep.image, full, run_ocr, run_line_ocr,
                                       unenhanced_image=prep.unenhanced_image)
            source = "ocr"
            result = _structured(full, prep, start, document_type=document_type, country=country, barcodes=barcodes)
            if result is None:
                result = _scan_non_passport(prep, start, full_regions=full, try_structured=False)
    else:
        with shared_page_reads(prep.image):
            result = _scan_prepared(prep, start)
    # Coordinates in the evidence belong to the page as sent, so it is not turned then.
    turned = None
    if not include_evidence and _nothing_recognised(result):
        turned = _scan_turned(prep, start, result)
    checked = turned or result
    if second_reader.enabled() and (checked.page_type == "passport_biodata" or checked.document_type == "unknown"):
        _check_with_second_reader(checked, prep)
    if turned and (turned.page_type == "passport_non_biodata" or SECOND_READER_CONFIRMED in turned.warnings):
        result = turned
    if result.issuing_country is None:
        if result.document_type in _NON_PASSPORT_EXTRACTORS:
            result.issuing_country = "IN"
        elif result.fields and result.fields.country_code:
            from .document_registry import normalize_country
            try:
                result.issuing_country = normalize_country(result.fields.country_code)
            except ValueError:
                pass
    if document_type and result.document_type != document_type:
        result.status = "failure"
        result.errors.append("DOCUMENT_TYPE_MISMATCH")
    if country and result.issuing_country and result.issuing_country != country:
        result.status = "failure"
        result.errors.append("DOCUMENT_COUNTRY_MISMATCH")
    if country and not result.issuing_country:
        result.status = "failure"
        result.errors.append("ISSUING_COUNTRY_UNRESOLVED")
    if include_evidence or document_type or country or result.document_fields is not None:
        result.document_fields = collect_fields(result)
        if include_evidence:
            if result.field_evidence is None:
                result.field_evidence = collect_evidence(result.document_fields, full or [], source=source, mrz_raw=result.mrz_raw)
            elif source == "pdf_text":
                for items in result.field_evidence.values():
                    for item in items:
                        if item["source"] == "ocr":
                            item["source"] = source
            result.image_size = [prep.image.shape[1], prep.image.shape[0]]
        else:
            result.field_evidence = None
    result.processing_ms = _elapsed_ms(start)
    return result


def _check_with_second_reader(result: DocumentScanResult, prep) -> None:
    """Confirm, complete or hold a passport front with a second reading of its code line."""
    if not result.page_regions or (result.status != "success" and not recovery_allowed()):
        return
    try:
        image = prep.load_original() if prep.load_original else prep.image
    except ImageQualityError:
        return
    reading = second_reader.read_code_line(image)
    if reading is None:
        return
    mrz, confidence = reading
    first = second_reader.parse_lines(result.mrz_raw) if result.mrz_valid and result.mrz_raw else None
    if mrz is None:
        if first and not second_reader.names_are_printed(first, result.page_regions):
            _hold(result, "NAME_NOT_CONFIRMED")
        return
    if not second_reader.is_supported(first, mrz, result.page_regions):
        if first:
            _hold(result, "SECOND_READER_DISAGREES")
        return
    result.fields = _build_fields(mrz, result.page_regions)
    if READABLE_DESPITE_BLUR in result.warnings:
        certain = _build_fields(mrz, _clear_text(result.page_regions))
        _drop_uncertain(result.fields, certain, ("issue_date", "place_of_birth"))
    # A passport without a surname has given names only.
    result.fields.surname = result.fields.surname or None
    result.fields.full_name = result.fields.full_name or result.fields.given_names
    result.status, result.document_type, result.page_type = "success", "passport", "passport_biodata"
    result.mrz_raw, result.mrz_valid = mrz.raw_lines, True
    result.errors, result.unsupported_reason, result.low_confidence = [], None, False
    result.confidence = max(result.confidence, round(confidence, 3))
    found = validate(mrz, result.page_regions).warnings
    result.warnings = [warning for warning in result.warnings if warning != "MRZ_NOT_DETECTED"]
    result.warnings += [warning for warning in found if warning not in result.warnings]
    result.warnings.append(SECOND_READER_CONFIRMED)


def _hold(result: DocumentScanResult, error: str) -> None:
    """A person has to look. Callers may use low confidence values, so these are not offered as such."""
    result.status, result.low_confidence = "failure", False
    result.errors.append(error)


def _nothing_recognised(result) -> bool:
    """Text was found, but no code line and no passport label.

    A page that also failed the blur gate has been read twice by then, so it is left alone.
    """
    regions = result.page_regions
    if READABLE_DESPITE_BLUR in result.warnings:
        return False
    return bool(result.document_type == "unknown" and regions and not has_mrz_anchor(regions)
                and classify_passport_page(regions).reasons == ["NO_PASSPORT_HINTS"])


def _scan_turned(prep, start, upright) -> DocumentScanResult | None:
    """Scan the page turned upright, if it lies on its side or upside down and then shows a passport.

    A front only counts when the second reader confirms it.
    """
    wanted = {"passport_non_biodata"} | ({"passport_biodata"} if second_reader.enabled() else set())
    turns = quarter_turns(prep.image, upright.page_regions) if recovery_allowed() else 0
    if not turns:
        return None
    image = np.ascontiguousarray(np.rot90(prep.image, turns))
    original = prep.unenhanced_image
    with shared_page_reads(image):
        if classify_passport_page(run_kyc_ocr(image)).page_type not in wanted:
            return None
        result = _scan_prepared(PreprocessResult(
            image, [*prep.warnings, f"PAGE_TURNED_{turns * 90}"],
            None if original is None else np.ascontiguousarray(np.rot90(original, turns))), start)
    return result if result.page_type in wanted else None


def _scan_prepared(prep, start):



    from .kyc_ocr import configured_kyc_languages
    configured = configured_kyc_languages()
    english_only = configured == ('en',)
    initial_read = run_kyc_ocr if english_only else run_ocr
    full = recover_travel_mrz(prep.image, initial_read(prep.image), run_line_ocr)
    full = recover_form_fields(prep.image, full, run_line_ocr)
    full = recover_card_fields(prep.image, full, run_ocr, run_line_ocr,
                               unenhanced_image=prep.unenhanced_image)
    structured = _structured(full, prep, start)
    if structured is not None:
        return structured
    classification = classify_document(full)
    mrz = parse_mrz(full)
    if (_is_strong_non_passport_classification(classification) and (not configured or english_only)
            and not (mrz and mrz.overall_checksum_valid)):
        return _scan_non_passport(prep, start, full_regions=full, doc_cls=classification, try_structured=False)
    if mrz and mrz.overall_checksum_valid:

        full = recover_passport_mrz(prep.image, full, run_ocr, run_line_ocr, band_ocr=run_band_ocr)
        mrz = parse_mrz(full)
    if mrz and mrz.overall_checksum_valid:
        probe = full
    else:



        probe = prep.targeted_regions
        if probe is None:
            probe = _extract_targeted_regions(prep.image)
        probe_mrz = parse_mrz(probe)
        probe_valid = bool(probe_mrz and probe_mrz.overall_checksum_valid)



        back_page = (classify_passport_page(probe).page_type == "passport_non_biodata"
                     and not (mrz or has_mrz_anchor(full)))
        if not back_page and not (probe_valid and "MRZ_NAME_PADDING_NOISE" not in probe_mrz.errors):


            full = recover_passport_mrz(prep.image, full, run_ocr, run_line_ocr,
                                        band_ocr=None if probe_valid else run_band_ocr)
            mrz = parse_mrz(full)
            if mrz and mrz.overall_checksum_valid:
                probe = full
    page = classify_passport_page(probe)
    if page.page_type in {"passport_biodata", "passport_non_biodata"}:
        return _scan_passport(prep, page, probe, start, full_page_regions=full)


    if configured and not english_only:
        full = recover_passport_mrz(prep.image,
            recover_travel_mrz(prep.image, run_kyc_ocr(prep.image), run_line_ocr), run_ocr, run_line_ocr,
            band_ocr=run_band_ocr)
    return _scan_non_passport(prep, start, full_regions=full)


def _scan_passport(prep, classification, regions, start, *, full_page_regions=None):


    if full_page_regions is None:
        full_page_regions = recover_passport_mrz(prep.image, run_ocr(prep.image), run_ocr, run_line_ocr,
                                                 band_ocr=run_band_ocr)
    structured = _structured(full_page_regions, prep, start)
    if structured is not None:
        return structured
    if is_sideways(full_page_regions):
        full_page_regions = turn_boxes_upright(full_page_regions)
    if classification.page_type == "passport_non_biodata":
        blurry = READABLE_DESPITE_BLUR in prep.warnings
        back_fields = (_extract_blurry_back if blurry else extract_back_page)(full_page_regions)
        has_fields = any(
            getattr(back_fields, item.name)
            for item in dataclass_fields(back_fields)
        )
        return DocumentScanResult(
            status="success" if has_fields else "failure",
            document_type="passport",
            page_type="passport_non_biodata",
            confidence=classification.confidence if has_fields else 0.0,
            back_page_fields=back_fields,
            errors=[] if has_fields else ["NO_BACK_PAGE_FIELDS_DETECTED"],
            probe_text=classification.probe_text,
            warnings=prep.warnings + classification.reasons,
            page_regions=full_page_regions,
        )

    mrz = parse_mrz(regions)
    if full_page_regions:
        fallback_mrz = parse_mrz(full_page_regions)
        if _candidate_score(fallback_mrz, full_page_regions) > _candidate_score(
            mrz, full_page_regions
        ):
            mrz = fallback_mrz
        regions = full_page_regions

    validation = validate(mrz, regions)
    fields = _build_fields(mrz, regions)

    mrz_valid = mrz.overall_checksum_valid if mrz else False
    all_warnings = prep.warnings.copy()
    all_errors = validation.errors.copy()

    if mrz and mrz.errors:
        all_warnings.extend(mrz.errors)
    elif mrz is None:
        all_warnings.append("MRZ_NOT_DETECTED")

    all_warnings.extend(validation.warnings)

    overall_confidence = round(
        min(max((validation.confidence * 0.85) + (classification.confidence * 0.15), 0.0), 1.0),
        3,
    )
    low_confidence = 0.3 <= overall_confidence < 0.7

    success = (
        mrz_valid
        and not all_errors
        and fields.passport_number
        and fields.surname
        and overall_confidence >= 0.7
    )
    return DocumentScanResult(
        status="success" if success else "failure",
        document_type="passport",
        page_type="passport_biodata",
        confidence=overall_confidence,
        fields=fields if success or _has_meaningful_fields(fields) else None,
        mrz_raw=mrz.raw_lines if mrz else None,
        mrz_valid=mrz_valid,
        low_confidence=low_confidence,
        probe_text=classification.probe_text,
        errors=all_errors if success or all_errors else ["LOW_CONFIDENCE_EXTRACTION"],
        warnings=all_warnings,
        page_regions=regions,
    )



_NON_PASSPORT_EXTRACTORS = {
    "pan": ("pan_fields", extract_pan),
    "aadhaar": ("aadhaar_fields", extract_aadhaar),
    "driving_licence": ("driving_licence_fields", extract_driving_licence),
    "voter_id": ("voter_id_fields", extract_voter_id),
    "nrega_job_card": ("nrega_job_card_fields", extract_nrega),
    "npr_letter": ("npr_letter_fields", extract_npr_letter),
}

_STRONG_NON_PASSPORT_REASON_PREFIXES = {
    "pan": ("PAN_KEYWORDS_",),
    "aadhaar": ("AADHAAR_KEYWORDS_",),
    "driving_licence": ("DL_KEYWORDS_",),
    "voter_id": ("VOTER_KEYWORDS_",),
    "nrega_job_card": ("NREGA_",),
    "npr_letter": ("NPR_",),
}


def _is_strong_non_passport_classification(classification) -> bool:
    prefixes = _STRONG_NON_PASSPORT_REASON_PREFIXES.get(
        classification.document_type
    )
    return bool(
        prefixes
        and classification.confidence >= 0.86
        and any(
            reason.startswith(prefixes)
            for reason in classification.reasons
        )
    )


def _scan_non_passport(
    prep,
    start: float,
    *,
    full_regions=None,
    doc_cls=None,
    try_structured=True,
) -> DocumentScanResult:
    """Classify and extract a non-passport KYC document from full-page OCR."""
    if full_regions is None:
        full_regions = recover_passport_mrz(prep.image,
            recover_travel_mrz(prep.image, run_kyc_ocr(prep.image), run_line_ocr), run_ocr, run_line_ocr,
            band_ocr=run_band_ocr)
    if not full_regions:
        return DocumentScanResult(
            status="failure",
            document_type="unknown",
            page_type="unknown",
            confidence=0.0,
            errors=["NO_TEXT_DETECTED"],
            warnings=prep.warnings,
        )

    if try_structured:
        structured = _structured(full_regions, prep, start)
        if structured is not None:
            return structured
    mrz = parse_mrz(full_regions)
    if mrz and mrz.overall_checksum_valid:
        page = classify_passport_page(full_regions)
        return _scan_passport(prep, page, full_regions, start, full_page_regions=full_regions)
    if doc_cls is None:
        doc_cls = classify_document(full_regions)
    if doc_cls.document_type == "passport":
        page = classify_passport_page(full_regions)
        if page.page_type in {"passport_biodata", "passport_non_biodata"}:
            return _scan_passport(
                prep, page, full_regions, start, full_page_regions=full_regions
            )
    extractor_entry = _NON_PASSPORT_EXTRACTORS.get(doc_cls.document_type)

    if extractor_entry is None:

        return DocumentScanResult(
            status="unsupported_page",
            document_type=doc_cls.document_type,
            page_type="unknown",
            confidence=doc_cls.confidence,
            unsupported_reason="UNSUPPORTED_DOCUMENT",
            probe_text=[],
            warnings=prep.warnings + doc_cls.reasons,
            page_regions=full_regions,
        )

    attr, extractor_fn = extractor_entry
    trusted_regions = [
        region
        for region in full_regions
        if region.confidence >= MIN_OCR_GEOMETRY_CONFIDENCE_FOR_SUCCESS
    ]
    fields = extractor_fn(trusted_regions)
    assessment = assess_kyc_extraction(
        doc_cls.document_type,
        fields,
        trusted_regions,
    )
    confidence = round(
        (doc_cls.confidence * 0.4) + (assessment.confidence * 0.6),
        3,
    )
    if not assessment.complete:
        confidence = min(confidence, 0.69)

    result = DocumentScanResult(
        status="success" if assessment.complete else "failure",
        document_type=doc_cls.document_type,
        page_type=doc_cls.document_type,
        confidence=confidence,
        low_confidence=0.3 <= confidence < 0.7,
        identifier_valid=assessment.identifier_valid,
        missing_required_fields=assessment.missing_required_fields,
        probe_text=[],
        errors=assessment.errors,
        warnings=prep.warnings + doc_cls.reasons + assessment.warnings,
    )
    setattr(result, attr, fields)
    return result


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)


def _dataclass_to_camel_dict(obj) -> dict | None:
    """Serialise a per-document field dataclass to a camelCase dict (or None)."""
    if obj is None:
        return None
    return {
        _snake_to_camel(f.name): _serialise_dataclass_value(getattr(obj, f.name))
        for f in dataclass_fields(obj)
    }


def _serialise_dataclass_value(value):
    """Recursively serialise nested extractor dataclasses and collections."""
    if hasattr(value, "__dataclass_fields__"):
        return _dataclass_to_camel_dict(value)
    if isinstance(value, (list, tuple)):
        return [_serialise_dataclass_value(item) for item in value]
    if isinstance(value, dict):
        return {
            key: _serialise_dataclass_value(item)
            for key, item in value.items()
        }
    return value


def _extract_targeted_regions(image) -> list[TextRegion]:
    height = image.shape[0]
    crop_top = int(height * TARGETED_CROP_TOP_RATIO)
    if height <= crop_top:
        return []

    targeted_regions = run_ocr(image[crop_top:, :])
    return _offset_regions(targeted_regions, y_offset=crop_top)


def _offset_regions(regions: list[TextRegion], *, x_offset: int = 0, y_offset: int = 0) -> list[TextRegion]:
    offset_regions: list[TextRegion] = []
    for region in regions:
        bbox = [[point[0] + x_offset, point[1] + y_offset] for point in region.bbox]
        offset_regions.append(TextRegion(text=region.text, bbox=bbox, confidence=region.confidence))
    return offset_regions


def _candidate_score(mrz: MRZResult | None, regions: list[TextRegion]) -> tuple:

    return (
        bool(mrz and mrz.overall_checksum_valid),
        bool(mrz and "MRZ_NAME_PADDING_NOISE" not in mrz.errors),
        validate(mrz, regions).confidence,
        mrz is not None,
    )


def _has_meaningful_fields(fields: PassportFields) -> bool:
    return any(
        value is not None
        for value in (
            fields.surname,
            fields.given_names,
            fields.passport_number,
            fields.nationality,
            fields.date_of_birth,
            fields.expiry_date,
        )
    )


def _build_fields(
    mrz: MRZResult | None,
    regions: list[TextRegion],
) -> PassportFields:
    fields = PassportFields()

    if mrz:
        fields.surname = mrz.surname.value
        fields.given_names = mrz.given_names.value
        fields.passport_number = mrz.passport_number.value
        fields.nationality = mrz.nationality.value
        fields.date_of_birth = mrz.date_of_birth.value
        fields.sex = mrz.sex.value
        fields.expiry_date = mrz.expiry_date.value
        fields.country_code = mrz.country_code.value

    if fields.surname and fields.given_names:
        fields.full_name = f"{fields.given_names} {fields.surname}"
    elif fields.surname:
        fields.full_name = fields.surname

    fields.issue_date = _extract_visual_field(
        regions,
        ["DATE OF ISSUE", "ISSUE DATE", "ISSUED", "DÉLIVRANCE", "DELIVRANCE"],
    )
    issued = full_date(fields.issue_date or "")
    if (issued is None or issued > date.today()
            or not (fields.date_of_birth or "") < issued.isoformat() < (fields.expiry_date or "9999")):
        fields.issue_date = None
    fields.place_of_birth = _extract_visual_field(
        regions,
        ["PLACE OF BIRTH", "BIRTHPLACE", "LIEU DE NAISSANCE"],
    )
    return fields


def _extract_visual_field(
    regions: list[TextRegion],
    labels: list[str],
) -> str | None:
    label_region = find_visual_field(regions, labels)
    if label_region is None:
        return None
    # The same label in a second language, on a line of its own, is no value.
    others = [region for region in regions if region is label_region or not names_field(region.text, labels)]
    value_region = find_visual_value_near(others, label_region)
    if value_region is None or has_own_label(regions, label_region, value_region, labels):
        return None
    return value_region.text.strip()
