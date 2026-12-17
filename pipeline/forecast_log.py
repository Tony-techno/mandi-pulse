import json
from pathlib import Path

import numpy as np
import pandas as pd

from ingestion.db import connect
from ml.features import HORIZONS, build_panel
from ml.tune_gbm import fit_predict as gbm_fit_predict
from serving.predict import predict

TUNED = dict(max_depth=2, max_iter=100, learning_rate=0.03, min_samples_leaf=20, l2_regularization=1.0)
STALE_DAYS = 3
MODEL_PATH = Path("serving/state/model.json")
SQL = (
    "INSERT INTO ops.forecast_log (method, model_ref, series_code, series_name, tier, origin_date, "
    "horizon_days, target_date, price_at_origin, p10, p50, p90) "
    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
    "ON CONFLICT (method, series_code, origin_date, horizon_days) DO NOTHING"
)


def latest_rows(panel):
    ok = panel[panel["price"].notna() & panel["scale"].notna()]
    return ok.sort_values("date").groupby("code", as_index=False).tail(1)


def build_rows(panel, champion):
    asof = panel["date"].max()
    latest = latest_rows(panel)
    fresh = latest[(asof - latest["date"]).dt.days <= STALE_DAYS]
    skipped = sorted(set(latest["name"]) - set(fresh["name"]))
    ref = f"{champion['registry']['name']} v{champion['registry']['version']}"
    fit_asof = pd.Timestamp(champion["asof"])
    rows = []
    for h in HORIZONS:
        train = panel[(panel["date"] + pd.Timedelta(days=h) <= fit_asof) & panel[f"y{h}"].notna()]
        z = gbm_fit_predict(train, fresh, h, TUNED)
        gbm = fresh["price"].to_numpy(float)[:, None] * np.exp(fresh["scale"].to_numpy(float)[:, None] * z)
        for i, r in enumerate(fresh.itertuples()):
            vol = predict(champion, r.price, r.scale, h)
            both = (("volatility_scaled", ref, vol), ("gbm_tuned", f"gbm fit as of {fit_asof.date()}", gbm[i]))
            for method, model_ref, q in both:
                rows.append((method, model_ref, str(r.code), r.name, r.tier, r.date.date(), h,
                             (r.date + pd.Timedelta(days=h)).date(), float(r.price),
                             float(q[0]), float(q[1]), float(q[2])))
    return rows, skipped


def insert(rows, conn=None):
    own = conn is None
    conn = conn or connect()
    try:
        n = 0
        with conn.cursor() as cur:
            for r in rows:
                cur.execute(SQL, r)
                n += cur.rowcount
        if own:
            conn.commit()
        return n
    finally:
        if own:
            conn.close()


def main():
    panel = build_panel(pd.read_parquet("data/series_daily.parquet"))
    rows, skipped = build_rows(panel, json.loads(MODEL_PATH.read_text()))
    n = insert(rows)
    print(f"data through {panel['date'].max().date()}: built {len(rows)} forecasts, inserted {n} new")
    print("skipped as stale:", skipped or "none")


if __name__ == "__main__":
    main()
