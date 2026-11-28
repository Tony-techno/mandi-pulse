import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
HEADERS = {"User-Agent": "curl/8.5.0"}
MAX_LIMIT = 10000
MAX_RETRIES = 5


class ExtractError(Exception):
    pass


def _get(params):
    last = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(URL, params=params, headers=HEADERS, timeout=90)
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
    """Fetch all records for one state on one date in a single request.

    Paging is NOT used: the API's page order is unstable, which duplicated
    and dropped rows in testing. A single call returned the complete,
    duplicate-free day.
    """
    key = os.getenv("DATA_GOV_API_KEY")
    if not key:
        raise ExtractError("DATA_GOV_API_KEY is missing from .env")
    params = {
        "api-key": key,
        "format": "json",
        "limit": MAX_LIMIT,
        "offset": 0,
        "filters[State]": state,
        "filters[Arrival_Date]": day.strftime("%d-%m-%Y"),
    }
    j = _get(params)
    total = int(j["total"])
    records = j["records"]
    if total > MAX_LIMIT:
        raise ExtractError(f"{state} {day}: {total} rows exceeds {MAX_LIMIT}; split the request")
    if len(records) != total:
        raise ExtractError(f"expected {total} rows, got {len(records)}")
    return records, total
