"""Optional second reader for passport code lines, to check or replace the first.

Off by default. ``DOCUMENT_OCR_SECOND_READER=fastmrz`` turns it on, after
``pip install --no-deps -r requirements-second-reader.txt``. FastMRZ finds and
reads the lines with models of its own, so it rarely makes the same mistake.
The printed page was read by the first reader, so it can back the second reader
but not the first. Whatever goes wrong here, the scan keeps its first result.
"""
from __future__ import annotations

import logging
import os
import re
import threading

import numpy as np
import pycountry
from rapidfuzz.distance import OSA, Levenshtein

from .document_registry import MRZ_COUNTRY_CODES, is_known_mrz_country
from .mrz_parser import MRZResult, parse_mrz
from .ocr_engine import TextRegion
from .passport_names import GIVEN_NAME_LABELS, SURNAME_LABELS, printed_names, printed_under, spellings
from .validator import find_visual_field, validate

logger = logging.getLogger("document-ocr.second_reader")

READER_ENV = "DOCUMENT_OCR_SECOND_READER"
MIN_CONFIDENCE = 0.7
_lock = threading.Lock()
_reader = None


def enabled() -> bool:
    return os.getenv(READER_ENV, "").strip().lower() == "fastmrz"


def _fastmrz():
    global _reader
    with _lock:
        if _reader is None:
            from fastmrz import FastMRZ
            _reader = FastMRZ()
    return _reader


def parse_lines(lines) -> MRZResult | None:
    """Parse two complete code lines with the rules of the first reader."""
    return parse_mrz([TextRegion(line, [[0, y], [440, y], [440, y + 20], [0, y + 20]], 1.0)
                      for line, y in zip(lines, (0, 30))])


def read_code_line(image: np.ndarray) -> tuple[MRZResult | None, float] | None:
    """A complete, valid passport code line and its confidence; the line is None when there is none.

    Returns None when the reader is missing or failed. Strict mode: FastMRZ must
    not change characters to make a check digit pass.
    """
    try:
        reading = _fastmrz().read(image, "numpy", strict=True)
        if reading is None or reading.mrz_type != "TD3" or reading.confidence < MIN_CONFIDENCE:
            return None, 0.0
        mrz = parse_lines(reading.lines)
        if mrz is None or not mrz.overall_checksum_valid or validate(mrz, []).errors:
            return None, 0.0
        return mrz, float(reading.confidence)
    except Exception as exc:
        # The message can quote the document, so only the type is logged.
        logger.warning("second_reader_failed type=%s", type(exc).__name__)
        return None


def is_supported(first: MRZResult | None, second: MRZResult, regions: list[TextRegion]) -> bool:
    """True when ``second`` can be returned, False when a person has to look.

    Names and country codes need the first reader or the printed page behind them. The
    number, the dates and the sex may be read by ``second`` alone, as long as the first
    reader and the page do not say otherwise; the dates are not compared with the page.
    ``first`` is None when the first reader has no valid code line.
    """
    if first and any(getattr(first, name).value != getattr(second, name).value
                     for name in ("date_of_birth", "expiry_date", "sex")):
        return False
    return ((first is not None or _sex_supported(second, regions)) and _countries_supported(first, second, regions)
            and _number_supported(first, second, regions) and _names_supported(first, second, regions))


def names_are_printed(mrz: MRZResult, regions: list[TextRegion]) -> bool:
    """True when the page alone backs the names, for a code line that the second reader did not find."""
    return _names_supported(None, mrz, regions)


def _sex_supported(second, regions) -> bool:
    """The sex has no check digit, so the page may not print another one. It can print it twice: F/F."""
    printed = re.findall(r"[A-Z]+", (printed_under(regions, ["SEX"]) or "").upper())
    return {word[0] for word in printed if word in {"M", "F", "X", "MALE", "FEMALE"}} <= {second.sex.value}


def _countries_supported(first, second, regions) -> bool:
    """Country codes have no check digit, so one reader alone needs the page."""
    codes = second.country_code.value, second.nationality.value
    if first and (first.country_code.value, first.nationality.value) == codes:
        return True
    if first and not validate(first, []).errors:
        return False
    if codes[0] != codes[1]:
        return False
    if codes[0] in {region.text.strip(" .,:;/").upper() for region in regions}:
        return True
    # More is accepted only when the first reader has a valid line with a code that is no country. Not for
    # GBR: a British overseas nationality (GBN, GBO) is one letter away, and the page does not print it.
    return (first is not None and codes[0] != "GBR" and _country_is_clear(codes[0], regions) and not any(
        is_known_mrz_country(code) and code != codes[0] for code in (first.country_code.value, first.nationality.value)))


