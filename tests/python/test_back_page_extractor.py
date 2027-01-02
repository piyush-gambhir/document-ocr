"""Tests for the bilingual back-page field extractor."""

import pytest

from core.back_page_extractor import _extract_old_passport_row, extract_back_page
from core.ocr_engine import TextRegion
from document_samples import _bbox


def _r(text, x1, y1, x2, y2, conf=1.0):
    return TextRegion(text=text, bbox=_bbox(x1, y1, x2, y2), confidence=conf)


def _indian_back_page_regions():
    return [

        _r("fe /", 76, 123, 309, 148, conf=0.55),
        _r("of Father / Legal Guardian", 374, 126, 581, 151, conf=0.98),
        _r("CHANDRAVEER NAYAR", 60, 152, 343, 184),


        _r("/ Name of Mother", 71, 193, 308, 217, conf=0.88),
        _r("SAVITRI NAYAR", 56, 219, 278, 249),


        _r("y/ Name of Spouse", 70, 258, 366, 286, conf=0.77),
        _r("ASHA NAYAR", 53, 283, 229, 320, conf=0.99),


        _r("qem / Address", 67, 324, 183, 350, conf=0.87),
        _r("AB-12/3,SAMPLE NO.10,EXAMPLE AREA LANE.", 49, 347, 699, 391, conf=0.98),
        _r("NEW EXAMPLE NAGAR,DELHI", 51, 409, 436, 448),
        _r("PIN:110001,DELHI,INDIA", 51, 470, 424, 510),



        _r("god qeaie  i ae ger on  a fa o", 68, 523, 451, 548, conf=0.55),
        _r("tard / Old Passport No. with Date and Place of Issua",
           439, 523, 869, 556, conf=0.92),
        _r("H1234567", 52, 543, 191, 576, conf=0.99),
        _r("01/02/2010", 286, 544, 458, 580),
        _r("DELHI", 617, 553, 705, 582),


        _r("./ File No.", 67, 584, 210, 610, conf=0.89),
        _r("DL1234567890123", 52, 614, 304, 643),
    ]


class TestIndianBackPageExtraction:
    def test_extracts_relatives_through_bilingual_labels(self):
        fields = extract_back_page(_indian_back_page_regions())
        assert fields.father_name == "CHANDRAVEER NAYAR"
        assert fields.mother_name == "SAVITRI NAYAR"
        assert fields.spouse_name == "ASHA NAYAR"

    def test_address_excludes_hindi_label_noise_and_stops_at_old_passport_row(self):
        fields = extract_back_page(_indian_back_page_regions())
        assert fields.address is not None

        assert "AB-12/3" in fields.address
        assert "NEW EXAMPLE NAGAR" in fields.address
        assert "PIN:110001" in fields.address

        assert "god qeaie" not in fields.address.lower()

        assert "H1234567" not in fields.address
        assert "01/02/2010" not in fields.address

        assert fields.pincode == "110001"

    def test_extracts_old_passport_row_three_columns(self):
        fields = extract_back_page(_indian_back_page_regions())


        assert fields.old_passport_number == "H1234567"
        assert fields.old_passport_date_of_issue == "01/02/2010"
        assert fields.old_passport_place_of_issue == "DELHI"

    def test_extracts_file_number(self):
        fields = extract_back_page(_indian_back_page_regions())
        assert fields.file_number == "DL1234567890123"

    def test_extracts_state_and_city_from_comma_tokenized_address(self):
        fields = extract_back_page(_indian_back_page_regions())
        assert fields.state == "Delhi"

        assert fields.city == "NEW EXAMPLE NAGAR"


class TestOldPassportRowExtractor:
    def test_does_not_misclassify_file_number_as_passport_number(self):
        """Critical: re.search would slice 'L1234567' out of 'DL1234567890123'.
        re.fullmatch must require an exact 8-char passport-number shape."""


        regions = [
            _r("Old Passport No. with Date and Place of Issue",
               400, 100, 900, 130, conf=0.9),
            _r("DL1234567890123", 50, 140, 300, 170),
        ]
        label = regions[0]
        pp_no, doi, poi = _extract_old_passport_row(regions, label)
        assert pp_no is None
        assert doi is None
        assert poi is None

    def test_returns_none_for_no_renewal_row(self):
        """If there's nothing under the label, all three values are None."""
        regions = [
            _r("Old Passport No. with Date and Place of Issue",
               400, 100, 900, 130, conf=0.9),
        ]
        pp_no, doi, poi = _extract_old_passport_row(regions, regions[0])
        assert pp_no is None
        assert doi is None
        assert poi is None


def test_pin_prefix_in_city_name_is_preserved():
    from core.back_page_extractor import _scan_state_and_city_from_tokens

    assert _scan_state_and_city_from_tokens("PINDWARA, Rajasthan") == ("Rajasthan", "PINDWARA")


def test_empty_field_does_not_take_the_value_of_the_next_label():
    regions = [_r('Name of Mother', 40, 100, 300, 124), _r('Name of Spouse', 40, 135, 300, 159),
               _r('RAVI SHARMA', 40, 165, 300, 189)]
    fields = extract_back_page(regions)
    assert (fields.mother_name, fields.spouse_name) == (None, 'RAVI SHARMA')


@pytest.mark.parametrize('misread', ['m/Addres', '12 MADE UP LANE', 'Addr', 'Addre', 'Adress', 'Fie No', 'Name of Spou'])
def test_misread_label_or_address_is_no_name(misread):
    regions = [_r('Name of Spouse', 40, 165, 300, 189), _r(misread, 40, 200, 300, 224)]
    assert extract_back_page(regions).spouse_name is None


def test_file_number_is_not_taken_for_the_old_passport_number():
    regions = [_r('Old Passport No. with Date and Place of Issue', 40, 100, 600, 124),
               _r('File No.', 40, 140, 200, 164), _r('MH2990216026156', 40, 170, 300, 194)]
    fields = extract_back_page(regions)
    assert (fields.old_passport_number, fields.file_number) == (None, 'MH2990216026156')


def test_old_passport_label_on_two_lines_keeps_its_number():
    regions = [_r('Old Passport No. with Date', 40, 100, 400, 124), _r('and Place of Issue', 40, 128, 300, 152),
               _r('K7654321', 40, 158, 200, 182)]
    assert extract_back_page(regions).old_passport_number == 'K7654321'


@pytest.mark.parametrize('name', ['ADDYA DAS', 'NAMITA RAO', 'DATTA', 'FILIP', 'LEGHARI'])
def test_short_names_are_no_labels(name):
    regions = [_r('Name of Spouse', 40, 165, 300, 189), _r(name, 40, 200, 300, 224)]
    assert extract_back_page(regions).spouse_name == name
