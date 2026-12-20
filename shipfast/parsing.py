"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

EMPTY = {"", "-", "n/a", "na", "null", "none"}
DATE_FORMATS = ["%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y"]
DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%d.%m.%Y %H:%M:%S",
    "%d.%m.%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
]
TASHKENT = dt.timedelta(hours=5)


def join_thousands(text, separator):
    groups = text.split(separator)
    if not re.fullmatch(r"[0-9]{1,3}", groups[0]):
        raise ValueError(f"bad amount: {text}")
    for group in groups[1:]:
        if not re.fullmatch(r"[0-9]{3}", group):
            raise ValueError(f"bad amount: {text}")
    return "".join(groups)


def parse_amount(value) -> Decimal | None:
    """T1. A money string (or int/Decimal) -> Decimal with exactly 2 decimals, None if empty, ValueError if invalid."""
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return Decimal(f"{value}.00")
    if isinstance(value, Decimal):
        if not value.is_finite() or value != round(value, 2):
            raise ValueError(f"bad amount: {value}")
        return round(value, 2)
    if not isinstance(value, str):
        raise ValueError(f"bad amount: {value}")
    if value.strip().lower() in EMPTY:
        return None

    text = re.sub(r"so'm|som|uzs|usd|kzt|\$|\s", "", value, flags=re.IGNORECASE)
    sign = ""
    if text.startswith("-"):
        sign = "-"
        text = text[1:]

    whole, cents = text, ""
    if "." in text and "," in text:
        if text.rfind(".") > text.rfind(","):
            decimal_sep, thousands_sep = ".", ","
        else:
            decimal_sep, thousands_sep = ",", "."
        whole, cents = text.rsplit(decimal_sep, 1)
        if not re.fullmatch(r"[0-9]{1,2}", cents):
            raise ValueError(f"bad amount: {value}")
        whole = join_thousands(whole, thousands_sep)
    elif "." in text or "," in text:
        separator = "." if "." in text else ","
        if re.fullmatch(r"[0-9]+[.,][0-9]{1,2}", text):
            whole, cents = text.split(separator)
        else:
            whole = join_thousands(text, separator)

    if not re.fullmatch(r"[0-9]+", whole):
        raise ValueError(f"bad amount: {value}")
    return Decimal(f"{sign}{whole}.{cents.ljust(2, '0')}")


def try_formats(text, formats):
    for fmt in formats:
        try:
            result = dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
        if result.strftime(fmt) == text:
            return result
    raise ValueError(f"bad date: {text}")


def parse_datetime(value) -> dt.datetime | None:
    """T2. Any supported timestamp -> NAIVE datetime in Tashkent local time (UTC+5). None if empty."""
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    if re.fullmatch(r"[0-9]{9,11}", text):
        return dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int(text)) + TASHKENT

    match = re.fullmatch(r"(.+)(Z|[+-][0-9]{2}:[0-9]{2})", text)
    if match:
        local = try_formats(match.group(1), DATETIME_FORMATS)
        offset = dt.datetime.strptime(match.group(2), "%z").utcoffset()
        return local - offset + TASHKENT
    return try_formats(text, DATETIME_FORMATS)


def parse_date(value) -> dt.date | None:
    """T2. YYYY-MM-DD, DD.MM.YYYY or MM/DD/YYYY -> date. None if empty."""
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    return try_formats(text, DATE_FORMATS).date()


def parse_weight(value) -> float | None:
    """T3. '1.5', '1,5', '2.25 kg', '1500g' -> kilograms rounded to 3 decimals. None if empty."""
    if value is None:
        return None
    text = str(value).strip().lower()
    if text == "":
        return None
    match = re.fullmatch(r"(-?[0-9]+([.,][0-9]+)?)\s*(kg|g)?", text)
    if not match:
        raise ValueError(f"bad weight: {value}")
    number = float(match.group(1).replace(",", "."))
    if match.group(3) == "g":
        number = number / 1000
    return round(number, 3)


def normalize_phone(value) -> str | None:
    """T3. Any Uzbek phone spelling -> '+998XXXXXXXXX', or None if it isn't a valid Uzbek number."""
    digits = re.sub(r"[^0-9]", "", str(value))
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    if len(digits) == 9:
        return "+998" + digits
    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[1:]
    return None
