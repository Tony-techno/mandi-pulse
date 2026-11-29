import os
import time
from collections import Counter

import pandas as pd
import requests

from ingestion.agmarknet import HEADERS, URL  # also loads .env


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
    return pd.DataFrame(j["records"]), j.get("updated_date"), j.get("total")


bags = []
for i in range(4):
    df, upd, tot = single()
    print(f"run {i + 1}: rows={len(df)} total={tot} distinct={len(df.drop_duplicates())} dataset_updated={upd}")
    bags.append(Counter(df.astype(str).agg("|".join, axis=1)))
    if i < 3:
        time.sleep(15)
print("all 4 runs identical:", all(b == bags[0] for b in bags))
