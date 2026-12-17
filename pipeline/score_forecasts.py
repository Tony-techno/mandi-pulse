import numpy as np
import pandas as pd

from ingestion.db import connect
from ml.backtest import summarize

MIN_SPAN_DAYS = 56
MIN_WINS = 12
MAX_RATIO = 0.97
COV_LOW, COV_HIGH = 77.0, 83.0
SERIES_FILE = "data/series_daily.parquet"
RULE_FROM_ORIGIN = pd.Timestamp("2026-12-17")


def load_forecasts():
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select method, series_code, series_name, tier, origin_date, horizon_days, target_date, "
                "price_at_origin, p10, p50, p90 from ops.forecast_log"
            )
            cols = ["method", "code", "name", "tier", "origin_date", "h", "target_date", "p0", "p10", "p50", "p90"]
            df = pd.DataFrame(cur.fetchall(), columns=cols)
    finally:
        conn.close()
    for c in ("origin_date", "target_date"):
        df[c] = pd.to_datetime(df[c])
    for c in ("p0", "p10", "p50", "p90"):
        df[c] = df[c].astype(float)
    df["code"] = df["code"].astype(str)
    return df


def load_outcomes(path=SERIES_FILE):
    s = pd.read_parquet(path)
    s = s[s["is_reliable"]]
    return pd.DataFrame({"code": s["commodity_code"].astype(str),
                         "target_date": pd.to_datetime(s["date"]), "y": s["price"].astype(float)})


def matured(fc, outcomes):
    return fc.merge(outcomes, on=["code", "target_date"], how="inner")


def per_series(m):
    rows = []
    for (method, h, code, name, tier), g in m.groupby(["method", "h", "code", "name", "tier"]):
        d = pd.DataFrame({"p0": g["p0"], "y": g["y"], "q10": g["p10"], "q50": g["p50"], "q90": g["p90"]})
        s = summarize(d)
        rows.append({"method": method, "h": int(h), "code": code, "name": name, "tier": tier,
                     "origins": len(g), "pinball": s["pinball_%"], "coverage": s["coverage_%"]})
    return pd.DataFrame(rows)


def rule_rows(m):
    """Only origins forecast with both methods refit on the same date count towards the rule."""
    return m[m["origin_date"] >= RULE_FROM_ORIGIN]


def verdict(ps, span_days):
    out = {"span_days": span_days, "ready": span_days >= MIN_SPAN_DAYS, "horizons": {}}
    ok_all = True
    for h in sorted(ps["h"].unique()):
        a = ps[(ps["h"] == h) & (ps["method"] == "gbm_tuned")].set_index("code")
        b = ps[(ps["h"] == h) & (ps["method"] == "volatility_scaled")].set_index("code")
        common = a.index.intersection(b.index)
        a, b = a.loc[common], b.loc[common]
        wins = int((a["pinball"] < b["pinball"]).sum())
        ratio = float(np.median(a["pinball"] / b["pinball"])) if len(common) else float("nan")
        vol = a[a["tier"] == "volatile"]
        vcov = float(vol["coverage"].median()) if len(vol) else float("nan")
        ok = wins >= MIN_WINS and ratio < MAX_RATIO and COV_LOW <= vcov <= COV_HIGH
        ok_all = ok_all and ok
        out["horizons"][int(h)] = {"series": len(common), "wins": wins, "ratio": ratio,
                                   "volatile_coverage": vcov, "pass": bool(ok)}
    out["pass"] = bool(ok_all and out["ready"])
    return out


def main():
    fc, outcomes = load_forecasts(), load_outcomes()
    last = outcomes["target_date"].max()
    due = fc[fc["target_date"] <= last]
    m = matured(fc, outcomes)
    print(f"{len(fc)} forecasts logged, {len(due)} due by {last.date()}, {len(m)} scored (reliable outcome)")
    if m.empty:
        print("nothing to score yet")
        return
    ps = per_series(m)
    t = ps.groupby(["method", "h", "tier"]).agg(series=("code", "nunique"), origins=("origins", "sum"),
                                                pinball=("pinball", "median"), coverage=("coverage", "median"))
    print(t.round(2).to_string())
    mr = rule_rows(m)
    if mr.empty:
        print(f"\nNo scored origins from {RULE_FROM_ORIGIN.date()} (the aligned-refit start) yet. No verdict.")
        return
    span = int((mr["origin_date"].max() - mr["origin_date"].min()).days)
    v = verdict(per_series(mr), span)
    if not v["ready"]:
        print(f"\nNOT READY: scored origins span {span} days, the pre-registered rule needs {MIN_SPAN_DAYS}. No verdict.")
    else:
        for h, r in v["horizons"].items():
            print(f"horizon {h}d: GBM wins {r['wins']} of {r['series']}, ratio {r['ratio']:.3f}, "
                  f"volatile coverage {r['volatile_coverage']:.1f} -> {'PASS' if r['pass'] else 'FAIL'}")
        print("PRE-REGISTERED RULE:", "PASS" if v["pass"] else "FAIL")


if __name__ == "__main__":
    main()
