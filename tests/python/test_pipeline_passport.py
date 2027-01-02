"""Passport orchestration regressions with real parsing and synthetic OCR regions."""

from dataclasses import replace
from datetime import date, timedelta
from unittest.mock import Mock

import numpy as np
import pytest

import core.pipeline as pipeline
from core.ocr_engine import TextRegion
from core.preprocessor import PreprocessResult


def region(text, y):
    return TextRegion(text, [[40, y], [740, y], [740, y + 25], [40, y + 25]], 0.99)


def mrz_regions():
    return [
        region('P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<', 800),
        region('L898902C36UTO7408122F1204159ZE184226B<<<<<10', 850),
    ]


@pytest.fixture
def prepare(monkeypatch):
    image = np.zeros((1000, 800, 3), dtype=np.uint8)
    monkeypatch.setattr(pipeline, 'preprocess', lambda _: PreprocessResult(image))

    def install(probe, full):
        calls = []
        monkeypatch.setattr(pipeline, '_extract_targeted_regions', lambda _: probe)

        def read_full(_image, **_kwargs):
            calls.append('full')
            return full

        monkeypatch.setattr(pipeline, 'run_ocr', read_full)
        monkeypatch.setattr(pipeline, 'run_kyc_ocr', read_full)
        return calls

    return install


@pytest.mark.parametrize('printed, kept', [
    ('15/04/2002', True), ('15/042002', True), ('15 Apr 2002', True), ('15 MAI/MAY 2002', True), ('2002-04-15', True),
    ('15 AOÛT 2002', True), ('15 DÉC 2002', True), ('15 FÉV 2002', True), ('12 MAI 2002', True), ('7 JAN 2002', True),
    ('15 APR /AVR 02', True), ('14 JAN /JAN 99', True), ('05 4/APR 2002', True),     # United Kingdom, Canada, South Korea
    ('F', False), ('ISSUED 15/04/2002', False), ('15/04', False), ('5/04/2002', False), ('4/2002', False), ('31/04/2002', False), ('15/04/02', False),
    ('15 APR', False), ('APR 2002', False), ('31 APR 02', False), ('15 APR 12', False),
    ('12/08/1974', False),     # the day of birth
    ('15/04/2012', False),     # the day of expiry
])
def test_issue_date_is_complete_and_between_birth_and_expiry(prepare, printed, kept):
    prepare(mrz_regions(), [region('Date of Issue', 300), region(printed, 330), *mrz_regions()])
    result = pipeline.scan(b'synthetic')
    assert (result.status, result.fields.issue_date) == ('success', printed if kept else None)


@pytest.mark.parametrize('days, kept', [(0, True), (1, False)])
def test_issue_date_is_not_in_the_future(days, kept):
    printed = (date.today() + timedelta(days)).strftime('%d/%m/%Y')
    fields = pipeline._build_fields(None, [region('Date of Issue', 300), region(printed, 330)])
    assert fields.issue_date == (printed if kept else None)


def test_valid_cropped_mrz_still_extracts_fields_above_crop(prepare):
    full = [region('Place of Birth', 40), region('STOCKHOLM', 75),
            region('Date of Issue', 140), region('15/04/2002', 175), *mrz_regions()]
    calls = prepare(mrz_regions(), full)
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert result.mrz_valid
    assert result.fields.place_of_birth == 'STOCKHOLM'
    assert result.fields.issue_date == '15/04/2002'
    assert calls == ['full']


def test_full_page_visual_mismatch_is_not_hidden_by_valid_crop(prepare):
    full = [region('Surname', 40), region('DIFFERENT PERSON', 75), *mrz_regions()]
    prepare(mrz_regions(), full)
    result = pipeline.scan(b'synthetic')
    assert 'NAME_MISMATCH' in result.warnings
    assert result.confidence < 0.8


@pytest.mark.parametrize('probe', [[], [region('Unrelated footer', 950)]])
def test_full_page_passport_recovers_when_crop_misses_it(prepare, probe):
    calls = prepare(probe, mrz_regions())
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert result.document_type == 'passport'
    assert result.fields.passport_number == 'L898902C3'
    assert calls == ['full']


