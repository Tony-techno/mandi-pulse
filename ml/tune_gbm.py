import itertools
import os
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from ml.backtest import MIN_TRAIN_DAYS, QUANTILES, summarize
from ml.backtest_model import BLOCK_DAYS, MIN_TRAIN_ROWS, candidate_origins
from ml.backtest_volscaled import add_volscaled
from ml.features import BASE, HORIZONS, build_panel

N_CONFIGS = 24
SEL_FRACTION = 0.6
COV_LOW, COV_HIGH = 77.0, 83.0
ORIGINAL = dict(max_iter=150, learning_rate=0.05, max_depth=3, min_samples_leaf=40, l2_regularization=1.0)
GRID = dict(
    max_depth=(2, 3, 4, 5),
    max_iter=(100, 200, 300),
    learning_rate=(0.03, 0.05, 0.1),
    min_samples_leaf=(20, 40, 80, 160),
    l2_regularization=(0.0, 1.0, 5.0, 20.0),
)


def make_configs():
    combos = list(itertools.product(*GRID.values()))
    pick = np.random.default_rng(0).choice(len(combos), N_CONFIGS, replace=False)
    return [dict(zip(GRID.keys(), combos[i])) for i in sorted(pick)]


def fit_predict(train, test, h, params):
    cols = []
    for q in QUANTILES:
        model = HistGradientBoostingRegressor(loss="quantile", quantile=q, random_state=0, **params)
        model.fit(train[BASE], train[f"y{h}"])
        cols.append(model.predict(test[BASE]))
    return np.sort(np.column_stack(cols), axis=1)


def forecast_blocks(cand, panel, h, params, starts):
    out = cand.copy()
    for c in ("g10", "g50", "g90"):
        out[c] = np.nan
    for b in starts:
        in_block = (out["date"] >= b) & (out["date"] < b + pd.Timedelta(days=BLOCK_DAYS))
        if not in_block.any():
            continue
        train = panel[(panel["date"] + pd.Timedelta(days=h) <= b) & panel[f"y{h}"].notna()]
        if len(train) < MIN_TRAIN_ROWS:
            continue
        assert ((train["date"] + pd.Timedelta(days=h)) <= b).all()
        test = out[in_block]
        z = fit_predict(train, test, h, params)
        scaled = test["price"].to_numpy()[:, None] * np.exp(test["scale"].to_numpy()[:, None] * z)
        out.loc[in_block, ["g10", "g50", "g90"]] = scaled
    return out.dropna(subset=["g10", "g50", "g90"])


def per_series(df, cols):
    rows = []
    for (code, name, tier), g in df.groupby(["code", "name", "tier"]):
        d = pd.DataFrame({"p0": g["price"], "y": g["fut"], "q10": g[cols[0]], "q50": g[cols[1]], "q90": g[cols[2]]})
        s = summarize(d)
        rows.append({"series": name[:22], "tier": tier, "origins": len(d), "pin": s["pinball_%"], "cov": s["coverage_%"]})
    return pd.DataFrame(rows)


def prepare():
    dense = pd.read_parquet("data/series_daily.parquet")
    panel = build_panel(dense)
    lp_arrays = {c: g.sort_values("pos")["lp"].to_numpy(float) for c, g in panel.groupby("code")}
    first_origin = panel["date"].min() + pd.Timedelta(days=MIN_TRAIN_DAYS)
    last_date = panel["date"].max()
    cutoff = first_origin + (last_date - first_origin) * SEL_FRACTION
    starts = list(pd.date_range(first_origin, last_date, freq=f"{BLOCK_DAYS}D"))
    sel_starts = [b for b in starts if b < cutoff]
    score_starts = [b for b in starts if b + pd.Timedelta(days=BLOCK_DAYS) > cutoff]
    print(f"cutoff {cutoff.date()}: {len(sel_starts)} selection blocks, {len(score_starts)} scoring blocks", flush=True)
    sel, score = {}, {}
    for h in HORIZONS:
        cand = candidate_origins(panel, h, first_origin, lp_arrays)
        cand["fut"] = cand[f"fut{h}"]
        sel[h] = cand[cand["date"] + pd.Timedelta(days=h) < cutoff].copy()
        score[h] = cand[cand["date"] >= cutoff].copy()
        print(f"horizon {h}: {len(sel[h])} selection origins, {len(score[h])} scoring origins", flush=True)
    return panel, first_origin, last_date, sel_starts, score_starts, sel, score


