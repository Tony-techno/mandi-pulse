import os

import numpy as np
import pandas as pd
import pytest

from ml.backtest import MIN_TRAIN_DAYS
from ml.backtest_model import candidate_origins
from ml.backtest_volscaled import add_volscaled
from ml.features import build_panel
from serving.forecaster import fit, forecast_at, forecast_latest, predict

DATA = "data/series_daily.parquet"
needs_data = pytest.mark.skipif(not os.path.exists(DATA), reason="data/series_daily.parquet not built")


@pytest.fixture(scope="module")
def dense():
    return pd.read_parquet(DATA)


@pytest.fixture(scope="module")
def panel(dense):
    return build_panel(dense)


def test_prediction_scales_with_price_and_is_ordered():
    model = {"horizons": {"7": {"z": [-0.5, 0.0, 0.6]}}}
    a = predict(model, 100.0, 0.05, 7)
    b = predict(model, 200.0, 0.05, 7)
    np.testing.assert_allclose(b, 2 * a)
    assert a[0] < a[1] < a[2]


@needs_data
def test_fit_quantiles_ordered(panel):
    model = fit(panel, panel["date"].max())
    for h in ("7", "14"):
        z = model["horizons"][h]["z"]
        assert z[0] < z[1] < z[2]
        assert model["horizons"][h]["n_train"] > 1000


@needs_data
def test_no_future_leak(dense, panel):
    asof = pd.Timestamp("2026-03-01")
    corrupted = dense.copy()
    later = corrupted["date"] > asof
    rng = np.random.default_rng(0)
    corrupted.loc[later, "price"] = rng.uniform(100, 10000, int(later.sum()))
    corrupted.loc[later, "is_reliable"] = True
    assert fit(panel, asof) == fit(build_panel(corrupted), asof)


@needs_data
@pytest.mark.parametrize("h", [7, 14])
def test_matches_backtest(panel, h):
    lp = {c: g.sort_values("pos")["lp"].to_numpy(float) for c, g in panel.groupby("code")}
    first = panel["date"].min() + pd.Timedelta(days=MIN_TRAIN_DAYS)
    last = panel["date"].max()
    cand = add_volscaled(candidate_origins(panel, h, first, lp), panel, h, first, last)
    start = pd.date_range(first, last, freq="30D")[6]
    block = cand[(cand["date"] >= start) & (cand["date"] < start + pd.Timedelta(days=30))]
    block = block.dropna(subset=["v10", "v50", "v90"])
    assert len(block) > 100
    model = fit(panel, start)
    for _, r in block.iterrows():
        out = forecast_at(panel, model, r["code"], r["date"])["forecasts"][str(h)]
        np.testing.assert_allclose([out["p10"], out["p50"], out["p90"]], [r["v10"], r["v50"], r["v90"]], rtol=1e-9)


@needs_data
def test_latest_forecast_for_wheat(panel):
    model = fit(panel, panel["date"].max())
    code = panel.loc[panel["name"] == "Wheat", "code"].iloc[0]
    out = forecast_latest(panel, model, code)
    assert out is not None
    f = out["forecasts"]["7"]
    assert f["p10"] < f["p50"] < f["p90"]
    assert (panel["date"].max() - pd.Timestamp(out["date"])).days <= 7
