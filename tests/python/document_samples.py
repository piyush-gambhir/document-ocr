"""Synthetic document data for new-profile parser and real barcode tests."""

from core.mrz_parser import icao_check_digit
from core.ocr_engine import TextRegion


def _bbox(x1, y1, x2, y2):
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def _r(text, x1, y1, x2, y2, conf=0.95):
    return TextRegion(text=text, bbox=_bbox(x1, y1, x2, y2), confidence=conf)


def _aadhaar_front():
    return [
        _r("Government of India", 120, 20, 480, 50),
        _r("ANJALI VERMA", 120, 120, 360, 150),
        _r("DOB : 14/07/1994", 120, 160, 360, 188),
        _r("Female", 120, 196, 240, 224),
        _r("9998 8877 7669", 120, 260, 380, 292),
    ]


def _npr_regions():
    return [
        _r("OFFICE OF THE REGISTRAR GENERAL, INDIA", 40, 20, 620, 50),
        _r("NATIONAL POPULATION REGISTER", 120, 60, 540, 92),
        _r("Reference No: NPR/DL/2024/004217", 40, 120, 560, 148),
        _r("Name of Resident: ASHA VERMA", 40, 165, 500, 193),
        _r(
            "Address of Resident: 14, LAKE VIEW ROAD, NEW DELHI 110019",
            40,
            210,
            760,
            238,
        ),
        _r("Date of Issue: 14/03/2024", 40, 260, 420, 288),
    ]


def pdf_bytes(objects):
    size = len(objects) + 1
    data, offsets = b'%PDF-1.4\n', []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += b'%d 0 obj\n' % number + obj + b'\nendobj\n'
    start = len(data)
    data += b'xref\n0 %d\n0000000000 65535 f \n' % size + b''.join(b'%010d 00000 n \n' % offset for offset in offsets)
    return data + b'trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF' % (size, start)


def regions(*lines: str) -> list[TextRegion]:
    return [TextRegion(text, [[10, 40 * i], [500, 40 * i], [500, 40 * i + 25], [10, 40 * i + 25]], 0.97) for i, text in enumerate(lines)]


def aamva_payload(kind="DL", version=11, overrides=None, extra_subfile=True):
    elements = {
        "DAQ": "T64235789", "DCS": "SAMPLE", "DAC": "MICHAEL", "DAD": "JOHN",
        "DBB": "06062006", "DBA": "06062032", "DBD": "06062022", "DBC": "1",
        "DAG": "2300 WEST BROAD STREET", "DAI": "RICHMOND", "DAJ": "VA", "DAK": "023269000",
        "DCG": "USA", "DCA": "D", "DDE": "N", "DDF": "N", "DDG": "N",
    }
    elements.update(overrides or {})
    body = kind + "\n".join(key + value for key, value in elements.items() if value is not None) + "\r"
    extra = "ZVZVA01\r" if extra_subfile else ""
    count = 2 if extra else 1
    offset = 21 + 10 * count
    header = f"@\n\x1e\rANSI 636000{version:02d}00{count:02d}"
    directory = f"{kind}{offset:04d}{len(body):04d}"
    if extra:
        directory += f"ZV{offset + len(body):04d}{len(extra):04d}"
    return header + directory + body + extra


def td1_lines(kind="IP", issuer="USA", number="C12345678", optional="", birth="900315", expiry="300601", birth_country="USA"):
    first = kind + issuer + number.ljust(9, "<") + str(icao_check_digit(number.ljust(9, "<"))) + optional.ljust(15, "<")
    second = birth + str(icao_check_digit(birth)) + "F" + expiry + str(icao_check_digit(expiry)) + birth_country + "<" * 11
    second += str(icao_check_digit(first[5:30] + second[:7] + second[8:15] + second[18:29]))
    return [first, second, "SAMPLE<<ANNA<MARIA".ljust(30, "<")]


def visa_lines(width=44):


    return ["V<USASAMPLE<<ANNA<MARIA".ljust(width, "<"), "L898902C36USA7408122F1204159".ljust(width, "<")]
