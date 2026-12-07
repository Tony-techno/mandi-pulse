import os

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from ml.backtest import MIN_TRAIN_DAYS, QUANTILES, forecast_at, summarize
from ml.features import BASE, EXT, HORIZONS, build_panel

BLOCK_DAYS = 30
MIN_TRAIN_ROWS = 1000
CHECK_COLS = ["scale", "r7", "r14", "r30", "dev90", "log_scale", "log_nmk", "month_sin", "month_cos"]


def feature_leak_check(dense):
    cut = pd.Timestamp("2026-03-01")
    d2 = dense.copy()
    m = d2["date"] > cut
    rng = np.random.default_rng(0)
    d2.loc[m, "price"] = rng.uniform(100, 10000, int(m.sum()))
    d2.loc[m, "is_reliable"] = True
    d2.loc[m, "n_markets"] = rng.integers(1, 200, int(m.sum()))
    a, b = build_panel(dense), build_panel(d2)
    sel = (a["date"] <= cut).to_numpy()
    same = np.allclose(
        a.loc[sel, CHECK_COLS].to_numpy(float), b.loc[sel, CHECK_COLS].to_numpy(float), equal_nan=True
    )
    assert same, "features at or before the cut change when later data is corrupted"
    print("feature leak check passed: corrupting every price after 2026-03-01 leaves earlier features unchanged")


def candidate_origins(panel, h, first_origin, lp_arrays):
    cand = panel[
        (panel["date"] >= first_origin)
        & panel["price"].notna()
        & panel[f"fut{h}"].notna()
        & panel["scale"].notna()
    ].copy()
    qs = [forecast_at(lp_arrays[c], int(p), h) for c, p in zip(cand["code"], cand["pos"])]
    keep = np.array([q is not None for q in qs])
    cand = cand[keep].copy()
    arr = np.array([q for q in qs if q is not None])
    for i, col in enumerate(("b10", "b50", "b90")):
        cand[col] = cand["price"].to_numpy() * np.exp(arr[:, i])
    return cand


def fit_predict(train, test, feats, h):
    cols = []
    for q in QUANTILES:
        model = HistGradientBoostingRegressor(
            loss="quantile", quantile=q, max_iter=150, learning_rate=0.05,
            max_depth=3, min_samples_leaf=40, l2_regularization=1.0, random_state=0,
        )
        model.fit(train[feats], train[f"y{h}"])
        cols.append(model.predict(test[feats]))
    return np.sort(np.column_stack(cols), axis=1)


def add_model_forecasts(cand, panel, feats, prefix, h, first_origin, last_date):
    for c in ("10", "50", "90"):
        cand[prefix + c] = np.nan
    for b in pd.date_range(first_origin, last_date, freq=f"{BLOCK_DAYS}D"):
        in_block = (cand["date"] >= b) & (cand["date"] < b + pd.Timedelta(days=BLOCK_DAYS))
        if not in_block.any():
            continue
        train = panel[(panel["date"] + pd.Timedelta(days=h) <= b) & panel[f"y{h}"].notna()]
        if len(train) < MIN_TRAIN_ROWS:
            continue
        assert ((train["date"] + pd.Timedelta(days=h)) <= b).all()
        test = cand[in_block]
        z = fit_predict(train, test, feats, h)
        scaled = test["price"].to_numpy()[:, None] * np.exp(test["scale"].to_numpy()[:, None] * z)
        cand.loc[in_block, [prefix + "10", prefix + "50", prefix + "90"]] = scaled
    return cand


METHODS = {"base": ("b10", "b50", "b90"), "gbm": ("g10", "g50", "g90"), "ext": ("e10", "e50", "e90")}


def evaluate(cand, h):
    rows = []
    for (code, name, tier), g in cand.groupby(["code", "name", "tier"]):
        res = {"series": name[:22], "tier": tier, "horizon": h, "origins": len(g)}
        for label, cols in METHODS.items():
            d = pd.DataFrame(
                {"p0": g["price"], "y": g[f"fut{h}"], "q10": g[cols[0]], "q50": g[cols[1]], "q90": g[cols[2]]}
            )
            s = summarize(d)
            res[f"pin_{label}"] = s["pinball_%"]
            res[f"cov_{label}"] = s["coverage_%"]
            res["persist_err"] = s["persist_err_%"]
        rows.append(res)
    return pd.DataFrame(rows)


def main():
    dense = pd.read_parquet("data/series_daily.parquet")
    feature_leak_check(dense)
    panel = build_panel(dense)
    lp_arrays = {c: g.sort_values("pos")["lp"].to_numpy(float) for c, g in panel.groupby("code")}
    first_origin = panel["date"].min() + pd.Timedelta(days=MIN_TRAIN_DAYS)
    last_date = panel["date"].max()
    frames = []
    for h in HORIZONS:
        cand = candidate_origins(panel, h, first_origin, lp_arrays)
        cand = add_model_forecasts(cand, panel, BASE, "g", h, first_origin, last_date)
        cand = add_model_forecasts(cand, panel, EXT, "e", h, first_origin, last_date)
        before = len(cand)
        cand = cand.dropna(subset=["g10", "g50", "g90", "e10", "e50", "e90"])
        print(f"horizon {h}: {len(cand)} common origins ({before - len(cand)} dropped for missing model forecasts)", flush=True)
        frames.append(evaluate(cand, h))
    ev = pd.concat(frames, ignore_index=True)
    show = ["series", "tier", "horizon", "origins", "persist_err", "pin_base", "pin_gbm", "pin_ext", "cov_base", "cov_gbm", "cov_ext"]
    print(ev[show].round(1).sort_values(["horizon", "series"]).to_string(index=False))
    print("\nMedian across series, by tier and horizon:")
    print(ev.groupby(["tier", "horizon"])[show[3:]].median().round(1).to_string())
    for h in HORIZONS:
        e = ev[ev["horizon"] == h]
        print(
            f"\nhorizon {h}d: pinball loss below the range baseline in {int((e['pin_gbm'] < e['pin_base']).sum())} of {len(e)} series (price features), "
            f"{int((e['pin_ext'] < e['pin_base']).sum())} of {len(e)} (plus calendar and market count); "
            f"median ratio to baseline {np.median(e['pin_gbm'] / e['pin_base']):.2f} and {np.median(e['pin_ext'] / e['pin_base']):.2f}"
        )
    os.makedirs("ml/results", exist_ok=True)
    ev.to_csv("ml/results/model_backtest.csv", index=False)
    print("\nsaved ml/results/model_backtest.csv")


if __name__ == "__main__":
    main()
