import datetime as dt
from decimal import Decimal

import pytest

from shipfast.parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight


@pytest.mark.parametrize("value, expected", [
    ("125 000", "125000.00"),
    ("1,250.50", "1250.50"),
    ("1.250,50", "1250.50"),
    ("$12.50", "12.50"),
    ("98 000 so'm", "98000.00"),
    ("98\u00a0000 UZS", "98000.00"),
    ("12,5", "12.50"),
    ("125,000", "125000.00"),
    ("1.250.000", "1250000.00"),
    ("-$12.50", "-12.50"),
    (1500, "1500.00"),
    (Decimal("12.5"), "12.50"),
])
def test_amount(value, expected):
    assert str(parse_amount(value)) == expected


@pytest.mark.parametrize("value", [None, "", "  ", "-", "N/A", "na", "NULL", "none"])
def test_amount_empty(value):
    assert parse_amount(value) is None


@pytest.mark.parametrize("value", [
    "free", "1.2345", "1,250.505", "12500,000", "1,25,000", "1,250.50.10", "12.", ".50", "--5", "$",
    Decimal("1.234"),
])
def test_amount_bad(value):
    with pytest.raises(ValueError):
        parse_amount(value)


@pytest.mark.parametrize("value", [
    "2026-11-03 14:22:00", "2026-11-03 14:22", "2026-11-03T14:22", "03.11.2026 14:22", "11/03/2026 14:22",
    "2026-11-03T09:22:00Z", "2026-11-03T12:22:00+03:00", "1793697720", " 2026-11-03 14:22 ",
])
def test_datetime(value):
    assert parse_datetime(value) == dt.datetime(2026, 11, 3, 14, 22)


@pytest.mark.parametrize("value", ["yesterday", "31.11.2026 10:00", "2026-11-03", "13/13/2026 10:00", "12345"])
def test_datetime_bad(value):
    with pytest.raises(ValueError):
        parse_datetime(value)


def test_date():
    assert parse_date("05.11.2026") == dt.date(2026, 11, 5)
    assert parse_date("2026-11-05") == dt.date(2026, 11, 5)
    assert parse_date("") is None
    with pytest.raises(ValueError):
        parse_date("soon")


def test_weight():
    assert parse_weight("1,5") == 1.5
    assert parse_weight("2.25 kg") == 2.25
    assert parse_weight("0.7KG") == 0.7
    assert parse_weight("") is None
    with pytest.raises(ValueError):
        parse_weight("heavy")


def test_phone():
    assert normalize_phone("+998 90 123 45 67") == "+998901234567"
    assert normalize_phone("8 90 123-45-67") == "+998901234567"
    assert normalize_phone("n/a") is None
    assert normalize_phone(None) is None
