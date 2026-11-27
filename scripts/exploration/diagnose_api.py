import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("DATA_GOV_API_KEY")
rid = "9ef84268-d588-465a-a308-a864a43d0070"
url = f"https://api.data.gov.in/resource/{rid}"

print("--- with key, 4 attempts ---")
for i in range(1, 5):
    try:
        r = requests.get(url, params={"api-key": key, "format": "json", "limit": 1}, timeout=60)
        print(f"attempt {i}: HTTP {r.status_code} | {len(r.content)} bytes | {r.text[:200]!r}")
        if r.status_code == 200:
            break
    except Exception as e:
        print(f"attempt {i}: {e!r}")
    time.sleep(10)

print("--- without key (just to see how the server answers) ---")
try:
    r = requests.get(url, params={"format": "json", "limit": 1}, timeout=60)
    print(f"HTTP {r.status_code} | {r.text[:200]!r}")
except Exception as e:
    print(repr(e))
