from datetime import date

import pandas as pd

from ingestion.agmarknet import ExtractError, fetch_day

KEY = ["District", "Market", "Commodity", "Variety", "Grade"]


def load(d):
    recs, _ = fetch_day(d, "Madhya Pradesh")
    df = pd.DataFrame(recs)
    for c in ["Min_Price", "Max_Price", "Modal_Price"]:
        df[c] = pd.to_numeric(df[c])
    return df


def analyse(d):
    try:
        df = load(d)
    except ExtractError as e:
        print(d, "FAILED:", e)
        return None
    g = df[df.duplicated(KEY, keep=False)]
    grp = g.groupby(KEY)
    sizes = grp.size().value_counts().sort_index().to_dict()
    share = len(g) / len(df) if len(df) else 0
    print(f"{d}: rows={len(df)} distinct={len(df.drop_duplicates())} conflict_groups={grp.ngroups} sizes={sizes} share_of_rows={share:.0%}")
    if grp.ngroups:
        gap = grp["Modal_Price"].max() / grp["Modal_Price"].min() - 1
        print(f"   modal differs in {(grp['Modal_Price'].nunique() > 1).mean():.0%} of groups | median gap {gap.median():.1%} | max gap {gap.max():.0%}")
    return df


dfs = {d: analyse(d) for d in [date(2026, 11, 25), date(2026, 11, 20), date(2025, 11, 25), date(2024, 11, 25)]}

a = dfs[date(2026, 11, 25)]
b = load(date(2026, 11, 25))


def sig(df):
    g = df[df.duplicated(KEY, keep=False)]
    return g.groupby(KEY)["Modal_Price"].apply(tuple)


s1, s2 = sig(a), sig(b)
print("same row order inside conflict groups across 2 calls:", f"{(s1.reindex(s2.index) == s2).mean():.0%}")
