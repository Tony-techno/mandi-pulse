import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
HEADERS = {"User-Agent": "curl/8.5.0"}
PAGE_SIZE = 1000
MAX_RETRIES = 5


class ExtractError(Exception):
    pass


def _get(params):
    last = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(URL, params=params, headers=HEADERS, timeout=45)
            if r.status_code == 200:
                return r.json()
            if 400 <= r.status_code < 500:
                raise ExtractError(f"client error HTTP {r.status_code}: {r.text[:200]}")
            last = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            last = type(e).__name__
        time.sleep(2**attempt)
    raise ExtractError(f"gave up after {MAX_RETRIES} attempts: {last}")


def fetch_day(day, state):
    """Fetch every record for one state on one date (a datetime.date)."""
    key = os.getenv("DATA_GOV_API_KEY")
    if not key:
        raise ExtractError("DATA_GOV_API_KEY is missing from .env")
    base = {
        "api-key": key,
        "format": "json",
        "limit": PAGE_SIZE,
        "filters[State]": state,
        "filters[Arrival_Date]": day.strftime("%d-%m-%Y"),
    }
    first = _get({**base, "offset": 0})
    total = int(first["total"])
    records = list(first["records"])
    offset = PAGE_SIZE
    while offset < total:
        records.extend(_get({**base, "offset": offset})["records"])
        offset += PAGE_SIZE
    if len(records) != total:
        raise ExtractError(f"expected {total} rows, got {len(records)}")
    return records, total
