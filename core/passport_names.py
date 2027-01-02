"""Passport names as printed on the page, in the spelling that the code line uses."""
from __future__ import annotations

import re
import unicodedata

from .ocr_engine import TextRegion
from .validator import find_visual_field, find_visual_value_near

SURNAME_LABELS = ["SURNAME", "FAMILY NAME", "LAST NAME", "NOM"]
GIVEN_NAME_LABELS = ["GIVEN NAMES", "GIVEN NAME S", "GIVEN NAME", "FIRST NAME", "PRENOMS"]

# Letters without a plain form of their own. Countries write some of them in two ways: BJORN, BJOERN.
_ONE_LETTER = str.maketrans({"Ø": "O", "Æ": "AE", "Œ": "OE", "Ł": "L", "Đ": "D", "Þ": "TH"})
_TWO_LETTERS = str.maketrans({"Ø": "OE", "Ö": "OE", "Å": "AA", "Ä": "AE", "Ü": "UE", "Æ": "AE", "Œ": "OE",
                              "Ł": "L", "Đ": "D", "Þ": "TH"})


def spellings(text: str) -> set[str]:
    """How the code line can spell ``text``. Empty unless it is letters only: ``KUMAR1`` was misread."""
    found = set()
    for table in (_ONE_LETTER, _TWO_LETTERS):
        plain = unicodedata.normalize("NFC", text).upper().translate(table)
        plain = "".join(c for c in unicodedata.normalize("NFKD", plain) if not unicodedata.combining(c))
        name = " ".join(re.sub(r"[-.,:;/]", " ", re.sub(r"['’`]", "", plain)).split())
        if re.fullmatch(r"[A-Z ]+", name):
            found.add(name)
    return found


def printed_names(regions: list[TextRegion]) -> set[str]:
    """Each text on the page that can be a name, whole: ``RAVI DAS`` does not count as ``RAVI``."""
    return {name for region in regions for name in spellings(region.text)}


def printed_under(regions: list[TextRegion], labels: list[str]) -> str | None:
    label = find_visual_field(regions, labels)
    value = find_visual_value_near(regions, label) if label else None
    return value.text if value else None
