import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
url = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
base = {"api-key": os.getenv("DATA_GOV_API_KEY"), "format": "json"}

tests = {
    "default UA, limit=1": ({}, 1),
    "curl UA, limit=1": ({"User-Agent": "curl/8.5.0"}, 1),
    "curl UA, limit=5": ({"User-Agent": "curl/8.5.0"}, 5),
}
for name, (headers, limit) in tests.items():
    t = time.time()
    try:
        r = requests.get(url, params={**base, "limit": limit}, headers=headers, timeout=25)
        print(f"{name}: HTTP {r.status_code} in {time.time() - t:.1f}s")
    except Exception as e:
        print(f"{name}: FAILED after {time.time() - t:.1f}s -> {type(e).__name__}")
