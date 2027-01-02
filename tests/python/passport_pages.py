"""Made-up passport pages for the name, country and second reader tests."""

from core.mrz_parser import icao_check_digit
from core.ocr_engine import TextRegion


def text(value, x, y, width=None):
    width = width or 14 * len(value)
    return TextRegion(value, [[x, y], [x + width, y], [x + width, y + 24], [x, y + 24]], 0.98)


def name_line(surname, given, country='IND', length=44):
    line = 'P<' + country.ljust(3, '<') + surname.replace(' ', '<') + '<<' + given.replace(' ', '<')
    return line.ljust(length, '<')[:length]


def number_line(number='K1234567', nationality='IND', born='900521', sex='F', expiry='300412'):
    body = number.ljust(9, '<')
    body += str(icao_check_digit(body)) + nationality.ljust(3, '<')
    body += born + str(icao_check_digit(born)) + sex + expiry + str(icao_check_digit(expiry))
    body += '<' * 14 + '0'
    return body + str(icao_check_digit(body[:10] + body[13:20] + body[21:43]))


def without(line, letter_of, position=0):
    """``line`` with one letter of a name lost, as the recogniser drops it."""
    at = line.index(letter_of) + position
    return line[:at] + line[at + 1:]


def page(surname=None, given=None, *, number='K1234567', country='IND', labels=True, others=(), lines=()):
    """A page with labels above their values; ``others`` are more (label, value) pairs."""
    regions = [text('REPUBLIC OF INDIA', 300, 40)] if country == 'IND' else []
    regions += [text('Passport No.', 500, 100), text(number, 500, 130), text(country, 300, 130)]
    if labels:
        regions += [text('Surname', 300, 200), text('Given Name(s)', 300, 300)]
    regions += [text(value, 300, y) for value, y in ((surname, 230), (given, 330)) if value]
    for index, (label, value) in enumerate(others):
        regions += [text(label, 300, 420 + 100 * index), text(value, 300, 450 + 100 * index)]
    return regions + [text(line, 40, 850 + 50 * index, 820) for index, line in enumerate(lines)]
