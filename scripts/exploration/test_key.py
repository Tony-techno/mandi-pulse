from datetime import date

import pandas as pd

from ingestion.agmarknet import fetch_day

recs, total = fetch_day(date(2026, 11, 25), "Madhya Pradesh")
df = pd.DataFrame(recs)
print(f"rows={len(df)} api_total={total} distinct={len(df.drop_duplicates())}")

key = ["District", "Market", "Commodity", "Variety", "Grade"]
shared = df[df.duplicated(key, keep=False)].sort_values(key)
groups = shared.groupby(key)
print("rows sharing a key:", len(shared), "| groups:", groups.ngroups)
print("group sizes:", groups.size().value_counts().sort_index().to_dict())
print("groups where Commodity_Code differs:", int((groups["Commodity_Code"].nunique() > 1).sum()))
print(shared.head(8).drop(columns=["State", "Arrival_Date"]).to_string())
