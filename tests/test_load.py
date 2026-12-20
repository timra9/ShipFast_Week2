import datetime as dt
import os
from decimal import Decimal

import pandas as pd
import psycopg
import pytest

from shipfast.cleaning import CLEAN_COLUMNS
from shipfast.load import load_shipments

DSN = os.environ.get("TEST_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="set TEST_DSN to run the PostgreSQL tests")


def make_clean(status, updated_at):
    created_at = dt.datetime(2026, 11, 3, 10, 0)
    return pd.DataFrame([["TEST-1", None, "SWF", "Tashkent", "Bukhara", created_at, None, 1.5, Decimal("10.00"), "USD",
                          status, updated_at]], columns=CLEAN_COLUMNS)


def read_rows():
    with psycopg.connect(DSN) as conn:
        return conn.execute("SELECT status, customer_phone, promised_date FROM shipfast.shipments "
                            "WHERE shipment_id = 'TEST-1'").fetchall()


def test_upsert():
    load_shipments(make_clean("created", dt.datetime(2026, 11, 3)), DSN)
    load_shipments(make_clean("created", dt.datetime(2026, 11, 3)), DSN)
    assert read_rows() == [("created", None, None)]

    load_shipments(make_clean("delivered", dt.datetime(2026, 11, 5)), DSN)
    assert read_rows() == [("delivered", None, None)]

    load_shipments(make_clean("lost", dt.datetime(2026, 11, 4)), DSN)
    load_shipments(make_clean("lost", dt.datetime(2026, 11, 5)), DSN)
    assert read_rows() == [("delivered", None, None)]

    with psycopg.connect(DSN) as conn:
        conn.execute("DELETE FROM shipfast.shipments WHERE shipment_id = 'TEST-1'")
