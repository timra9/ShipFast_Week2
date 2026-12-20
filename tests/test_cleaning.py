import datetime as dt
from decimal import Decimal

import pandas as pd

from shipfast.cleaning import CLEAN_COLUMNS, clean_shipments

CARRIERS = [{"code": "SWF", "name": "Swift Cargo"}]
CITIES = {"Tashkent": ["toshkent", "ташкент"], "Bukhara": ["buxoro"]}

GOOD = {
    "shipment_id": "SF-1", "customer_phone": "90-123-45-67", "carrier_code": " swf ", "origin_city": "ТАШКЕНТ",
    "dest_city": " Buxoro ", "created_at": "2026-11-03 10:00", "promised_date": "", "weight_kg": "1500g",
    "cost": "125 000", "currency": " uzs", "status": "IN-TRANSIT", "updated_at": "2026-11-03 12:00:00",
}


def run(*changes):
    raw = pd.DataFrame([{**GOOD, **change} for change in changes])
    return clean_shipments(raw, CARRIERS, CITIES)


def test_good_row():
    clean, rejects = run({})
    row = clean.iloc[0]
    assert list(clean.columns) == CLEAN_COLUMNS
    assert row["carrier_code"] == "SWF"
    assert row["origin_city"] == "Tashkent"
    assert row["dest_city"] == "Bukhara"
    assert row["created_at"] == dt.datetime(2026, 11, 3, 10, 0)
    assert row["promised_date"] is None
    assert row["cost"] == Decimal("125000.00")
    assert row["currency"] == "UZS"
    assert row["status"] == "in_transit"
    assert len(rejects) == 0


def test_latest_version_wins():
    clean, rejects = run(
        {"status": "delivered", "updated_at": "2026-11-05 12:00:00"},
        {"status": "created"},
        {"status": "lost", "updated_at": "2026-11-05 12:00:00"},
    )
    assert list(clean["status"]) == ["lost"]
    assert len(rejects) == 0


def test_invalid_latest_version_is_rejected():
    clean, rejects = run({}, {"cost": "free", "updated_at": "2026-11-05 12:00:00"})
    assert len(clean) == 0
    assert rejects.to_dict("records") == [{"row": 2, "shipment_id": "SF-1", "reason": "BAD_COST"}]


def test_reject_reasons():
    clean, rejects = run(
        {"shipment_id": " "},
        {"shipment_id": "A", "created_at": "", "weight_kg": ""},
        {"shipment_id": "B", "promised_date": "soon"},
        {"shipment_id": "C", "weight_kg": "-1.5"},
        {"shipment_id": "D", "cost": "0"},
        {"shipment_id": "E", "carrier_code": "DHL"},
        {"shipment_id": "F", "dest_city": "Paris"},
        {"shipment_id": "G", "status": "unknown"},
    )
    assert len(clean) == 0
    assert list(rejects["row"]) == [1, 2, 3, 4, 5, 6, 7, 8]
    assert list(rejects["reason"]) == [
        "MISSING_ID", "BAD_DATE", "BAD_DATE", "BAD_WEIGHT", "BAD_COST", "UNKNOWN_CARRIER", "UNKNOWN_CITY",
        "BAD_STATUS",
    ]
