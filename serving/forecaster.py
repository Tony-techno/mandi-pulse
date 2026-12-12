import numpy as np
import pandas as pd

from ml.features import HORIZONS

QUANTILES = (0.1, 0.5, 0.9)
MIN_TRAIN_ROWS = 1000


def fit(panel, asof):
    """Quantiles of standardized h-day log price changes, using only outcomes known by asof."""
    asof = pd.Timestamp(asof)
    horizons = {}
    for h in HORIZONS:
        known = (panel["date"] + pd.Timedelta(days=h) <= asof) & panel[f"y{h}"].notna()
        train = panel[known]
        if len(train) < MIN_TRAIN_ROWS:
            raise ValueError(f"only {len(train)} training rows for horizon {h} as of {asof.date()}")
        z = np.quantile(train[f"y{h}"], QUANTILES)
        horizons[str(h)] = {"z": [float(v) for v in z], "n_train": int(len(train))}
    return {"asof": asof.date().isoformat(), "quantiles": list(QUANTILES), "horizons": horizons}


def predict(model, price, scale, horizon):
    z = np.array(model["horizons"][str(horizon)]["z"])
    return np.asarray(price, float)[..., None] * np.exp(np.asarray(scale, float)[..., None] * z)


def forecast_at(panel, model, code, date):
    row = panel[(panel["code"] == code) & (panel["date"] == pd.Timestamp(date))]
    if row.empty:
        return None
    price, scale = row.iloc[0]["price"], row.iloc[0]["scale"]
    if pd.isna(price) or pd.isna(scale):
        return None
    out = {}
    for h in model["horizons"]:
        p10, p50, p90 = predict(model, price, scale, int(h))
        out[h] = {"p10": float(p10), "p50": float(p50), "p90": float(p90)}
    return {"code": code, "date": pd.Timestamp(date).date().isoformat(), "price": float(price), "forecasts": out}


def forecast_latest(panel, model, code):
    rows = panel[(panel["code"] == code) & panel["price"].notna() & panel["scale"].notna()]
    if rows.empty:
        return None
    return forecast_at(panel, model, code, rows["date"].max())
