import os

import numpy as np
import pandas as pd
import pytest

from ml.features import build_panel
from serving.forecaster import fit, forecast_latest, predict
from serving.inputs import build_snapshot, load, save

DATA = "data/series_daily.parquet"
needs_data = pytest.mark.skipif(not os.path.exists(DATA), reason="data/series_daily.parquet not built")


@pytest.fixture(scope="module")
def panel():
    return build_panel(pd.read_parquet(DATA))


@needs_data
def test_snapshot_covers_all_series(panel):
    snap = build_snapshot(panel)
    assert len(snap["series"]) == panel["code"].nunique() == 18
    assert all(s["price"] > 0 and s["scale"] > 0 for s in snap["series"])


@needs_data
def test_snapshot_forecast_equals_forecast_latest(panel):
    model = fit(panel, panel["date"].max())
    for s in build_snapshot(panel)["series"]:
        want = forecast_latest(panel, model, s["code"])
        assert want["date"] == s["date"]
        for h in ("7", "14"):
            got = predict(model, s["price"], s["scale"], int(h))
            expected = [want["forecasts"][h][k] for k in ("p10", "p50", "p90")]
            np.testing.assert_allclose(got, expected, rtol=1e-12)


def test_save_and_load_roundtrip(tmp_path):
    snap = {"generated_from": "2026-11-28", "series": [
        {"code": "1", "name": "Wheat", "tier": "smooth", "date": "2026-11-28", "price": 2500.0, "scale": 0.02}]}
    assert load(save(snap, tmp_path / "x" / "snap.json")) == snap
