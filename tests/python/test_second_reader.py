"""The optional second reader for code lines. FastMRZ itself is not needed here; all people are made up."""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

import core.pipeline as pipeline
from core import second_reader
from core.passport_names import spellings
from core.preprocessor import ImageQualityError, PreprocessResult
from passport_pages import name_line, number_line, page, text, without

LINE, NUMBERS = name_line('SHARMA', 'ANITA'), number_line()
LOST = without(LINE, 'ANITA') + '<'            # a letter lost, but 44 characters long
IMAGE = np.zeros((1000, 900, 3), np.uint8)


class Reader:
    def __init__(self, *lines, error=None, confidence=0.97, kind='TD3'):
        self.lines, self.error, self.confidence, self.kind, self.images = lines, error, confidence, kind, []

    def read(self, image, kind, *, strict):
        assert kind == 'numpy' and strict
        self.images.append(image)
        if self.error:
            raise self.error
        return SimpleNamespace(mrz_type=self.kind, lines=self.lines, confidence=self.confidence) if self.lines else None


@pytest.fixture
def scan(monkeypatch):
    def run(regions, reader, *, enabled=True, blurry=False, original=lambda _: 'the image as sent'):
        def prepare(_, blur_threshold=80):
            if blurry and blur_threshold:
                raise ImageQualityError('IMAGE_TOO_BLURRY')
            return PreprocessResult(IMAGE)

        monkeypatch.setenv(second_reader.READER_ENV, 'fastmrz' if enabled else '')
        monkeypatch.setattr(second_reader, '_reader', reader)
        monkeypatch.setattr(pipeline, 'preprocess', prepare)
        monkeypatch.setattr(pipeline, '_load_image', original)
        monkeypatch.setattr(pipeline, '_extract_targeted_regions', lambda _: [r for r in regions if r.bbox[0][1] > 450 and not blurry])
        for name in ('run_ocr', 'run_kyc_ocr'):
            monkeypatch.setattr(pipeline, name, lambda *_a, **_k: list(regions))
        for name in ('run_line_ocr', 'run_band_ocr'):
            monkeypatch.setattr(pipeline, name, lambda *_a, **_k: [])
        return pipeline.scan(b'synthetic')
    return run


def names(result):
    return result.status, result.fields.surname, result.fields.given_names


def test_it_is_off_by_default(scan):
    reader = Reader(LINE, NUMBERS)
    result = scan(page('SHARMA', 'ANITA', lines=(LOST, NUMBERS)), reader, enabled=False)
    assert names(result) == ('success', 'SHARMA', 'NITA')
    assert not reader.images


@pytest.mark.parametrize('first', [LINE, LOST])
def test_second_reader_decides_with_the_first_or_with_the_page(scan, first):
    reader = Reader(LINE, NUMBERS)
    result = scan(page('SHARMA', 'ANITA', lines=(first, NUMBERS)), reader)
    assert names(result) == ('success', 'SHARMA', 'ANITA')
    assert 'SECOND_READER_CONFIRMED' in result.warnings
    assert reader.images == ['the image as sent']


def joined(line):
    return line.replace('ANITA<PRIYA', 'ANITAPRIYA') + '<'


TWO_NAMES = name_line('SHARMA', 'ANITA PRIYA')
NOISY = 'P<INDSHARMA<<ANITA<<C<<<<<C<CC<<<<<<CCC<<<<<'[:44]
S_AS_8 = number_line('81234567', 'GBR')


