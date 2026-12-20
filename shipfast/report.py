"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    """T8. One row per carrier in carriers.json, sorted by carrier_code. get_rate(date, currency) -> float."""
    not_cancelled = clean[clean["status"] != "cancelled"]
    data = not_cancelled.merge(metrics, on="shipment_id", how="left")

    rows = []
    for carrier in sorted(carriers, key=lambda c: c["code"]):
        shipments = data[data["carrier_code"] == carrier["code"]]
        delivered = shipments[shipments["delivered_at"].notna()]
        on_time = shipments["on_time"].dropna()

        on_time_rate = None
        if len(on_time) > 0:
            on_time_rate = round(int(on_time.sum()) / len(on_time), 4)

        avg_transit_hours = None
        if len(delivered) > 0:
            avg_transit_hours = round(float(delivered["transit_hours"].mean()), 2)

        revenue = 0.0
        for cost, created_at, currency in zip(shipments["cost"], shipments["created_at"], shipments["currency"]):
            revenue += float(cost) / get_rate(created_at.date(), currency)

        rows.append({
            "carrier_code": carrier["code"],
            "carrier_name": carrier["name"],
            "shipments": len(shipments),
            "delivered": len(delivered),
            "on_time_rate": on_time_rate,
            "avg_transit_hours": avg_transit_hours,
            "revenue_usd": round(revenue, 2),
        })

    report = pd.DataFrame(rows, columns=REPORT_COLUMNS, dtype=object)
    return report.astype({"shipments": int, "delivered": int, "revenue_usd": float})
