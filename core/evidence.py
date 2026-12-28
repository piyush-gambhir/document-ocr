"""Conservative links from returned values to source text; never invent boxes."""
from __future__ import annotations

import re
from dataclasses import fields

from .mrz_parser import _apply_digit_corrections, _clean_mrz_text, _pad_to_44
from .ocr_engine import TextRegion


def camel(name: str) -> str:
    parts = name.split('_')
    return parts[0] + ''.join(p.title() for p in parts[1:])


def document_fields(result) -> dict:
    if result.document_fields is not None:
        return result.document_fields
    output = {}
    for attr in ('fields', 'back_page_fields', 'pan_fields', 'aadhaar_fields',
                 'driving_licence_fields', 'voter_id_fields', 'nrega_job_card_fields', 'npr_letter_fields'):
        block = getattr(result, attr, None)
        if block is not None:
            output.update({f.name: getattr(block, f.name) for f in fields(block)})
    return output


def _norm(value: str) -> str:
    return ''.join(c for c in value.casefold() if c.isalnum())


def field_evidence(values: dict, regions: list[TextRegion], *, source: str = 'ocr', mrz_raw=None) -> dict:
    evidence = {}
    mrz_lines = {}
    if mrz_raw:
        for index, region in enumerate(regions):
            line = _pad_to_44(_clean_mrz_text(region.text))
            if line == mrz_raw[0]:
                mrz_lines[index] = {'surname', 'given_names', 'full_name', 'country_code'}
            elif _apply_digit_corrections(line) == mrz_raw[1]:
                mrz_lines[index] = {'passport_number', 'nationality', 'date_of_birth', 'sex', 'expiry_date'}
    for key, value in values.items():
        if not isinstance(value, (str, int)) or not str(value).strip():
            continue
        needle = _norm(str(value))
        hits = []
        for index, region in enumerate(regions):
            is_mrz = index in mrz_lines
            date = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', str(value))
            match = needle in _norm(region.text)
            if date:
                y, m, d = date.groups()
                match |= any(x in _norm(region.text) for x in (d+m+y, m+d+y))
            if is_mrz:
                match = key in mrz_lines[index]
            if match and (len(needle) > 1 or is_mrz):
                hits.append({'text': region.text, 'bbox': region.bbox,
                             'source': 'mrz' if is_mrz else source, 'confidence': region.confidence})
        if hits:
            evidence[key] = hits
    return evidence
