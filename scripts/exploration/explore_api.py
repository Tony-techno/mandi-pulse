import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("DATA_GOV_API_KEY")
rid = sys.argv[1]
url = f"https://api.data.gov.in/resource/{rid}"

try:
    r = requests.get(url, params={"api-key": key, "format": "json", "limit": 5}, timeout=30)
except Exception as e:
    print("REQUEST FAILED:", repr(e))
    raise SystemExit(1)

print("HTTP", r.status_code)
try:
    j = r.json()
except Exception:
    print(r.text[:500])
    raise SystemExit(1)

print({k: (f"<{len(v)} records>" if k == "records" else v) for k, v in j.items() if k != "field"})
print("fields:", [f.get("id") for f in j.get("field", [])])
for rec in j.get("records", [])[:2]:
    print(rec)
