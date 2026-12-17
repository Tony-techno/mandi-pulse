import pandas as pd
import pytest

from pipeline.score_forecasts import load_outcomes, matured, per_series, verdict


def test_hand_computed_pinball_and_coverage():
    m = pd.DataFrame([{"method": "volatility_scaled", "h": 7, "code": "1", "name": "W", "tier": "smooth",
                       "origin_date": pd.Timestamp("2026-12-01"), "p0": 100.0, "y": 105.0,
                       "p10": 90.0, "p50": 100.0, "p90": 110.0}])
    r = per_series(m).iloc[0]
    # by hand: q10 loss 1.5, q50 loss 2.5, q90 loss 0.5; mean 1.5, as a percent of the price of 100
    assert r["pinball"] == pytest.approx(1.5, rel=1e-9)
    assert r["coverage"] == 100.0


def test_only_matured_forecasts_with_outcomes_are_scored():
    fc = pd.DataFrame({"code": ["1", "1"], "target_date": pd.to_datetime(["2026-12-08", "2026-12-15"])})
    out = pd.DataFrame({"code": ["1"], "target_date": pd.to_datetime(["2026-12-08"]), "y": [100.0]})
    assert len(matured(fc, out)) == 1


def test_unreliable_outcomes_are_dropped(tmp_path):
    p = tmp_path / "s.parquet"
    pd.DataFrame({"commodity_code": ["1", "1"], "date": pd.to_datetime(["2026-12-01", "2026-12-02"]),
                  "price": [10.0, 11.0], "is_reliable": [True, False]}).to_parquet(p)
    assert len(load_outcomes(p)) == 1


def make_ps(ratio, vol_cov=80.0):
    rows = []
    for h in (7, 14):
        for i in range(18):
            tier = "volatile" if i < 4 else "smooth"
            base = {"h": h, "code": str(i), "name": f"s{i}", "tier": tier, "origins": 50}
            rows.append({**base, "method": "volatility_scaled", "pinball": 1.0, "coverage": 80.0})
            rows.append({**base, "method": "gbm_tuned", "pinball": ratio, "coverage": vol_cov})
    return pd.DataFrame(rows)


def test_verdict_rule():
    assert verdict(make_ps(0.95), 60)["pass"] is True
    assert verdict(make_ps(0.99), 60)["pass"] is False
    assert verdict(make_ps(0.95, vol_cov=70), 60)["pass"] is False
    v = verdict(make_ps(0.95), 10)
    assert v["ready"] is False and v["pass"] is False


def test_rule_rows_start_at_the_aligned_origin():
    from pipeline.score_forecasts import RULE_FROM_ORIGIN, rule_rows

    m = pd.DataFrame({"origin_date": pd.to_datetime(["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"])})
    assert list(rule_rows(m)["origin_date"]) == list(pd.to_datetime(["2026-12-17", "2026-12-18"]))
    assert RULE_FROM_ORIGIN == pd.Timestamp("2026-12-17")