def test_valid_crop_survives_failed_full_page_mrz(prepare):
    full = [region('Date of Issue', 40), region('15/04/2002', 75)]
    prepare(mrz_regions(), full)
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert result.mrz_valid
    assert result.fields.passport_number == 'L898902C3'
    assert result.fields.issue_date == '15/04/2002'


@pytest.mark.parametrize('full', [[], [region('Name of Father', 50), region('Address', 100)]])
def test_passport_back_without_values_is_not_success(prepare, full):
    prepare([region('Name of Father', 50), region('Address', 100)], full)
    result = pipeline.scan(b'synthetic')
    assert result.status == 'failure'
    assert result.errors == ['NO_BACK_PAGE_FIELDS_DETECTED']
    assert result.confidence == 0


@pytest.mark.parametrize('data', [b'not an image', b'%PDF-invalid'])
def test_invalid_document_is_a_structured_failure(data):
    result = pipeline.scan(data)
    assert result.status == 'failure'
    assert result.document_type == 'unknown'
    assert result.errors == ['INVALID_PDF' if data.startswith(b'%PDF-') else 'INVALID_IMAGE']


@pytest.mark.parametrize('full_is_valid', [True, False])
def test_checksum_valid_mrz_wins_over_competing_reading(prepare, full_is_valid):
    good = mrz_regions()
    bad = [good[0], region(good[1].text[:-1] + '1', 850)]
    prepare(bad if full_is_valid else good, good if full_is_valid else bad)
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert result.mrz_valid
    assert result.mrz_raw == tuple(item.text for item in good)


def test_checksum_valid_impossible_date_cannot_be_success(prepare):
    from core.mrz_parser import icao_check_digit


    good = mrz_regions()
    line = list(good[1].text)
    line[13:19] = '740231'
    line[19] = str(icao_check_digit(''.join(line[13:19])))
    line[43] = str(icao_check_digit(''.join(line[:10] + line[13:20] + line[21:43])))
    regions = [good[0], region(''.join(line), 850)]
    prepare(regions, regions)
    result = pipeline.scan(b'synthetic')
    assert result.mrz_valid
    assert result.status == 'failure'
    assert 'INVALID_DATE_OF_BIRTH' in result.errors


@pytest.mark.parametrize('hint', [None, 'passport'])
def test_recovered_high_passport_routes_past_background_text(prepare, monkeypatch, hint):
    first, second = mrz_regions()
    second.bbox = [[40, 220], [740, 220], [740, 250], [40, 250]]
    background = region('Background writing', 950)
    prepare([background], [second, background])


    monkeypatch.setattr(pipeline, 'run_ocr', lambda pixels:
                        [second, background] if pixels.shape == (1000, 800, 3) else [])
    monkeypatch.setattr(pipeline, 'run_line_ocr', lambda _: [
        TextRegion(first.text, [[0, 0], [699, 0], [699, 35], [0, 35]], .97)])
    result = pipeline.scan(b'synthetic', document_type=hint)
    assert result.status == 'success'
    assert result.page_type == 'passport_biodata'
    assert result.mrz_raw == (first.text, second.text)
    assert result.fields.passport_number == 'L898902C3'


def _no_recovery(monkeypatch):
    recover = Mock(side_effect=lambda image, regions, *args, **kwargs: regions)
    monkeypatch.setattr(pipeline, 'recover_passport_mrz', recover)
    return recover


def test_back_page_skips_passport_recovery(prepare, monkeypatch):
    back = [region('Name of Father', 50), region('RAM KUMAR', 80),
            region('Address', 110), region('12 MG ROAD DELHI', 140)]
    calls = prepare(back, back)
    recover = _no_recovery(monkeypatch)
    result = pipeline.scan(b'synthetic')
    assert result.page_type == 'passport_non_biodata'
    recover.assert_not_called()
    assert calls == ['full']