@pytest.mark.parametrize('regions, first, second', [
    (page('SHARMA', 'ANITA'), (LOST, NUMBERS), (LOST, NUMBERS)),                       # both lost the same letter
    (page('SHARMA', None), (LOST, NUMBERS), (LINE, NUMBERS)),                          # they differ, page is silent
    (page('SHARMA', 'ANITA'), (LINE, NUMBERS), (LOST, NUMBERS)),                       # the page backs the first only
    (page('LUTHRA', 'IOBAL'), (name_line('LUTHRA', 'IOBAL'), NUMBERS),                 # Q read as O, line and page
     (name_line('LUTHRA', 'IQBAL'), NUMBERS)),
    (page('SHARMA', 'ANITA', number='KS234567'),                                       # both read S as 8
     (LINE, number_line('K8234567')), (LINE, number_line('K8234567'))),
    (page('SHARMA', 'ANITA', country='GBR', number='81234567'),                        # S as 8, line and page
     (name_line('SHARMA', 'ANITA', 'GBR'), S_AS_8), (name_line('SHARMA', 'ANITA', 'GBR'), number_line('S1234567', 'GBR'))),
    (page('SHARMA', 'ANITA PRIYA'), (TWO_NAMES, NUMBERS), (joined(TWO_NAMES), NUMBERS)),
    (page('SHARMA', 'ANITA PRIYA'), (joined(TWO_NAMES), NUMBERS), (joined(TWO_NAMES), NUMBERS)),
    (page('SHARMA', 'ANITAPRIYA'), (TWO_NAMES, NUMBERS), (joined(TWO_NAMES), NUMBERS)),    # the page lost the space too
    (page('SHARMA', None), (LINE, NUMBERS), (name_line('SHARMA', ''), NUMBERS)),       # one of them has no given names
    (page(None, 'ANITA'), (LINE, NUMBERS), (name_line('', 'ANITA'), NUMBERS)),         # one of them has no surname
    (page('SHARMA', 'ANITA', labels=False), (name_line('SHARMA ANITA', ''), NUMBERS),  # joined, and no label was read
     (name_line('SHARMA ANITA', ''), NUMBERS)),
    (page('SHARMA', None), (NOISY, NUMBERS), (NOISY, NUMBERS)),                        # "<" read as C
    (page('SHARMA', 'RAVINDRA'), (name_line('SHARMA', 'RAVI'), NUMBERS),               # noise does not fill the line
     (name_line('SHARMA', 'RAVI')[:43] + 'K', NUMBERS)),
    (page('SHARMA', 'ANITA'), (name_line('SHARMA', ''), NUMBERS), (name_line('SHARMA', ''), NUMBERS)),
    (page('SHARMA', 'RAVI DAS'), (name_line('SHARMA', 'RAVI'), NUMBERS), (name_line('SHARMA', 'RAVI'), NUMBERS)),
    (page('SHARMA', 'ANITA'), (LOST, NUMBERS), (LOST[:43] + 'K', NUMBERS)),            # noise at the end is not a full line
    (page('SHARMA', 'ANITA', others=[('Surname, Name', 'SHARMA ANITA')]),              # "<<" lost, a visa prints both
     (name_line('SHARMA ANITA', ''), NUMBERS), (name_line('SHARMA ANITA', ''), NUMBERS)),
    (page('SHARMA', 'ANTTA', others=[('Address', 'NITA')]), (LINE, NUMBERS), (LOST, NUMBERS)),    # the label decides
])
def test_disagreement_is_held_for_a_person(scan, regions, first, second):
    result = scan(regions + page(lines=first)[-2:], Reader(*second))
    assert (result.status, result.errors) == ('failure', ['SECOND_READER_DISAGREES'])


@pytest.mark.parametrize('enabled', [False, True])
def test_disputed_name_is_not_offered_as_low_confidence(scan, enabled):
    unsure = page('GUPTA', None, others=[('Date of Birth', '01/01/1901'), ('Date of Expiry', '01/01/1901')], lines=(LINE, NUMBERS))
    regions = [replace(region, confidence=0.5) for region in unsure]
    result = scan(regions, Reader(name_line('SHARMA', 'AMITA'), NUMBERS), enabled=enabled)
    assert (result.status, result.low_confidence, 'SECOND_READER_DISAGREES' in result.errors) == ('failure', not enabled, enabled)


