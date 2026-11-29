import os
from collections import Counter
from datetime import date

import pandas as pd
import requests

from ingestion.agmarknet import HEADERS, URL, fetch_day  # also loads .env


def single():
    params = {
        "api-key": os.getenv("DATA_GOV_API_KEY"),
        "format": "json",
        "limit": 10000,
        "offset": 0,
        "filters[State]": "Madhya Pradesh",
        "filters[Arrival_Date]": "25-11-2026",
    }
    j = requests.get(URL, params=params, headers=HEADERS, timeout=90).json()
    return pd.DataFrame(j["records"]), int(j["total"])


def bag(df):
    return Counter(df.astype(str).agg("|".join, axis=1))


def stats(name, df):
    print(f"{name}: rows={len(df)} exact_dups={int(df.duplicated().sum())} distinct={len(df.drop_duplicates())}")


a, ta = single()
b, tb = single()
print("API totals:", ta, tb)
stats("single call 1", a)
stats("single call 2", b)
print("single 1 == single 2 (identical content):", bag(a) == bag(b))

p1 = pd.DataFrame(fetch_day(date(2026, 11, 25), "Madhya Pradesh")[0])
p2 = pd.DataFrame(fetch_day(date(2026, 11, 25), "Madhya Pradesh")[0])
stats("paged run 1", p1)
stats("paged run 2", p2)
print("paged 1 == paged 2:", bag(p1) == bag(p2))
print("single 1 == paged 1:", bag(a) == bag(p1))
print("rows only in paged 1 (vs single):", sum((bag(p1) - bag(a)).values()))
print("rows only in single (vs paged 1):", sum((bag(a) - bag(p1)).values()))
