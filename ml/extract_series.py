import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

SQL = """
select s.commodity_code, s.display_name, s.quality_tier, f.arrival_date,
       f.median_modal_price, f.n_markets, f.is_reliable
from marts.fct_commodity_day f
join marts.dim_commodity_series s
  on s.commodity_code = f.commodity_code
 and s.reference_variety = f.variety
 and s.reference_grade = f.grade
where s.is_modelable
order by s.commodity_code, f.arrival_date
"""


def load():
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=int(os.getenv("POSTGRES_PORT")),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        dbname=os.getenv("POSTGRES_DB"),
    )
    try:
        with conn.cursor() as cur:
            cur.execute(SQL)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
    finally:
        conn.close()
    df = pd.DataFrame(rows, columns=cols)
    df["arrival_date"] = pd.to_datetime(df["arrival_date"])
    df["median_modal_price"] = df["median_modal_price"].astype(float)
    return df


def densify(df):
    days = pd.date_range(df["arrival_date"].min(), df["arrival_date"].max(), freq="D")
    parts = []
    for (code, name, tier), g in df.groupby(["commodity_code", "display_name", "quality_tier"]):
        g = g.set_index("arrival_date")[["median_modal_price", "n_markets", "is_reliable"]].reindex(days)
        g = g.rename(columns={"median_modal_price": "price"})
        g["is_reliable"] = g["is_reliable"].fillna(False).astype(bool)
        g["n_markets"] = g["n_markets"].fillna(0).astype(int)
        g["commodity_code"] = code
        g["display_name"] = name
        g["quality_tier"] = tier
        g.index.name = "date"
        parts.append(g.reset_index())
    return pd.concat(parts, ignore_index=True)


def longest_gap(rel):
    longest = cur = 0
    for r in rel:
        cur = 0 if r else cur + 1
        longest = max(longest, cur)
    return longest


def naive_errors(g, h):
    p = g["price"].where(g["is_reliable"])
    return ((p.shift(-h) - p).abs() / p).dropna()


def main():
    dense = densify(load())
    rows = []
    for (code, name, tier), g in dense.groupby(["commodity_code", "display_name", "quality_tier"]):
        e7, e14 = naive_errors(g, 7), naive_errors(g, 14)
        rows.append(
            {
                "series": name[:26],
                "tier": tier,
                "reliable_days": int(g["is_reliable"].sum()),
                "longest_gap": longest_gap(g["is_reliable"]),
                "pairs_7d": len(e7),
                "med_err_7d_%": round(100 * e7.median(), 1),
                "p90_err_7d_%": round(100 * e7.quantile(0.9), 1),
                "med_err_14d_%": round(100 * e14.median(), 1),
                "p90_err_14d_%": round(100 * e14.quantile(0.9), 1),
            }
        )
    report = pd.DataFrame(rows).sort_values("reliable_days", ascending=False)
    print(report.to_string(index=False))
    print()
    print("series:", dense["commodity_code"].nunique(), "| days per series:", dense["date"].nunique(),
          "| first:", dense["date"].min().date(), "| last:", dense["date"].max().date())
    os.makedirs("data", exist_ok=True)
    dense.to_parquet("data/series_daily.parquet", index=False)
    print("saved data/series_daily.parquet with", len(dense), "rows")


if __name__ == "__main__":
    main()
