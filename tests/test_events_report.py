import datetime as dt
from decimal import Decimal

import pandas as pd

from shipfast.events import delivery_metrics, read_events
from shipfast.report import carrier_report


def day(number, hour=0):
    return dt.datetime(2026, 11, number, hour)


def make_clean():
    columns = ["shipment_id", "carrier_code", "created_at", "promised_date", "cost", "currency", "status"]
    return pd.DataFrame([
        ["A", "SWF", day(3), dt.date(2026, 11, 4), Decimal("100.00"), "USD", "in_transit"],
        ["B", "SWF", day(3), dt.date(2026, 11, 3), Decimal("200.00"), "UZS", "delivered"],
        ["C", "SWF", day(3), dt.date(2026, 11, 9), Decimal("300.00"), "USD", "cancelled"],
        ["D", "SWF", day(3), None, Decimal("400.00"), "USD", "delivered"],
    ], columns=columns)


def make_events():
    return pd.DataFrame([
        ["1", "A", "delivered", day(2)],
        ["2", "A", "delivered", day(4, 12)],
        ["3", "A", "delivered", day(6)],
        ["4", "B", "delivered", day(4)],
        ["5", "C", "delivered", day(4)],
        ["6", "D", "delivered", day(4)],
        ["7", "X", "delivered", day(4)],
    ], columns=["event_id", "shipment_id", "type", "ts"])


def line(event_id, ts):
    return f'{{"event_id": "{event_id}", "shipment_id": "A", "type": "delivered", "ts": "{ts}"}}\n'


def test_read_events(tmp_path):
    (tmp_path / "b.jsonl").write_text(line("1", "2026-11-09T00:00:00Z") + '[1]\n{"event_id": "9"}\n')
    (tmp_path / "a.jsonl").write_text(
        line("1", "2026-11-03T10:00:00+03:00") + "\n" + line("2", "2026-11-03T06:00:00Z")
        + line("3", "bad") + line("", "2026-11-03T06:00:00Z") + '{"event_id": "4", "ship\n')
    (tmp_path / "notes.txt").write_text("ignore me")
    events, stats = read_events(tmp_path)
    assert stats == {"files": 2, "lines": 8, "bad_lines": 5, "duplicates": 1, "events": 2}
    assert list(events["event_id"]) == ["2", "1"]
    assert events["ts"][1] == day(3, 12)


def test_read_events_empty_folder(tmp_path):
    events, stats = read_events(tmp_path)
    assert len(events) == 0
    assert stats["files"] == 0


def test_delivery_metrics():
    metrics = delivery_metrics(make_clean(), make_events()).set_index("shipment_id")
    assert metrics.loc["A", "delivered_at"] == day(4, 12)
    assert metrics.loc["A", "transit_hours"] == 36.0
    assert metrics.loc["A", "on_time"] is True
    assert metrics.loc["B", "on_time"] is False
    assert metrics.loc["C", "delivered_at"] is None
    assert metrics.loc["D", "on_time"] is None


def test_carrier_report():
    clean = make_clean()
    metrics = delivery_metrics(clean, make_events())
    carriers = [{"code": "YLD", "name": "Yulduz"}, {"code": "SWF", "name": "Swift Cargo"}]
    report = carrier_report(clean, metrics, carriers, lambda date, currency: 1.0 if currency == "USD" else 100.0)
    swift, yulduz = report.to_dict("records")
    assert swift == {"carrier_code": "SWF", "carrier_name": "Swift Cargo", "shipments": 3, "delivered": 3,
                     "on_time_rate": 0.5, "avg_transit_hours": 28.0, "revenue_usd": 502.0}
    assert yulduz["shipments"] == 0
    assert yulduz["on_time_rate"] is None
    assert yulduz["revenue_usd"] == 0.0
