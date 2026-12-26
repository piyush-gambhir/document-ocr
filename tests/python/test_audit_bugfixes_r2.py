from core.validators import extract_aadhaar_number, is_valid_aadhaar


def test_sixteen_digit_vid_or_card_does_not_match_aadhaar():
    assert extract_aadhaar_number("VID: 2345 6789 0123 4567") is None
    assert is_valid_aadhaar("2345 6789 0123 4567") is False
    # A real 12-digit Aadhaar alongside a 16-digit VID still extracts cleanly.
    assert extract_aadhaar_number("VID: 1234 5678 9012 3456 Aadhaar: 2345 6789 0123") == "2345 6789 0123"
