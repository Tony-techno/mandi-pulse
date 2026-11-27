import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
HEADERS = {"User-Agent": "curl/8.5.0"}
KEY = os.getenv("DATA_GOV_API_KEY")


def call(label, filters, limit, offset=0):
    params = {"api-key": KEY, "format": "json", "limit": limit, "offset": offset}
    for k, v in filters.items():
        params[f"filters[{k}]"] = v
    t = time.time()
    try:
        r = requests.get(URL, params=params, headers=HEADERS, timeout=60)
        try:
            j = r.json()
        except Exception:
            print(f"{label}: HTTP {r.status_code} non-JSON: {r.text[:150]!r}")
            return
        msg = j.get("message", "")
        print(f"{label}: HTTP {r.status_code} total={j.get('total')} returned={len(j.get('records', []))} msg={msg!r} in {time.time() - t:.1f}s")
    except Exception as e:
        print(f"{label}: FAILED {type(e).__name__}")


soy = {"State": "Madhya Pradesh", "Commodity": "Soyabean"}
day = {"Arrival_Date": "25-11-2026"}
call("offset 9000", soy, 1000, 9000)
call("offset 10000", soy, 1000, 10000)
call("offset 50000", soy, 10, 50000)
call("limit 5000", soy, 5000)
call("limit 10000", soy, 10000)
call("day all-India, offset 20000", day, 1000, 20000)
call("day + MP", {**day, "State": "Madhya Pradesh"}, 1, 0)
call("day + Maharashtra", {**day, "State": "Maharashtra"}, 1, 0)
call("day + MP + Wheat", {**day, "State": "Madhya Pradesh", "Commodity": "Wheat"}, 1, 0)
