import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
HEADERS = {"User-Agent": "curl/8.5.0"}


def call(label, filters=None, limit=1):
    params = {"api-key": os.getenv("DATA_GOV_API_KEY"), "format": "json", "limit": limit}
    for k, v in (filters or {}).items():
        params[f"filters[{k}]"] = v
    t = time.time()
    try:
        r = requests.get(URL, params=params, headers=HEADERS, timeout=40)
        j = r.json()
        recs = j.get("records", [])
        print(f"{label}: HTTP {r.status_code} total={j.get('total')} returned={len(recs)} in {time.time() - t:.1f}s")
        return recs
    except Exception as e:
        print(f"{label}: FAILED {type(e).__name__}")
        return []


mp = {"State": "Madhya Pradesh"}
soy = {"State": "Madhya Pradesh", "Commodity": "Soyabean"}
call("MP all", mp)
call("MP + Soyabean", soy)
recs = call("limit=1000 MP+Soyabean", soy, 1000)
if recs:
    print("   first record date:", recs[0]["Arrival_Date"], "| last:", recs[-1]["Arrival_Date"])
    print("   markets seen:", sorted({r["Market"] for r in recs})[:8])
call("date 25-11-2026", {"Arrival_Date": "25-11-2026"})
call("date 25/11/2026", {"Arrival_Date": "25/11/2026"})
call("date 20-11-2026", {"Arrival_Date": "20-11-2026"})
