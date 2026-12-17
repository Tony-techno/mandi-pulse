import json
import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ingestion.db import connect
from ml.features import build_panel
from pipeline.forecast_log import MODEL_PATH, build_rows, insert
from serving.api import create_app

needs_state = pytest.mark.skipif(
    not (os.path.exists("data/series_daily.parquet") and MODEL_PATH.exists()), reason="state not built")


@pytest.fixture(scope="module")
def built():
    panel = build_panel(pd.read_parquet("data/series_daily.parquet"))
    return build_rows(panel, json.loads(MODEL_PATH.read_text()))


@needs_state
def test_row_count_and_ordering(built):
    rows, skipped = built
    assert len(rows) + 4 * len(skipped) == 72
    for r in rows:
        assert 0 < r[9] < r[10] < r[11]


@needs_state
def test_volatility_scaled_rows_equal_the_served_forecast(built):
    rows, _ = built
    client = TestClient(create_app())
    for r in [x for x in rows if x[0] == "volatility_scaled"]:
        served = {f["horizon_days"]: f for f in client.get(f"/forecast/{r[2]}").json()["forecasts"]}[r[6]]
        np.testing.assert_allclose([r[9], r[10], r[11]], [served["p10"], served["p50"], served["p90"]], atol=0.006)


@needs_state
def test_target_date_is_origin_plus_horizon(built):
    for r in built[0]:
        assert (pd.Timestamp(r[7]) - pd.Timestamp(r[5])).days == r[6]


def test_insert_is_idempotent_and_rolls_back():
    row = ("volatility_scaled", "test", "T1", "Test", "smooth", pd.Timestamp("1999-01-01").date(), 7,
           pd.Timestamp("1999-01-08").date(), 100.0, 90.0, 100.0, 110.0)
    try:
        conn = connect()
    except Exception:
        pytest.skip("database not reachable")
    try:
        assert insert([row], conn) == 1
        assert insert([row], conn) == 0
    finally:
        conn.rollback()
        conn.close()


@needs_state
def test_gbm_rows_use_the_champion_fit_date(built):
    champion_asof = json.loads(MODEL_PATH.read_text())["asof"]
    assert {r[1] for r in built[0] if r[0] == "gbm_tuned"} == {f"gbm fit as of {champion_asof}"}