@pytest.mark.parametrize('file_number', ['ZZ1234567890123', 'ZZ 1234 5678 90123'])
def test_back_page_with_labels_above_the_crop_is_read_despite_its_file_number(prepare, file_number):
    back = [region('Name of Father / Legal Guardian', 50), region('RAM KUMAR', 80),
            region('Name of Mother', 110), region('SITA KUMAR', 140),
            region('Address', 170), region('12 MG ROAD DELHI', 200),
            region('PIN:110001,DELHI,INDIA', 230),
            region('File No.', 260), region(file_number, 290)]
    prepare([], back)
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert result.document_type == 'passport'
    assert result.page_type == 'passport_non_biodata'
    assert result.driving_licence_fields is None
    assert result.back_page_fields.father_name == 'RAM KUMAR'
    assert result.back_page_fields.mother_name == 'SITA KUMAR'
    assert result.back_page_fields.pincode == '110001'
    assert result.back_page_fields.file_number == file_number


def test_valid_probe_mrz_skips_recovery_of_the_full_page(prepare, monkeypatch):
    prepare(mrz_regions(), [region('Date of Issue', 40), region('15/04/2002', 75)])
    recover = _no_recovery(monkeypatch)
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert result.fields.issue_date == '15/04/2002'
    recover.assert_not_called()


def test_unresolved_biodata_page_recovers_with_the_band_reader(prepare, monkeypatch):
    damaged = region('L898902C36UTO7408122F1204159ZE184226B<<<<<19', 850)
    prepare([region('Unrelated footer', 950)], [region('PASSPORT', 40), damaged])
    recover = _no_recovery(monkeypatch)
    pipeline.scan(b'synthetic')
    recover.assert_called_once()
    assert recover.call_args.kwargs['band_ocr'] is pipeline.run_band_ocr


def test_valid_but_noisy_probe_still_gets_name_cleanup(prepare, monkeypatch):
    noisy = [region('P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<C<<<<<<<<', 800),
             region('L898902C36UTO7408122F1204159ZE184226B<<<<<10', 850)]
    prepare(noisy, [region('Date of Issue', 40)])
    recover = _no_recovery(monkeypatch)
    pipeline.scan(b'synthetic')
    recover.assert_called_once()
    assert recover.call_args.kwargs['band_ocr'] is None


def test_background_back_page_hints_do_not_skip_recovery_of_a_visible_mrz(prepare, monkeypatch):
    damaged = region('L898902C36UTO7408122F1204159ZE184226B<<<<<19', 300)
    prepare([region('Address', 900), region('Place of Issue', 950)], [region('PASSPORT', 40), damaged])
    recover = _no_recovery(monkeypatch)
    pipeline.scan(b'synthetic')
    recover.assert_called_once()


def test_direct_page_scans_are_bounded_too(monkeypatch):
    import time
    from core.recovery_budget import BUDGET_ENV, recovery_allowed
    monkeypatch.setenv(BUDGET_ENV, '0')
    seen = []
    monkeypatch.setattr(pipeline, '_scan_prepared', lambda prep, start: seen.append(recovery_allowed()) or
                        pipeline.DocumentScanResult('failure', 'unknown', 'unknown', 0.0))
    pipeline._scan_page(PreprocessResult(np.zeros((100, 100, 3), np.uint8)), time.monotonic(), None, None, False)
    assert seen == [False]


def _blurry_until_forced(monkeypatch):
    from core.preprocessor import ImageQualityError
    image = np.zeros((1000, 800, 3), dtype=np.uint8)

    def fake_preprocess(_source, blur_threshold=80):
        if blur_threshold:
            raise ImageQualityError('IMAGE_TOO_BLURRY')
        return PreprocessResult(image)
    monkeypatch.setattr(pipeline, 'preprocess', fake_preprocess)


