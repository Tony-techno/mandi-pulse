import argparse
import time
from datetime import date, timedelta

from ingestion.agmarknet import fetch_day
from ingestion.db import already_done, log_extract
from ingestion.storage import write_raw

PAUSE_SECONDS = 1.0


def process_day(state, day):
    if already_done(state, day):
        return "skipped"
    try:
        records, total = fetch_day(day, state)
        if total == 0:
            log_extract(state, day, "empty", rows=0, source_total=0)
            return "empty"
        key, rows = write_raw(records, total, day, state)
        log_extract(state, day, "success", rows=rows, source_total=total, s3_key=key)
        return "success"
    except Exception as e:
        log_extract(state, day, "failed", error=f"{type(e).__name__}: {e}"[:500])
        return "failed"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("start", help="first date, YYYY-MM-DD")
    p.add_argument("end", help="last date, YYYY-MM-DD")
    p.add_argument("--state", default="Madhya Pradesh")
    a = p.parse_args()

    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    counts = {}
    d = start
    while d <= end:
        status = process_day(a.state, d)
        counts[status] = counts.get(status, 0) + 1
        print(f"{d} {status}", flush=True)
        if status != "skipped":
            time.sleep(PAUSE_SECONDS)
        d += timedelta(days=1)
    print("summary:", counts)


if __name__ == "__main__":
    main()