@pytest.mark.parametrize('second', [
    (LINE, number_line(born='900522')), (LINE, number_line(expiry='310412')), (LINE, number_line(sex='M')),
    (LINE, number_line('K7654321')), (name_line('SHARMA', 'ANITA', 'GBR'), number_line(nationality='GBR')),
])
def test_readers_have_to_agree_on_everything_the_page_does_not_settle(scan, second):
    regions = page('SHARMA', 'ANITA', number='', others=[('Country', 'GBR')], lines=(LINE, NUMBERS))
    assert scan(regions, Reader(LINE, NUMBERS)).status == 'success'
    assert scan(regions, Reader(*second)).errors == ['SECOND_READER_DISAGREES']


@pytest.mark.parametrize('label, printed, accepted', [
    ('Sex', 'F', True), ('Sex / Sexe', 'F/F', True), ('Sex', 'Female', True), ('Sex', 'PUNE', True), ('Sex', None, True),
    ('Sex', 'M', False), ('Sex / Sexe', 'M / M', False),
])
def test_alone_it_may_not_contradict_the_printed_sex(scan, label, printed, accepted):
    regions = page('SHARMA', 'ANITA') + [text(label, 700, 200)] + ([text(printed, 700, 230)] if printed else [])
    assert (scan(regions, Reader(LINE, NUMBERS)).status == 'success') is accepted


@pytest.mark.parametrize('kind, line', [('MRVA', LINE), ('TD3', 'V' + LINE[1:])])
def test_visa_is_not_taken_for_a_passport(scan, kind, line):
    assert scan(page('SHARMA', 'ANITA'), Reader(line, NUMBERS, kind=kind)).status != 'success'


def test_when_the_time_is_up_only_accepted_fronts_are_checked(scan, monkeypatch):
    monkeypatch.setenv('DOCUMENT_OCR_RECOVERY_BUDGET_SECONDS', '0')
    reader = Reader(LINE, NUMBERS)
    assert scan(page('SHARMA', 'ANITA'), reader).status != 'success'
    assert not reader.images
    assert 'SECOND_READER_CONFIRMED' in scan(page('SHARMA', 'ANITA', lines=(LINE, NUMBERS)), reader).warnings


def test_pdf_page_is_read_from_its_picture(scan, monkeypatch):
    monkeypatch.setattr(pipeline, 'input_bytes', lambda _: b'%PDF-')
    monkeypatch.setattr(pipeline, 'pdf_pages', lambda *_a, **_k: [SimpleNamespace(image=IMAGE, regions=[], total=1)])
    reader = Reader(LINE, NUMBERS)
    result = scan(page('SHARMA', 'ANITA', lines=(LOST, NUMBERS)), reader)
    assert names(result) == ('success', 'SHARMA', 'ANITA')
    assert len(reader.images) == 1 and reader.images[0].shape == IMAGE.shape


@pytest.mark.parametrize('surname, accepted', [(None, True), ('IND', True), ('KUMAR', False), ('SEN', False), ('PAN', False)])
def test_missing_surname_is_taken_only_from_a_page_without_one(scan, surname, accepted):
    lines = name_line('', 'RAVI'), NUMBERS
    result = scan(page(surname, 'RAVI', lines=lines), Reader(*lines))
    assert (result.status == 'success') is accepted
    if accepted:
        assert (result.fields.surname, result.fields.full_name) == (None, 'RAVI')


def relabel(regions, texts):
    return [replace(region, text=texts.get(region.text, region.text)) for region in regions]


@pytest.mark.parametrize('surname, texts, accepted', [
    (None, {'Given Name(s)': 'GivenName(s)'}, True),                                   # a label without spaces is no surname
    (None, {'Given Name(s)': 'fe /GivenName(s)'}, True),
    (None, {'Given Name(s)': 'FirstName'}, True),
    (None, {'Surname': 'Surname / Nom'}, True),
    ('KUMAR', {'Given Name(s)': 'GivenName(s)'}, False),                               # a surname is still one
    (None, {'Given Name(s)': 'GivenName(s)', 'Surname': 'Surname KUMAR'}, False),      # also next to its label
    (None, {'Surname': 'Surname: KUMAR'}, False),
    (None, {'Surname': 'Family Name KUMAR'}, False),
    (None, {'Surname': 'LAST NAME KUMAR'}, False),
])
def test_surname_field_is_blank_when_the_next_label_follows(scan, surname, texts, accepted):
    lines = name_line('', 'RAVI'), NUMBERS
    regions = relabel(page(surname, 'RAVI'), texts)
    assert (scan(regions + page(lines=lines)[-2:], Reader(*lines)).status == 'success') is accepted