def _country_is_clear(code: str, regions) -> bool:
    """A longer text prints the code or the country's name, and nothing prints a look-alike (IRN, IRQ; IND, IDN)."""
    texts = [region.text for region in regions if "<" not in region.text]

    def printed(code: str) -> bool:
        country = pycountry.countries.get(alpha_3=code)
        name = re.escape(country.name.split(",")[0].upper()) if country else code
        # The code has to be in capitals: "and" is no Andorra.
        return any(re.search(rf"(?<![A-Za-z0-9]){code}(?![A-Za-z0-9])", text)
                   or re.search(rf"(?<!\w){name}(?!\w)", text.upper()) for text in texts)

    return printed(code) and not any(OSA.distance(other, code) == 1 and printed(other) for other in MRZ_COUNTRY_CODES)


def _number_supported(first, second, regions) -> bool:
    number = second.passport_number.value
    printed = {token for region in regions if "<" not in region.text
               for token in re.findall(r"[A-Z0-9]{6,9}", region.text.upper())}
    if number in printed:
        return True
    if first and first.passport_number.value != number:
        return False
    if first is None and any(_could_be(token, number) for token in printed):
        return False    # Nothing but this line has the number, and the page prints another one.
    # The check digit holds. Some letters and digits share one (S and 8), so the page may not say otherwise.
    return not any(len(token) == len(number) and Levenshtein.distance(token, number) == 1 for token in printed)


def _could_be(token: str, number: str) -> bool:
    """``token`` can be a passport number of the kind of ``number``: KA234561 and K4234567, but not a date."""
    return (len(token) == len(number) and token[0].isalpha() == number[0].isalpha()
            and sum(letter.isdigit() for letter in token) > len(token) / 2)


def _names_supported(first, second, regions) -> bool:
    surname, given = second.surname.value or "", second.given_names.value or ""
    if not (surname or given):
        return False
    noisy = "MRZ_NAME_PADDING_NOISE" in second.errors
    # The line ends at 44 characters, so the end of a long name can be missing.
    cut_off = not noisy and not second.raw_lines[0].endswith("<")
    # With one name only, the other one can be lost, or joined to it by a misread "<<".
    alone = first is None or noisy or not (surname and given)
    if surname:
        surname_supported = _name_supported(
            None if alone else first.surname.value, surname, regions, SURNAME_LABELS)
    else:
        surname_supported = not (first and first.surname.value) and _surname_is_blank(first, second, regions)
    if given:
        return surname_supported and _name_supported(
            None if alone else first.given_names.value, given, regions, GIVEN_NAME_LABELS, cut_off)
    # A line without given names may have lost them.
    printed = printed_under(regions, GIVEN_NAME_LABELS)
    return (surname_supported and not (first and first.given_names.value)
            and (printed is None or surname in spellings(printed)))


def _name_supported(first: str | None, second: str, regions, labels, cut_off: bool = False) -> bool:
    """Names have no check digit. Spaces count: ANITAPRIYA is not ANITA PRIYA."""
    if first and first != second and first.replace(" ", "") == second.replace(" ", ""):
        return False    # Page text often loses a space, so it cannot settle this.
    anywhere = printed_names(regions)
    under = spellings(printed_under(regions, labels) or "")
    if any(name == second or (cut_off and name.startswith(second)) for name in under or anywhere):
        return True
    if first != second:
        return False
    # Both read the same and the page does not show it. It may be silent, but not say something close to it.
    # Page text often loses a space, so RAVIILA does not speak against RAVI ILA.
    lost_space = {second[:i] + second[i + 1:] for i, letter in enumerate(second) if letter == " "}
    return not (any(Levenshtein.distance(name, second) == 1 for name in anywhere - lost_space)
                or any(f" {second} " in f" {name} " for name in under))


def _surname_is_blank(first, second, regions) -> bool:
    """The surname label has no value: at most this passport's own country code or the given names follow it.

    When the label was not found, both readers have to agree that there is no surname.
    """
    label = find_visual_field(regions, SURNAME_LABELS)
    if label is None:
        return first is not None
    if re.search(r"(?i:NAME)\W+[A-Z]{2}", label.text):    # label and surname in one text
        return False
    under = printed_under(regions, SURNAME_LABELS)
    if under is None or under.strip() == second.country_code.value or second.given_names.value in spellings(under):
        return True
    # The next label can lose its spaces: GivenName(s).
    return first is not None and re.search(r"(?i)(?:GIVEN|FIRST)NAME", under) is not None
