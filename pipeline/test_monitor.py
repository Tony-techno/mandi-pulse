import os

import pandas as pd
import pytest

from ingestion.db import connect
from ml.features import build_panel
from pipeline.monitor import MIN_ORIGINS, classify, record, window_stats
from serving.forecaster import fit

DATA = "data/series_daily.parquet"
Z = [-1.0, 0.0, 1.0]


def synth():
    dates = pd.date_range("2026-01-01", periods=100)
    y = [-3.0] * 10 + [0.0] * 80 + [3.0] * 10
    return dates, pd.DataFrame({"date": dates, "code": "1", "y7": y})


def test_window_stats_known_shares():
    dates, p = synth()
    s = window_stats(p, Z, 7, dates[-1] + pd.Timedelta(days=7), window_days=1000)
    assert s["n"] == 100
    assert s["below"] == pytest.approx(0.10) and s["above"] == pytest.approx(0.10)
    assert s["outside"] == pytest.approx(0.20)


def test_rows_whose_outcome_is_not_yet_known_are_excluded():
    dates, p = synth()
    s = window_stats(p, Z, 7, dates[-1], window_days=1000)
    assert s["n"] == 93
    assert s["above"] == pytest.approx(3 / 93)


def test_classify_levels():
    base = {"n": MIN_ORIGINS}
    assert classify({"n": 10, "outside": 0.5}) == "insufficient"
    assert classify({**base, "outside": 0.20}) == "ok"
    assert classify({**base, "outside": 0.33}) == "warn"
    assert classify({**base, "outside": 0.40}) == "alert"
    assert classify({**base, "outside": 0.05}) == "alert"


@pytest.mark.skipif(not os.path.exists(DATA), reason="no data")
def test_window_stats_agrees_with_fit_on_its_own_training_rows():
    panel = build_panel(pd.read_parquet(DATA))
    asof = panel["date"].max()
    model = fit(panel, asof)
    for h in (7, 14):
        info = model["horizons"][str(h)]
        s = window_stats(panel, info["z"], h, asof, window_days=100000)
        assert s["n"] == info["n_train"]
        assert s["below"] == pytest.approx(0.10, abs=0.005) and s["above"] == pytest.approx(0.10, abs=0.005)


def test_record_is_idempotent_and_rolls_back():
    row = (pd.Timestamp("1999-01-01").date(), "test v1", 7, 60, 400, 0.1, 0.1, 0.2, 0.0, 1, 0.9, "ok")
    try:
        conn = connect()
    except Exception:
        pytest.skip("database not reachable")
    try:
        record([row], conn)
        record([row], conn)
        with conn.cursor() as cur:
            cur.execute("select count(*) from ops.model_monitor where model_ref = 'test v1'")
            assert cur.fetchone()[0] == 1
    finally:
        conn.rollback()
        conn.close()