def test_label_without_spaces_needs_both_readers(scan):
    regions = relabel(page(None, 'RAVI'), {'Given Name(s)': 'GivenName(s)'})
    assert scan(regions, Reader(name_line('', 'RAVI'), NUMBERS)).status != 'success'


@pytest.mark.parametrize('texts', [
    {'Given Name(s)': 'GivenName(s)', 'Remarks': 'Given Name(s): NITA'}, {'Given Name(s)': 'Given Name(s) NITA', 'Remarks': 'x'},
])
def test_name_inside_a_longer_text_confirms_nothing(scan, texts):
    regions = relabel(page('SHARMA', 'ANITA', others=[('Remarks', 'x')], lines=(LINE, NUMBERS)), texts)
    assert scan(regions, Reader(LOST, NUMBERS)).errors == ['SECOND_READER_DISAGREES']


@pytest.mark.parametrize('code, texts, accepted', [
    ('IND', ['2. Type P IND INDIAN 21 05'], True),                                     # a word of a longer text
    ('IND', ['REPUBLIC OF INDIA'], True),                                              # the country's name
    ('IRN', ['ISLAMIC REPUBLIC OF IRAN'], True),
    ('IRN', ['IRN', 'VISA IRQ 2'], True),                                              # a text of its own settles it
    ('IND', ['INDIAN', 'INDIGO 7', 'P IND1'], False),                                  # part of another word
    ('AND', ['Date and Place'], False),
    ('IRQ', ['P IRN IRANIAN'], False),                                                 # a code one letter away
    ('IRQ', ['P IRN IRANIAN', 'VISA IRQ 2'], False),                                   # both are printed
    ('IRQ', ['REPUBLIC OF IRAQ', 'ISLAMIC REPUBLIC OF IRAN'], False),
    ('IRQ', ['IRN', 'VISA IRQ 2'], False),
    ('IDN', ['P IDN 3', 'REPUBLIC OF INDIA'], False),
    ('GBR', ['P GBR 3', 'UNITED KINGDOM'], False),                                     # GBN and GBO are not printed
])
def test_country_the_first_reader_misread_has_to_be_clear_on_the_page(scan, code, texts, accepted):
    first = name_line('SHARMA', 'ANITA', code), number_line(nationality='ZN0')
    regions = page('SHARMA', 'ANITA', country='x') + [text(value, 40, 420 + 40 * index) for index, value in enumerate(texts)]
    second = name_line('SHARMA', 'ANITA', code), number_line(nationality=code)
    assert (scan(regions + page(lines=first)[-2:], Reader(*second)).status == 'success') is accepted
    if code not in texts:
        assert scan(regions, Reader(*second)).status != 'success'                      # not for FastMRZ alone


def test_another_known_country_read_by_the_first_reader_is_no_misreading(scan):
    first = name_line('SHARMA', 'ANITA', 'IDN'), number_line(nationality='ZN0')
    regions = page('SHARMA', 'ANITA', country='x', others=[('Type', 'P IND 3')], lines=first)
    assert scan(regions, Reader(LINE, NUMBERS)).status != 'success'


def test_missing_surname_without_its_label_needs_both_readers(scan):
    lines = name_line('', 'RAVI'), NUMBERS
    regions = [region for region in page(None, 'RAVI', others=[('Sex', 'F')]) if region.text != 'Surname']
    assert scan(regions + page(lines=lines)[-2:], Reader(*lines)).status == 'success'
    assert scan(regions, Reader(*lines)).status != 'success'


