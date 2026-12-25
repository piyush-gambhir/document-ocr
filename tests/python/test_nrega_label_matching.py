"""Label matching must not repeat work per lookup, and must not keep document text."""

from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher

import pytest

from core import nrega_extractor as nrega
from core.ocr_engine import TextRegion


def _region(text, x, y):
    return TextRegion(
        text=text, bbox=[[x, y], [x + 200, y], [x + 200, y + 20], [x, y + 20]], confidence=0.9
    )


def _card(rows, tag="A"):
    regions = [
        _region("Job Card No.", 20, 10),
        _region("RJ-27-001-002-0008147/00", 260, 10),
        _region("Grarn Panchayat", 20, 40),
        _region(f"Rampur {tag}", 260, 40),
    ]
    for index in range(rows):
        regions.append(_region(f"Remark {tag}{index}", 20, 80 + index * 30))
        regions.append(_region(f"Entry {tag}{index}", 260, 80 + index * 30))
    return regions


def test_each_text_is_scored_once_per_label_group(monkeypatch):
    calls = []
    original = nrega._compute_label_score

    def counted(text, aliases):
        calls.append((text, aliases))
        return original(text, aliases)

    monkeypatch.setattr(nrega, "_compute_label_score", counted)
    fields = nrega.extract_nrega(_card(40))

    assert fields.gram_panchayat == "Rampur A"
    assert calls
    assert len(calls) == len(set(calls))


def test_static_aliases_are_not_normalised_again(monkeypatch):
    nrega.extract_nrega(_card(2))
    seen = []
    original = nrega._normalise

    def counted(text, *, label=False):
        seen.append(text)
        return original(text, label=label)

    monkeypatch.setattr(nrega, "_normalise", counted)
    for aliases in nrega._ALL_FIELD_LABEL_GROUPS:
        nrega._label_score("Unrelated text", aliases)

    assert set(seen) == {"Unrelated text"}


def test_scores_are_dropped_after_each_call(monkeypatch):
    nrega.extract_nrega(_card(2))
    assert nrega._label_scores.get() is None

    def fail(regions):
        nrega._label_score("private text", nrega._HEAD_LABELS)
        raise RuntimeError("stop")

    monkeypatch.setattr(nrega, "_extract_fields", fail)
    with pytest.raises(RuntimeError):
        nrega.extract_nrega([])
    assert nrega._label_scores.get() is None


def test_concurrent_calls_do_not_share_results():
    cards = [_card(5, tag) for tag in "ABCDEFGH"]
    expected = [nrega.extract_nrega(card) for card in cards]
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(nrega.extract_nrega, cards * 4)) == expected * 4


@pytest.mark.parametrize(
    ("text", "accepted"),
    [("Gram Panchayet", True), ("G ram Panchayet", True), ("Grarn Panchayet", False), ("Gram Panch", False)],
)
def test_quick_bounds_keep_the_full_ratio(text, accepted):
    candidate = nrega._normalise(text, label=True)
    ratios = [
        SequenceMatcher(None, candidate, expected).ratio()
        for expected in nrega._normalised_aliases(nrega._PANCHAYAT_LABELS)
        if len(expected) >= 5 and 0.65 <= len(candidate) / len(expected) <= 1.45
    ]
    best = max((ratio for ratio in ratios if ratio >= 0.84), default=0.0)
    assert bool(best) is accepted
    assert nrega._label_score(text, nrega._PANCHAYAT_LABELS) == best
