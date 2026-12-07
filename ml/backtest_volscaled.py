import os

import numpy as np
import pandas as pd

from ml.backtest import MIN_TRAIN_DAYS, QUANTILES, summarize
from ml.backtest_model import BLOCK_DAYS, MIN_TRAIN_ROWS, add_model_forecasts, candidate_origins
from ml.features import BASE, HORIZONS, build_panel


def add_volscaled(cand, panel, h, first_origin, last_date):
    for c in ("v10", "v50", "v90"):
        cand[c] = np.nan
    for b in pd.date_range(first_origin, last_date, freq=f"{BLOCK_DAYS}D"):
        in_block = (cand["date"] >= b) & (cand["date"] < b + pd.Timedelta(days=BLOCK_DAYS))
        if not in_block.any():
            continue
        train = panel[(panel["date"] + pd.Timedelta(days=h) <= b) & panel[f"y{h}"].notna()]
        if len(train) < MIN_TRAIN_ROWS:
            continue
        q = np.quantile(train[f"y{h}"], QUANTILES)
        test = cand[in_block]
        cand.loc[in_block, ["v10", "v50", "v90"]] = test["price"].to_numpy()[:, None] * np.exp(
            test["scale"].to_numpy()[:, None] * q[None, :]
        )
    return cand


METHODS = {"base": ("b10", "b50", "b90"), "vol": ("v10", "v50", "v90"), "gbm": ("g10", "g50", "g90")}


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
        rows.append(res)
    return pd.DataFrame(rows)


def main():
    dense = pd.read_parquet("data/series_daily.parquet")
    panel = build_panel(dense)
    lp_arrays = {c: g.sort_values("pos")["lp"].to_numpy(float) for c, g in panel.groupby("code")}
    first_origin = panel["date"].min() + pd.Timedelta(days=MIN_TRAIN_DAYS)
    last_date = panel["date"].max()
    frames = []
    for h in HORIZONS:
        cand = candidate_origins(panel, h, first_origin, lp_arrays)
        cand = add_model_forecasts(cand, panel, BASE, "g", h, first_origin, last_date)
        cand = add_volscaled(cand, panel, h, first_origin, last_date)
        before = len(cand)
        cand = cand.dropna(subset=["g10", "g50", "g90", "v10", "v50", "v90"])
        print(f"horizon {h}: {len(cand)} common origins ({before - len(cand)} dropped)", flush=True)
        frames.append(evaluate(cand, h))
    ev = pd.concat(frames, ignore_index=True)
    show = ["series", "tier", "horizon", "origins", "pin_base", "pin_vol", "pin_gbm", "cov_base", "cov_vol", "cov_gbm"]
    print(ev[show].round(1).sort_values(["horizon", "series"]).to_string(index=False))
    print("\nMedian across series, by tier and horizon:")
    print(ev.groupby(["tier", "horizon"])[show[3:]].median().round(1).to_string())
    for h in HORIZONS:
        e = ev[ev["horizon"] == h]
        n = len(e)
        print(
            f"\nhorizon {h}d: vol-scaled beats the old baseline in {int((e['pin_vol'] < e['pin_base']).sum())} of {n}; "
            f"GBM beats vol-scaled in {int((e['pin_gbm'] < e['pin_vol']).sum())} of {n} "
            f"(median GBM/vol ratio {np.median(e['pin_gbm'] / e['pin_vol']):.3f}); "
            f"GBM beats the old baseline in {int((e['pin_gbm'] < e['pin_base']).sum())} of {n}"
        )
    os.makedirs("ml/results", exist_ok=True)
    ev.to_csv("ml/results/volscaled_backtest.csv", index=False)
    print("\nsaved ml/results/volscaled_backtest.csv")


if __name__ == "__main__":
    main()