@pytest.mark.parametrize('printed, line', [('BJØRN', 'BJORN'), ('BJØRN', 'BJOERN'), ('José', 'JOSE'), ("O'NEIL", 'ONEIL'),
                                           ('ANNE-MARIE', 'ANNE MARIE'), ('ŁUCJA', 'LUCJA')])
def test_printed_names_are_compared_in_the_spelling_of_the_code_line(printed, line):
    assert line in spellings(printed)
    assert not spellings('KUMAR1') and not spellings('KUMAR|')


def test_it_fills_in_a_front_without_a_code_line(scan):
    result = scan(page('SHARMA', 'ANITA'), Reader(LINE, NUMBERS))
    assert names(result) == ('success', 'SHARMA', 'ANITA')
    assert (result.document_type, result.mrz_valid, result.mrz_raw) == ('passport', True, (LINE, NUMBERS))
    assert 'MRZ_NOT_DETECTED' not in result.warnings


def test_it_warns_when_the_page_prints_another_date(scan):
    result = scan(page('SHARMA', 'ANITA', others=[('Date of Birth', '03/11/1971')]), Reader(LINE, NUMBERS))
    assert (result.status, 'DOB_MISMATCH' in result.warnings) == ('success', True)


@pytest.mark.parametrize('regions, lines', [
    (page('SHARMA', 'ANITA'), (LOST, NUMBERS)),
    (page('SHARMA', None), (LINE, NUMBERS)),
    (page('SHARMA', 'ANITA'), (LINE, NUMBERS[:-1] + '9')),
    (page('SHARMA', 'KUMAR1'), (name_line('SHARMA', 'KUMARI'), NUMBERS)),
    (page('KARIMI', 'SARA', country='IRN'), (name_line('KARIMI', 'SARA', 'IRQ'), number_line(nationality='IRQ'))),
    (page('NAIR', 'ANITA', others=[('Visa', 'IDN')]), (name_line('NAIR', 'ANITA', 'IDN'), NUMBERS)),
    (page('SHARMA', 'ANITA'), (LINE, number_line(born='901332'))),                     # valid check digit, no such day
    (page('SHARMA', 'ANITA'), (name_line('SHARMA', ''), NUMBERS)),                     # the given names are lost
    (page('SHARMA', 'ANITA', number='M7654321'), (LINE, NUMBERS)),                     # the page prints another number
    (page('SHARMA', 'ANITA', number='KA234561'), (LINE, number_line('K4234567'))),     # two letters misread, both check digits hold
    (page(None, None), (name_line('', ''), NUMBERS)),                                  # no name at all
])
def test_alone_it_needs_the_page_and_valid_checks(scan, regions, lines):
    assert scan(regions, Reader(*lines)).status != 'success'


def test_it_has_to_be_sure(scan):
    assert scan(page('SHARMA', 'ANITA'), Reader(LINE, NUMBERS, confidence=0.69)).status != 'success'


@pytest.mark.parametrize('given, accepted', [('ANITA', True), (None, False)])
def test_blurry_front_needs_both_the_second_reader_and_printed_names(scan, given, accepted):
    regions = page('SHARMA', given, lines=(LINE, NUMBERS))
    result = scan(regions, Reader(LINE, NUMBERS), blurry=True)
    assert (result.status, result.errors) == (('success', []) if accepted else ('failure', ['IMAGE_TOO_BLURRY']))
    assert scan(regions, None, enabled=False, blurry=True).errors == ['IMAGE_TOO_BLURRY']


def test_space_missing_on_the_page_does_not_outweigh_two_readers(scan):
    lines = name_line('SHARMA', 'RAVI ILA'), NUMBERS
    assert names(scan(page('SHARMA', 'RAVIILA', lines=lines), Reader(*lines))) == ('success', 'SHARMA', 'RAVI ILA')


