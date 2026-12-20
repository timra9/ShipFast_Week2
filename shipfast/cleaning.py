"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]
STATUSES = {"created", "in_transit", "delivered", "cancelled", "lost"}


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def normalize_status(value):
    status = value.strip().lower().replace("-", "_").replace(" ", "_")
    if status == "canceled":
        status = "cancelled"
    return status


def build_city_lookup(cities):
    lookup = {}
    for name, aliases in cities.items():
        for spelling in [name] + aliases:
            lookup[spelling.strip().casefold()] = name
    return lookup


def clean_row(row, carrier_codes, city_lookup):
    try:
        created_at = parse_datetime(row["created_at"])
        promised_date = parse_date(row["promised_date"])
    except ValueError:
        return None, "BAD_DATE"
    if created_at is None:
        return None, "BAD_DATE"

    try:
        weight = parse_weight(row["weight_kg"])
    except ValueError:
        return None, "BAD_WEIGHT"
    if weight is None or weight <= 0:
        return None, "BAD_WEIGHT"

    try:
        cost = parse_amount(row["cost"])
    except ValueError:
        return None, "BAD_COST"
    if cost is None or cost <= 0:
        return None, "BAD_COST"

    carrier = row["carrier_code"].strip().upper()
    if carrier not in carrier_codes:
        return None, "UNKNOWN_CARRIER"

    origin = city_lookup.get(row["origin_city"].strip().casefold())
    dest = city_lookup.get(row["dest_city"].strip().casefold())
    if origin is None or dest is None:
        return None, "UNKNOWN_CITY"

    status = normalize_status(row["status"])
    if status not in STATUSES:
        return None, "BAD_STATUS"

    return {
        "shipment_id": row["shipment_id"].strip(),
        "customer_phone": normalize_phone(row["customer_phone"]),
        "carrier_code": carrier,
        "origin_city": origin,
        "dest_city": dest,
        "created_at": created_at,
        "promised_date": promised_date,
        "weight_kg": weight,
        "cost": cost,
        "currency": row["currency"].strip().upper(),
        "status": status,
        "updated_at": parse_datetime(row["updated_at"]),
    }, None


def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    carrier_codes = {carrier["code"] for carrier in carriers}
    city_lookup = build_city_lookup(cities)

    rejects = []
    latest = {}
    for number, row in enumerate(raw.to_dict("records"), start=1):
        shipment_id = row["shipment_id"].strip()
        if shipment_id == "":
            rejects.append({"row": number, "shipment_id": "", "reason": "MISSING_ID"})
            continue
        updated_at = parse_datetime(row["updated_at"])
        if shipment_id not in latest or updated_at >= latest[shipment_id][0]:
            latest[shipment_id] = (updated_at, number, row)

    clean = []
    for shipment_id in sorted(latest):
        _, number, row = latest[shipment_id]
        result, reason = clean_row(row, carrier_codes, city_lookup)
        if reason:
            rejects.append({"row": number, "shipment_id": shipment_id, "reason": reason})
        else:
            clean.append(result)

    clean_df = pd.DataFrame(clean, columns=CLEAN_COLUMNS)
    for column in ["customer_phone", "promised_date"]:
        clean_df[column] = pd.Series([row[column] for row in clean], dtype=object)

    rejects.sort(key=lambda reject: reject["row"])
    rejects_df = pd.DataFrame(rejects, columns=["row", "shipment_id", "reason"])
    return clean_df, rejects_df
