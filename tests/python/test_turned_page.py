"""Pages that lie on their side or upside down. All data is made up."""

from dataclasses import replace
from unittest.mock import Mock

import numpy as np
import pytest

import core.pipeline as pipeline
from core import second_reader, turned_page
from core.document_bundle import scan_document
from core.preprocessor import PreprocessResult
from core.turned_page import is_sideways, quarter_turns, turn_boxes_upright
from passport_pages import name_line, number_line, page, text

WIDTH, HEIGHT = 900, 1200
BACK = [text('Name of Father / Legal Guardian', 40, 40), text('RAMESH SHARMA', 40, 75), text('Name of Mother', 40, 140),
        text('SUNITA SHARMA', 40, 175), text('Address', 40, 240), text('12 MADE UP LANE, PUNE', 40, 275),
        text('PIN:411001, MAHARASHTRA, INDIA', 40, 310), text('File No.', 40, 380), text('MH12 20110012345', 40, 415)]
FRONT = page('SHARMA', 'ANITA', lines=(name_line('SHARMA', 'ANITA'), number_line()))


def on_its_side(regions, clockwise=True):
    """The boxes of an upright page after a quarter turn, each starting where its text starts."""
    return [replace(region, bbox=[[HEIGHT - y, x] if clockwise else [y, WIDTH - x] for x, y in region.bbox])
            for region in regions]


def tilted(regions):
    """The right end lies 8 pixels lower for every 100 pixels of width."""
    return [replace(region, bbox=[[x, y + round(x * 0.08)] for x, y in region.bbox]) for region in regions]


@pytest.fixture
def scan(monkeypatch):
    def run(readings, **options):
        """``readings`` maps quarter turns counterclockwise to what is read then."""
        image = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
        image[0, 0], image[0, -1], image[-1, -1], image[-1, 0] = 1, 2, 3, 4    # corners tell the turn
        monkeypatch.setattr(pipeline, 'preprocess', lambda _: PreprocessResult(image))
        monkeypatch.setattr(pipeline, '_extract_targeted_regions', lambda _: [])
        read = Mock(side_effect=lambda current, **_: list(readings.get(int(current[0, 0, 0]) - 1, [])))
        monkeypatch.setattr(pipeline, 'run_kyc_ocr', read)
        monkeypatch.setattr(pipeline, 'run_ocr', read)
        for reader in ('run_line_ocr', 'run_band_ocr'):
            monkeypatch.setattr(pipeline, reader, lambda *_a, **_k: [])
        flipped = bool({2, 3} & set(readings))    # the lines are easier to read upside down
        monkeypatch.setattr(turned_page, 'read_lines_both_ways', lambda *_: [(0.5, 0.9) if flipped else (0.9, 0.5)])
        return pipeline.scan(b'synthetic', **options), read
    return run


def test_boxes_turn_back_to_where_they_were():
    turned = turn_boxes_upright(on_its_side(BACK))
    assert is_sideways(on_its_side(BACK)) and not is_sideways(turned)
    assert [region.text for region in sorted(turned, key=lambda r: r.bbox[0][1])] == [region.text for region in BACK]


@pytest.mark.parametrize('regions', [BACK, tilted(BACK)])
def test_readable_sideways_back_is_read_from_its_boxes(scan, regions):
    result, _ = scan({0: on_its_side(regions)})
    assert (result.status, result.page_type) == ('success', 'passport_non_biodata')
    assert (result.back_page_fields.father_name, result.back_page_fields.pincode) == ('RAMESH SHARMA', '411001')
    assert not any(warning.startswith('PAGE_TURNED') for warning in result.warnings)


UNREADABLE = [text('unreadable', 0, y) for y in (0, 50, 100)]


@pytest.mark.parametrize('turns, first', [(1, on_its_side(UNREADABLE)), (3, on_its_side(UNREADABLE)), (2, UNREADABLE)])
def test_unreadable_page_is_turned_until_a_back_shows(scan, turns, first):
    result, _ = scan({0: first, turns: BACK})
    assert (result.status, result.back_page_fields.father_name) == ('success', 'RAMESH SHARMA')
    assert f'PAGE_TURNED_{turns * 90}' in result.warnings


@pytest.mark.parametrize('regions, scores, turns', [
    (UNREADABLE, [(0.9, 0.4), (0.8, 0.3)], 0), (UNREADABLE, [(0.6, 1.0), (0.7, 0.6)], 2), (UNREADABLE, [], 0),
    (on_its_side(UNREADABLE), [(0.9, 0.4)], 1), (on_its_side(UNREADABLE), [(0.4, 0.9)], 3)])