def search(panel, sel, sel_starts, t0):
    configs = [ORIGINAL] + make_configs()
    rows = []
    for i, params in enumerate(configs):
        pins, covs = [], []
        for h in HORIZONS:
            f = forecast_blocks(sel[h], panel, h, params, sel_starts)
            ps = per_series(f, ("g10", "g50", "g90"))
            pins.append(ps["pin"].median())
            covs.append(ps.loc[ps["tier"] == "volatile", "cov"].median())
        ok = all(COV_LOW <= c <= COV_HIGH for c in covs)
        name = "original" if i == 0 else f"c{i:02d}"
        rows.append({"config": name, **params, "pin_7": pins[0], "pin_14": pins[1],
                     "vol_cov_7": covs[0], "vol_cov_14": covs[1], "cov_ok": ok})
        print(f"[{i + 1}/{len(configs)}] {name} pinball {pins[0]:.2f}/{pins[1]:.2f}  volatile coverage {covs[0]:.1f}/{covs[1]:.1f}  ok={ok}  ({time.time() - t0:.0f}s)", flush=True)
    return configs, pd.DataFrame(rows)


def choose(table, configs):
    pool = table[table["config"] != "original"].copy()
    pool["pin_sum"] = pool["pin_7"] + pool["pin_14"]
    pool["cov_miss"] = np.maximum((pool["vol_cov_7"] - 80).abs(), (pool["vol_cov_14"] - 80).abs())
    qualified = pool[pool["cov_ok"]]
    if len(qualified):
        best = qualified.sort_values("pin_sum").iloc[0]
        print(f"\n{len(qualified)} of {len(pool)} searched settings met the selection-period coverage condition")
    else:
        best = pool.sort_values("cov_miss").iloc[0]
        print("\nno searched setting met the coverage condition; taking the closest to 80%")
    chosen = configs[int(best.name)]
    print("chosen:", best["config"], chosen)
    return chosen


def score_all(panel, first_origin, last_date, score, score_starts, chosen):
    frames = []
    for h in HORIZONS:
        sc = add_volscaled(score[h].copy(), panel, h, first_origin, last_date)
        tuned = forecast_blocks(sc, panel, h, chosen, score_starts)
        orig = forecast_blocks(sc, panel, h, ORIGINAL, score_starts)
        have_vol = sc.dropna(subset=["v10", "v50", "v90"]).index
        common = tuned.index.intersection(orig.index).intersection(have_vol)
        m = sc.loc[common].copy()
        m[["t10", "t50", "t90"]] = tuned.loc[common, ["g10", "g50", "g90"]].to_numpy()
        m[["u10", "u50", "u90"]] = orig.loc[common, ["g10", "g50", "g90"]].to_numpy()
        pv = per_series(m, ("v10", "v50", "v90"))
        pt = per_series(m, ("t10", "t50", "t90"))
        pu = per_series(m, ("u10", "u50", "u90"))
        ev = pv.rename(columns={"pin": "pin_vol", "cov": "cov_vol"})
        ev["pin_tuned"], ev["cov_tuned"] = pt["pin"].to_numpy(), pt["cov"].to_numpy()
        ev["pin_orig"], ev["cov_orig"] = pu["pin"].to_numpy(), pu["cov"].to_numpy()
        ev["horizon"] = h
        frames.append(ev)
        print(f"horizon {h}: {len(m)} common scoring origins", flush=True)
    return pd.concat(frames, ignore_index=True)


def report(ev):
    show = ["series", "tier", "horizon", "origins", "pin_vol", "pin_orig", "pin_tuned", "cov_vol", "cov_orig", "cov_tuned"]
    print(ev[show].round(1).sort_values(["horizon", "series"]).to_string(index=False))
    print("\nMedian across series, by tier and horizon (later origins only):")
    print(ev.groupby(["tier", "horizon"])[show[3:]].median().round(1).to_string())
    verdicts = []
    for h in HORIZONS:
        e = ev[ev["horizon"] == h]
        for label, col in (("tuned GBM", "tuned"), ("original GBM", "orig")):
            wins = int((e[f"pin_{col}"] < e["pin_vol"]).sum())
            ratio = float(np.median(e[f"pin_{col}"] / e["pin_vol"]))
            vcov = float(e.loc[e["tier"] == "volatile", f"cov_{col}"].median())
            ok = wins >= 12 and ratio < 0.97 and COV_LOW <= vcov <= COV_HIGH
            if col == "tuned":
                verdicts.append(ok)
            print(f"horizon {h}d, {label}: beats volatility-scaled in {wins} of {len(e)}, median ratio {ratio:.3f}, volatile coverage {vcov:.1f}  ->  {'PASS' if ok else 'FAIL'}")
    print("\nPRE-SET RULE (tuned GBM, both horizons):", "PASS" if all(verdicts) else "FAIL")


def main():
    t0 = time.time()
    panel, first_origin, last_date, sel_starts, score_starts, sel, score = prepare()
    configs, table = search(panel, sel, sel_starts, t0)
    chosen = choose(table, configs)
    ev = score_all(panel, first_origin, last_date, score, score_starts, chosen)
    report(ev)
    os.makedirs("ml/results", exist_ok=True)
    table.to_csv("ml/results/tuning_search.csv", index=False)
    ev.to_csv("ml/results/tuned_gbm_backtest.csv", index=False)
    print(f"saved ml/results/tuning_search.csv and tuned_gbm_backtest.csv ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
