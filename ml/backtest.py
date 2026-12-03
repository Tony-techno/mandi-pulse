import os

import numpy as np
import pandas as pd

HORIZONS = (7, 14)
QUANTILES = (0.1, 0.5, 0.9)
MIN_TRAIN_DAYS = 300
LOOKBACK = 180
MIN_HISTORY = 30


def forecast_at(lp, t, h):
    """10/50/90 percentile of past h-day log price changes, using lp[:t+1] only."""
    changes = lp[h : t + 1] - lp[: t + 1 - h]
    hist = changes[max(0, t - h - LOOKBACK) :]
    hist = hist[~np.isnan(hist)]
    if len(hist) < MIN_HISTORY:
        return None
    return np.quantile(hist, QUANTILES)


def pinball(y, pred, q):
    d = y - pred
    return np.maximum(q * d, (q - 1) * d)


def backtest_series(price, h):
    lp = np.log(price)
    rows = []
    for t in range(MIN_TRAIN_DAYS, len(price) - h):
        if np.isnan(price[t]) or np.isnan(price[t + h]):
            continue
        qs = forecast_at(lp, t, h)
        if qs is None:
            continue
        pred = price[t] * np.exp(qs)
        rows.append((t, price[t], price[t + h], pred[0], pred[1], pred[2]))
    return pd.DataFrame(rows, columns=["t", "p0", "y", "q10", "q50", "q90"])


def summarize(df):
    y, p0 = df["y"].to_numpy(), df["p0"].to_numpy()
    loss = np.mean(
        [pinball(y, df[c].to_numpy(), q) / p0 for q, c in zip(QUANTILES, ("q10", "q50", "q90"))], axis=0
    )
    return {
        "origins": len(df),
        "persist_err_%": 100 * np.median(np.abs(y - p0) / p0),
        "range_med_err_%": 100 * np.median(np.abs(y - df["q50"].to_numpy()) / p0),
        "coverage_%": 100 * np.mean((y >= df["q10"]) & (y <= df["q90"])),
        "width_%": 100 * np.median((df["q90"] - df["q10"]) / p0),
        "pinball_%": 100 * loss.mean(),
    }


def leak_check(price):
    lp = np.log(price)
    t = 450
    base = forecast_at(lp, t, 14)
    corrupted = lp.copy()
    corrupted[t + 1 :] = np.random.default_rng(0).normal(size=len(lp) - t - 1)
    assert base is not None and np.allclose(base, forecast_at(corrupted, t, 14)), "forecast sees the future"
    print("leak check passed: corrupting all prices after the origin does not change the forecast")


def main():
    dense = pd.read_parquet("data/series_daily.parquet")
    results = []
    checked = False
    for (code, name, tier), g in dense.groupby(["commodity_code", "display_name", "quality_tier"]):
        price = g.sort_values("date")["price"].where(g.sort_values("date")["is_reliable"]).to_numpy(float)
        if not checked:
            leak_check(np.where(np.isnan(price), np.nanmedian(price), price))
            checked = True
        for h in HORIZONS:
            res = summarize(backtest_series(price, h))
            res.update({"series": name[:26], "tier": tier, "horizon": h})
            results.append(res)
    out = pd.DataFrame(results)
    cols = ["series", "tier", "horizon", "origins", "persist_err_%", "range_med_err_%", "coverage_%", "width_%", "pinball_%"]
    out = out[cols].round(1)
    print(out.sort_values(["horizon", "series"]).to_string(index=False))
    print("\nMedian across series, by tier and horizon:")
    print(out.groupby(["tier", "horizon"])[["origins", "persist_err_%", "range_med_err_%", "coverage_%", "width_%", "pinball_%"]].median().round(1).to_string())
    os.makedirs("ml/results", exist_ok=True)
    out.to_csv("ml/results/baseline_backtest.csv", index=False)
    print("\nsaved ml/results/baseline_backtest.csv")


if __name__ == "__main__":
    main()