def test_blur_gate_yields_to_a_checksum_valid_mrz(monkeypatch):
    _blurry_until_forced(monkeypatch)
    monkeypatch.setattr(pipeline, '_extract_targeted_regions', lambda _: mrz_regions())
    monkeypatch.setattr(pipeline, 'run_ocr', lambda _image, **_k: mrz_regions())
    monkeypatch.setattr(pipeline, 'run_kyc_ocr', lambda _image, **_k: mrz_regions())
    result = pipeline.scan(b'synthetic')
    assert result.status == 'success'
    assert result.fields.passport_number == 'L898902C3'
    assert 'BLUR_CHECK_OVERRIDDEN_BY_VALID_MRZ' in result.warnings


@pytest.mark.parametrize('probe', [[], [region('Name of Father', 50), region('Address', 100)],
                                   [region('P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<', 800),
                                    region('L898902C36UTO7408122F1204159ZE184226B<<<<<19', 850)]])
def test_blur_rejection_stands_without_a_readable_passport(monkeypatch, probe):
    _blurry_until_forced(monkeypatch)
    _page_reads_as(monkeypatch, probe)
    result = pipeline.scan(b'synthetic')
    assert result.status == 'failure'
    assert (result.document_type, result.errors) == ('unknown', ['IMAGE_TOO_BLURRY'])


def _page_reads_as(monkeypatch, regions):
    monkeypatch.setattr(pipeline, '_extract_targeted_regions', lambda _: regions)
    for reader in ('run_ocr', 'run_kyc_ocr'):
        monkeypatch.setattr(pipeline, reader, lambda _image, **_k: regions)
    for reader in ('run_line_ocr', 'run_band_ocr'):
        monkeypatch.setattr(pipeline, reader, lambda _image, **_k: [])


BLURRY_BACK = [region('Name of Father', 50), region('RAMESH SHARMA', 85), region('Name of Mother', 150),
               region('SUNITA SHARMA', 185), region('Address', 250), region('12 MADE UP LANE', 285)]


def test_blurry_back_page_with_labels_and_values_is_read(monkeypatch):
    _blurry_until_forced(monkeypatch)
    _page_reads_as(monkeypatch, BLURRY_BACK)
    result = pipeline.scan(b'synthetic')
    assert (result.status, result.page_type) == ('success', 'passport_non_biodata')
    assert result.back_page_fields.father_name == 'RAMESH SHARMA'
    assert 'BLUR_CHECK_OVERRIDDEN_BY_READABLE_PAGE' in result.warnings


@pytest.mark.parametrize('regions', [
    [replace(item, confidence=0.31) if index % 2 else item for index, item in enumerate(BLURRY_BACK)],  # no value is sure
    [replace(item, confidence=0.31) if index == 2 else item for index, item in enumerate(BLURRY_BACK)],  # one label is unsure
    BLURRY_BACK[:4],                                                              # two labels only
    [region('INCOME TAX DEPARTMENT', 50), region('Permanent Account Number', 100), region('ABCPE1234F', 150),
     region('Name', 200), region('MADE UP PERSON', 235), region('Date of Birth', 300), region('15/08/1985', 335)],
])
def test_other_blurry_pages_stay_refused(monkeypatch, regions):
    _blurry_until_forced(monkeypatch)
    _page_reads_as(monkeypatch, regions)
    assert pipeline.scan(b'synthetic').errors == ['IMAGE_TOO_BLURRY']


def test_unsure_value_on_a_blurry_back_is_left_empty(monkeypatch):
    _blurry_until_forced(monkeypatch)
    _page_reads_as(monkeypatch, [replace(item, confidence=0.31) if index == 3 else item for index, item in enumerate(BLURRY_BACK)])
    back = pipeline.scan(b'synthetic').back_page_fields
    assert (back.father_name, back.mother_name, back.address) == ('RAMESH SHARMA', None, '12 MADE UP LANE')


def test_blurry_back_is_refused_with_evidence_because_the_preview_is(monkeypatch):
    _blurry_until_forced(monkeypatch)
    _page_reads_as(monkeypatch, BLURRY_BACK)
    assert pipeline.scan(b'synthetic', include_evidence=True).errors == ['IMAGE_TOO_BLURRY']


