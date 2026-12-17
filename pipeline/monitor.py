import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from ingestion.db import connect
from ml.features import HORIZONS, build_panel

MODEL_PATH = Path("serving/state/model.json")
WINDOW_DAYS = 60
MIN_ORIGINS = 300
WARN_OUTSIDE, ALERT_OUTSIDE, LOW_OUTSIDE = 0.30, 0.38, 0.08  # provisional; 0.20 is expected
VOL_SPIKE_RATIO = 2.0


def window_stats(panel, z, h, end, window_days=WINDOW_DAYS):
    """Share of recent realized standardized h-day changes below the fitted 10th / above the 90th percentile."""
    end = pd.Timestamp(end)
    known = panel[f"y{h}"].notna()
    w = panel[(panel["date"] > end - pd.Timedelta(days=window_days))
              & (panel["date"] + pd.Timedelta(days=h) <= end) & known]
    if len(w) == 0:
        return {"n": 0, "series": 0, "below": np.nan, "above": np.nan, "outside": np.nan, "median_std": np.nan}
    y = w[f"y{h}"]
    below, above = float((y < z[0]).mean()), float((y > z[2]).mean())
    return {"n": len(w), "series": int(w["code"].nunique()), "below": below, "above": above,
            "outside": below + above, "median_std": float(y.median())}


def input_checks(panel, end):
    end = pd.Timestamp(end)
    ok = panel[panel["scale"].notna()]
    latest = ok.sort_values("date").groupby("code").tail(1).set_index("code")
    typical = ok.groupby("code")["scale"].median()
    spikes = int((latest["scale"] / typical.reindex(latest.index) > VOL_SPIKE_RATIO).sum())
    recent = panel[panel["date"] > end - pd.Timedelta(days=30)]
    return {"vol_spike_series": spikes, "reliable_share_30d": float(recent["price"].notna().mean())}


def classify(stats):
    if stats["n"] < MIN_ORIGINS:
        return "insufficient"
    o = stats["outside"]
    if o > ALERT_OUTSIDE or o < LOW_OUTSIDE:
        return "alert"
    return "warn" if o > WARN_OUTSIDE else "ok"


SQL = ("INSERT INTO ops.model_monitor (data_through, model_ref, horizon_days, window_days, n_origins, "
       "share_below, share_above, outside_share, median_std_change, vol_spike_series, reliable_share_30d, status) "
       "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
       "ON CONFLICT (data_through, model_ref, horizon_days) DO UPDATE SET checked_at = now(), "
       "n_origins = EXCLUDED.n_origins, share_below = EXCLUDED.share_below, share_above = EXCLUDED.share_above, "
       "outside_share = EXCLUDED.outside_share, median_std_change = EXCLUDED.median_std_change, "
       "vol_spike_series = EXCLUDED.vol_spike_series, reliable_share_30d = EXCLUDED.reliable_share_30d, "
       "status = EXCLUDED.status")


def nn(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else x


def check(panel, model):
    end = panel["date"].max()
    inputs = input_checks(panel, end)
    ref = f"{model['registry']['name']} v{model['registry']['version']}"
    rows = []
    for h in HORIZONS:
        s = window_stats(panel, model["horizons"][str(h)]["z"], h, end)
        rows.append((end.date(), ref, h, WINDOW_DAYS, s["n"], nn(s["below"]), nn(s["above"]), nn(s["outside"]),
                     nn(s["median_std"]), inputs["vol_spike_series"], inputs["reliable_share_30d"], classify(s)))
    return rows


def record(rows, conn=None):
    own = conn is None
    conn = conn or connect()
    try:
        with conn.cursor() as cur:
            for r in rows:
                cur.execute(SQL, r)
        if own:
            conn.commit()
    finally:
        if own:
            conn.close()


def history(panel, model):
    rows = []
    for h in HORIZONS:
        z = model["horizons"][str(h)]["z"]
        w = panel[panel[f"y{h}"].notna()]
        for month, y in w.groupby(w["date"].dt.to_period("M"))[f"y{h}"]:
            rows.append({"month": str(month), "h": h, "n": len(y),
                         "outside": 100 * float(((y < z[0]) | (y > z[2])).mean())})
    d = pd.DataFrame(rows)
    return d.pivot(index="month", columns="h", values="outside").round(1), d.pivot(index="month", columns="h", values="n")


def pct(v):
    return "n/a" if v is None else f"{100 * v:.1f}%"


def main():
    panel = build_panel(pd.read_parquet("data/series_daily.parquet"))
    model = json.loads(MODEL_PATH.read_text())
    if "--history" in sys.argv:
        t, n = history(panel, model)
        print("Share of realized standardized changes outside the fitted 10th-90th range, % (20 expected):")
        print(t.to_string())
        print("\nOrigins per month:")
        print(n.to_string())
        return
    rows = check(panel, model)
    record(rows)
    for r in rows:
        med = "n/a" if r[8] is None else f"{r[8]:.3f}"
        print(f"data through {r[0]}, horizon {r[2]}d: {r[4]} origins, outside {pct(r[7])} "
              f"(below {pct(r[5])}, above {pct(r[6])}), median standardized change {med}, status {r[11]}")
    print(f"volatility spikes (latest volatility over 2x typical): {rows[0][9]} series; "
          f"reliable share of the last 30 days: {rows[0][10]:.2f}")


if __name__ == "__main__":
    main()
