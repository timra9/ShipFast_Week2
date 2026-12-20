"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import parse_datetime

EVENT_COLUMNS = ["event_id", "shipment_id", "type", "ts"]
METRIC_COLUMNS = ["shipment_id", "delivered_at", "transit_hours", "on_time"]


def parse_event(line):
    event = json.loads(line)
    if not isinstance(event, dict):
        raise ValueError("event is not an object")
    for column in EVENT_COLUMNS:
        if event.get(column) is None or str(event[column]).strip() == "":
            raise ValueError(f"missing {column}")
    return {
        "event_id": event["event_id"],
        "shipment_id": event["shipment_id"],
        "type": event["type"],
        "ts": parse_datetime(event["ts"]),
    }


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    files = sorted(pathlib.Path(folder).glob("*.jsonl"))
    stats = {"files": len(files), "lines": 0, "bad_lines": 0, "duplicates": 0, "events": 0}
    seen = set()
    events = []

    for path in files:
        with open(path, encoding="utf-8", errors="replace") as file:
            for line in file:
                if line.strip() == "":
                    continue
                stats["lines"] += 1
                try:
                    event = parse_event(line)
                except ValueError:
                    stats["bad_lines"] += 1
                    continue
                if event["event_id"] in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(event["event_id"])
                events.append(event)

    stats["events"] = len(events)
    df = pd.DataFrame(events, columns=EVENT_COLUMNS)
    df = df.sort_values(["ts", "event_id"], ignore_index=True)
    return df, stats


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    delivered = events[events["type"] == "delivered"]
    times = {}
    for shipment_id, ts in zip(delivered["shipment_id"], delivered["ts"]):
        times.setdefault(shipment_id, []).append(ts)

    rows = []
    for shipment in clean.sort_values("shipment_id").to_dict("records"):
        created_at = shipment["created_at"]
        valid = [ts for ts in times.get(shipment["shipment_id"], []) if ts >= created_at]

        delivered_at = None
        transit_hours = None
        on_time = None
        if valid and shipment["status"] != "cancelled":
            delivered_at = min(valid)
            transit_hours = round((delivered_at - created_at).total_seconds() / 3600, 2)
            if not pd.isna(shipment["promised_date"]):
                on_time = delivered_at.date() <= shipment["promised_date"]

        rows.append({
            "shipment_id": shipment["shipment_id"],
            "delivered_at": delivered_at,
            "transit_hours": transit_hours,
            "on_time": on_time,
        })
    return pd.DataFrame(rows, columns=METRIC_COLUMNS, dtype=object)