def test_a_few_lines_read_both_ways_tell_the_turn(monkeypatch, regions, scores, turns):
    read = Mock(return_value=scores)
    monkeypatch.setattr(turned_page, 'read_lines_both_ways', read)
    assert quarter_turns('the image', regions * 2) == turns
    assert len(read.call_args.args[1]) == turned_page.LINES_TO_TRY


def test_upright_page_is_not_read_again(scan):
    _, read = scan({0: UNREADABLE})
    assert {int(call.args[0][0, 0, 0]) for call in read.call_args_list} == {1}


def test_a_wrong_hint_is_reported_once_on_a_turned_page(scan):
    result, _ = scan({0: UNREADABLE, 2: BACK}, document_type='pan')
    assert (result.status, result.errors.count('DOCUMENT_TYPE_MISMATCH')) == ('failure', 1)


def test_turned_front_alone_changes_nothing(scan):
    result, _ = scan({0: UNREADABLE, 2: FRONT})
    assert (result.status, result.document_type) == ('unsupported_page', 'unknown')


def test_turned_front_is_taken_when_the_second_reader_confirms_it(scan, monkeypatch):
    read = Mock(return_value=(second_reader.parse_lines((name_line('SHARMA', 'ANITA'), number_line())), 0.97))
    monkeypatch.setenv(second_reader.READER_ENV, 'fastmrz')
    monkeypatch.setattr(second_reader, 'read_code_line', read)
    monkeypatch.setattr(pipeline, '_load_image', lambda _: None)
    result, _ = scan({0: UNREADABLE, 2: FRONT})
    assert (result.status, result.fields.given_names, read.call_count) == ('success', 'ANITA', 1)
    read.return_value = None
    result, _ = scan({0: UNREADABLE, 2: FRONT})
    assert (result.status, result.document_type) == ('unsupported_page', 'unknown')


@pytest.mark.parametrize('clockwise', [True, False])
def test_readable_sideways_front_finds_values_under_their_labels(scan, clockwise):
    front = page('SHARMA', 'ANITA', others=(('Place of Birth', 'PUNE'), ('Date of Issue', '13/04/2020')),
                 lines=(name_line('SHARMA', 'ANITA'), number_line()))
    result, _ = scan({0: on_its_side(tilted(front), clockwise)})
    assert (result.status, result.fields.place_of_birth, result.fields.issue_date) == ('success', 'PUNE', '13/04/2020')


def test_page_is_not_turned_when_the_time_is_up(scan, monkeypatch):
    monkeypatch.setenv('DOCUMENT_OCR_RECOVERY_BUDGET_SECONDS', '0')
    result, read = scan({0: UNREADABLE, 2: BACK})
    assert result.document_type == 'unknown'
    assert {int(call.args[0][0, 0, 0]) for call in read.call_args_list} == {1}


def test_other_pages_keep_their_result(scan):
    receipt = [text('MADE UP STORE', 0, 0), text('TOTAL 12.00', 0, 50), text('THANK YOU', 0, 100)]
    result, _ = scan({0: receipt, 2: [text('unreadable', 0, 0)]})
    assert (result.status, result.document_type) == ('unsupported_page', 'unknown')
    assert not any(warning.startswith('PAGE_TURNED') for warning in result.warnings)


@pytest.mark.parametrize('readings', [{0: FRONT}, {0: BACK}, {0: []}])
def test_no_extra_read_when_the_page_was_read_or_is_empty(scan, readings):
    _, read = scan(readings)
    assert {int(call.args[0][0, 0, 0]) for call in read.call_args_list} == {1}


@pytest.mark.parametrize('evidence, status', [(False, 'success'), (True, 'failure')])
def test_grouped_scan_turns_a_page_unless_its_evidence_was_asked_for(scan, evidence, status):
    scan({0: UNREADABLE, 2: BACK})
    grouped = scan_document([b'synthetic'], include_evidence=evidence)
    assert (grouped['status'], grouped['documentFields'].get('fatherName', grouped['documentFields'].get('father_name'))) == (
        status, None if evidence else 'RAMESH SHARMA')
    assert ('fieldEvidence' in grouped['results'][0]) is evidence


def test_evidence_keeps_the_page_as_sent(scan):
    result, read = scan({0: [text('unreadable', 0, 0)], 2: BACK}, include_evidence=True)
    assert result.document_type == 'unknown'
    assert {int(call.args[0][0, 0, 0]) for call in read.call_args_list} == {1}