@pytest.mark.parametrize('probe, full_reads', [
    ([], 0), ([region('TOTAL 12.00', 700)], 0), ([region('Address', 700)], 1),
    ([replace(region('on its side', y), bbox=[[0, y], [20, y], [20, y + 90], [0, y + 90]]) for y in (500,)], 1)])
def test_blurry_page_is_read_in_full_only_when_it_promises_a_back(monkeypatch, probe, full_reads):
    _blurry_until_forced(monkeypatch)
    _page_reads_as(monkeypatch, probe)
    read = Mock(return_value=[region('MADE UP STORE', 50), region('TOTAL 12.00', 100), region('THANK YOU', 150)])
    monkeypatch.setattr(pipeline, 'run_ocr', read)
    monkeypatch.setattr(pipeline, 'run_kyc_ocr', read)
    assert pipeline.scan(b'synthetic').errors == ['IMAGE_TOO_BLURRY']
    assert read.call_count == full_reads


def test_other_quality_errors_are_not_overridden(monkeypatch):
    from core.preprocessor import ImageQualityError
    calls = []

    def low_resolution(_source, blur_threshold=80):
        calls.append(blur_threshold)
        raise ImageQualityError('IMAGE_RESOLUTION_TOO_LOW')
    monkeypatch.setattr(pipeline, 'preprocess', low_resolution)
    assert pipeline.scan(b'synthetic').errors == ['IMAGE_RESOLUTION_TOO_LOW']
    assert calls == [80]


def test_preview_matches_a_scan_admitted_past_the_blur_gate(monkeypatch):
    _blurry_until_forced(monkeypatch)
    monkeypatch.setattr(pipeline, '_extract_targeted_regions', lambda _: mrz_regions())
    assert pipeline.preview_image(b'synthetic').shape == (1000, 800, 3)


def test_passport_evidence_distinguishes_issuer_and_nationality(prepare):
    rows = mrz_regions()
    prepare(rows, rows)
    result = pipeline.scan(b'synthetic', include_evidence=True)
    for key, index in [('country_code', 0), ('surname', 0), ('nationality', 1), ('date_of_birth', 1)]:
        assert [hit['bbox'] for hit in result.field_evidence[key]] == [rows[index].bbox]


@pytest.mark.parametrize('operation', [pipeline.scan, pipeline.preview_image])
def test_paths_are_preprocessed_from_detected_bytes(monkeypatch, tmp_path, operation):
    path = tmp_path / 'input.jpg'
    path.write_bytes(b'snapshot')
    def prepare(data):
        assert data == b'snapshot'
        return PreprocessResult(np.zeros((8, 8, 3)))
    monkeypatch.setattr(pipeline, 'preprocess', prepare)
    monkeypatch.setattr(pipeline, '_scan_page', Mock())
    operation(path)


def test_unread_birthplace_is_not_filled_with_the_place_of_issue(prepare):
    regions = [region('Place of Birth', 300), region('Place of Issue', 335), region('MUMBAI', 365),
               region('Date of Issue', 400), region('15/04/2002', 430), *mrz_regions()]
    prepare(mrz_regions(), regions)
    fields = pipeline.scan(b'synthetic').fields
    assert (fields.place_of_birth, fields.issue_date) == (None, '15/04/2002')


@pytest.mark.parametrize('second_line', ['Date de délivrance', 'Date de delivrance'])
def test_label_printed_in_two_languages_keeps_its_value(prepare, second_line):
    prepare(mrz_regions(), [region('Date of issue', 300), region(second_line, 335), region('15.04.2002', 365),
                            region('Place of birth', 400), region('Lieu de naissance', 435), region('MALMO', 465),
                            *mrz_regions()])
    fields = pipeline.scan(b'synthetic').fields
    assert (fields.issue_date, fields.place_of_birth) == ('15.04.2002', 'MALMO')


@pytest.mark.parametrize('options', [{}, {'include_evidence': True}])
def test_page_text_does_not_leave_the_scan(prepare, options):
    prepare(mrz_regions(), mrz_regions())
    assert pipeline.scan(b'synthetic', **options).page_regions is None
