from pathlib import Path


def test_review_html_has_valid_us_country_option():
    targets = [Path("core/review.html")]
    bundled = Path("packages/passport-ocr/python/core/review.html")
    if bundled.exists():
        targets.append(bundled)
    for target in targets:
        html = target.read_text(encoding="utf-8")
        assert '<option value="US">United States</option>' in html
        assert '</option value="US">' not in html
