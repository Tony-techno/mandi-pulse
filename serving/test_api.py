import json
import os
from datetime import date

import numpy as np
import pytest
from fastapi.testclient import TestClient

from serving.api import create_app
from serving.predict import predict

MODEL = {"asof": "2026-11-28", "quantiles": [0.1, 0.5, 0.9],
         "horizons": {"7": {"z": [-1.5, 0.0, 1.8], "n_train": 100}, "14": {"z": [-1.8, 0.0, 2.4], "n_train": 100}},
         "registry": {"name": "m", "version": 3, "alias": "champion", "run_id": "abc"}}
SNAP = {"generated_from": "2026-11-28", "series": [
    {"code": "1", "name": "Wheat", "tier": "smooth", "date": "2026-11-28", "price": 2500.0, "scale": 0.02},
    {"code": "2", "name": "Coriander", "tier": "volatile", "date": "2026-11-20", "price": 10000.0, "scale": 0.3}]}


@pytest.fixture()
def client(tmp_path):
    mp, ip = tmp_path / "model.json", tmp_path / "inputs.json"
    mp.write_text(json.dumps(MODEL))
    ip.write_text(json.dumps(SNAP))
    return TestClient(create_app(mp, ip, today=date(2026, 11, 29)))


def test_health(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["model_version"] == 3 and r["n_series"] == 2


def test_series_sorted_by_name(client):
    assert [s["name"] for s in client.get("/series").json()] == ["Coriander", "Wheat"]


def test_fresh_forecast_matches_predict(client):
    r = client.get("/forecast/1").json()
    assert r["age_days"] == 1 and r["stale"] is False
    for f in r["forecasts"]:
        want = predict(MODEL, 2500.0, 0.02, f["horizon_days"])
        np.testing.assert_allclose([f["p10"], f["p50"], f["p90"]], want, atol=0.006)
        assert f["p10"] < f["p50"] < f["p90"]
    assert [f["forecast_for"] for f in r["forecasts"]] == ["2026-12-05", "2026-12-12"]


def test_stale_and_volatile_are_flagged(client):
    r = client.get("/forecast/2").json()
    assert r["age_days"] == 9 and r["stale"] is True
    assert any("9 days old" in n for n in r["notes"]) and any("moves a lot" in n for n in r["notes"])


def test_unknown_code_is_404(client):
    assert client.get("/forecast/999").status_code == 404


def test_missing_state_fails_loudly(tmp_path):
    with pytest.raises(RuntimeError, match="missing state file"):
        create_app(tmp_path / "nope.json", tmp_path / "nope2.json")


@pytest.mark.skipif(not os.path.exists("serving/state/model.json"), reason="state files not built")
def test_real_state_all_series_ordered():
    c = TestClient(create_app())
    for s in c.get("/series").json():
        for f in c.get(f"/forecast/{s['code']}").json()["forecasts"]:
            assert 0 < f["p10"] < f["p50"] < f["p90"]
