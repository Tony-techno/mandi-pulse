import numpy as np
import pandas as pd

HORIZONS = (7, 14)
VOL_WINDOW = 90
MIN_VOL_OBS = 30
FFILL_LIMIT = 7
BASE = ["r7", "r14", "r30", "dev90", "log_scale"]
EXT = BASE + ["log_nmk", "month_sin", "month_cos"]


def build_panel(dense):
    """One row per series and date. Features use data up to that date only.
    fut7/fut14 and y7/y14 look forward and are for training targets and scoring only."""
    parts = []
    for (code, name, tier), g in dense.groupby(["commodity_code", "display_name", "quality_tier"]):
        g = g.sort_values("date").reset_index(drop=True)
        price = g["price"].where(g["is_reliable"])
        lp = np.log(price)
        lpf = lp.ffill(limit=FFILL_LIMIT)
        scale = lpf.diff(7).abs().rolling(VOL_WINDOW, min_periods=MIN_VOL_OBS).mean()
        scale = scale.where(scale > 0)
        f = pd.DataFrame(
            {
                "date": g["date"],
                "pos": np.arange(len(g)),
                "code": code,
                "name": name,
                "tier": tier,
                "price": price,
                "lp": lp,
                "scale": scale,
                "r7": lpf.diff(7) / scale,
                "r14": lpf.diff(14) / scale,
                "r30": lpf.diff(30) / scale,
                "dev90": (lpf - lpf.rolling(90, min_periods=30).mean()) / scale,
                "log_scale": np.log(scale),
                "log_nmk": np.log1p(g["n_markets"].astype(float)),
                "month_sin": np.sin(2 * np.pi * g["date"].dt.month / 12),
                "month_cos": np.cos(2 * np.pi * g["date"].dt.month / 12),
            }
        )
        for h in HORIZONS:
            fut = price.shift(-h)
            f[f"fut{h}"] = fut
            f[f"y{h}"] = (np.log(fut) - lp) / scale
        parts.append(f)
    return pd.concat(parts, ignore_index=True)