def test_unsure_place_and_date_on_a_blurry_front_are_left_empty(scan):
    regions = [replace(region, confidence=0.31) if region.text in ('PUNF', '18/04/2020') else region
               for region in page('SHARMA', 'ANITA', others=[('Place of Birth', 'PUNF'), ('Date of Issue', '18/04/2020')])]
    fields = scan(regions, Reader(LINE, NUMBERS), blurry=True).fields
    assert (fields.given_names, fields.place_of_birth, fields.issue_date) == ('ANITA', None, None)
    fields = scan(regions, Reader(LINE, NUMBERS)).fields
    assert (fields.place_of_birth, fields.issue_date) == ('PUNF', '18/04/2020')


def test_name_cut_off_by_the_line_length_is_no_disagreement(scan):
    line, numbers = name_line('WICKRAMASINGHE', 'ANUSHKA DILHANI SAMANTHA', 'LKA'), number_line(nationality='LKA')
    assert not line.endswith('<')
    result = scan(page('WICKRAMASINGHE', 'ANUSHKA DILHANI SAMANTHA', country='LKA', lines=(line, numbers)),
                  Reader(line, numbers))
    assert names(result) == ('success', 'WICKRAMASINGHE', 'ANUSHKA DILHANI SAMANTH')


@pytest.mark.parametrize('reader', [Reader(), Reader('X', 'Y'), Reader(LINE, NUMBERS, confidence=0.5)])
def test_names_need_the_page_when_it_finds_no_code_line(scan, reader):
    assert names(scan(page('SHARMA', 'ANITA', lines=(LINE, NUMBERS)), reader)) == ('success', 'SHARMA', 'ANITA')
    result = scan(page('SHARMA', 'ANITA', lines=(LOST, NUMBERS)), reader)
    assert (result.status, result.errors) == ('failure', ['NAME_NOT_CONFIRMED'])


def test_failure_keeps_the_first_result(scan, caplog):
    result = scan(page('SHARMA', None, lines=(LINE, NUMBERS)), Reader(error=RuntimeError('ANITA SHARMA')))
    assert names(result) == ('success', 'SHARMA', 'ANITA')
    assert 'SECOND_READER_CONFIRMED' not in result.warnings
    assert 'ANITA' not in caplog.text


def test_unreadable_original_keeps_the_first_result(scan, monkeypatch):
    def fail(_):
        raise ImageQualityError('INVALID_IMAGE')
    monkeypatch.setattr(pipeline.second_reader, 'read_code_line', Mock(side_effect=AssertionError))
    regions = page('SHARMA', 'ANITA', lines=(LINE, NUMBERS))
    assert names(scan(regions, None, original=fail)) == ('success', 'SHARMA', 'ANITA')


def test_parallel_scans_load_it_once(monkeypatch):
    loaded = []

    class SlowReader:
        def __init__(self):
            loaded.append(self)
            time.sleep(0.05)

    monkeypatch.setitem(sys.modules, 'fastmrz', SimpleNamespace(FastMRZ=SlowReader))
    monkeypatch.setattr(second_reader, '_reader', None)
    with ThreadPoolExecutor(4) as pool:
        assert len({id(reader) for reader in pool.map(lambda _: second_reader._fastmrz(), range(4))}) == 1
    assert len(loaded) == 1


def test_missing_package_keeps_the_first_result(scan, monkeypatch):
    monkeypatch.setitem(sys.modules, 'fastmrz', None)
    assert names(scan(page('SHARMA', None, lines=(LINE, NUMBERS)), None)) == ('success', 'SHARMA', 'ANITA')


def test_back_pages_are_not_read_again(scan):
    back = [text('Name of Father', 40, 500), text('RAMESH SHARMA', 40, 535), text('Name of Mother', 40, 600),
            text('SUNITA SHARMA', 40, 635), text('Address', 40, 700), text('12 MADE UP LANE', 40, 735)]
    reader = Reader(LINE, NUMBERS)
    assert scan(back, reader).page_type == 'passport_non_biodata'
    assert not reader.images
