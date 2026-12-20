"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import pandas as pd

from .api import ApiClient
from .cleaning import clean_shipments, load_reference, read_shipments
from .events import delivery_metrics, read_events
from .load import load_shipments
from .report import carrier_report


def format_column(column, fmt):
    return [None if pd.isna(value) else fmt(value) for value in column]


def format_datetime(value):
    return value.strftime("%Y-%m-%d %H:%M:%S")


def two_decimals(value):
    return f"{value:.2f}"


def write_outputs(out_dir, clean, rejects, metrics, report, summary):
    out_dir.mkdir(parents=True, exist_ok=True)

    clean = clean.copy()
    clean["created_at"] = format_column(clean["created_at"], format_datetime)
    clean["updated_at"] = format_column(clean["updated_at"], format_datetime)
    clean["promised_date"] = format_column(clean["promised_date"], lambda value: value.strftime("%Y-%m-%d"))
    clean["weight_kg"] = format_column(clean["weight_kg"], lambda value: f"{value:.3f}")
    clean["cost"] = format_column(clean["cost"], two_decimals)
    clean.to_csv(out_dir / "clean_shipments.csv", index=False)

    rejects.to_csv(out_dir / "rejects.csv", index=False)

    metrics = metrics.copy()
    metrics["delivered_at"] = format_column(metrics["delivered_at"], format_datetime)
    metrics["transit_hours"] = format_column(metrics["transit_hours"], two_decimals)
    metrics["on_time"] = format_column(metrics["on_time"], lambda value: "true" if value else "false")
    metrics.to_csv(out_dir / "delivery_metrics.csv", index=False)

    report = report.copy()
    report["on_time_rate"] = format_column(report["on_time_rate"], lambda value: f"{value:.4f}")
    report["avg_transit_hours"] = format_column(report["avg_transit_hours"], two_decimals)
    report["revenue_usd"] = format_column(report["revenue_usd"], two_decimals)
    report.to_csv(out_dir / "carrier_report.csv", index=False)

    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)

    data_dir = pathlib.Path(a.data)
    carriers, cities = load_reference(data_dir)
    raw = read_shipments(data_dir / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)

    events, event_stats = read_events(data_dir / "events")
    metrics = delivery_metrics(clean, events)

    client = ApiClient(a.api_url, a.api_key)
    report = carrier_report(clean, metrics, carriers, client.get_rate)
    customers = client.get_all_customers()

    if a.dsn:
        load_shipments(clean, a.dsn)

    summary = {
        "rows_read": len(raw),
        "clean": len(clean),
        "rejected": len(rejects),
        "rejects_by_reason": {reason: int(count) for reason, count in rejects["reason"].value_counts().items()},
        "events": event_stats,
        "customers": len(customers),
    }
    write_outputs(pathlib.Path(a.out), clean, rejects, metrics, report, summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
