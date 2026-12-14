import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ingestion.db import SOURCE, connect
from ingestion.run_backfill import process_day

STATE = "Madhya Pradesh"
RECHECK_DAYS = 7


def window():
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT max(arrival_date) FROM ops.extract_log "
                "WHERE source = %s AND state = %s AND status IN ('success','empty')",
                (SOURCE, STATE),
            )
            last_done = cur.fetchone()[0]
    finally:
        conn.close()
    end = datetime.now(ZoneInfo("Asia/Kolkata")).date() - timedelta(days=1)
    return (last_done - timedelta(days=RECHECK_DAYS)) if last_done else None, end


def main():
    start, end = window()
    if start is None:
        raise SystemExit("ledger is empty; run the backfill first")
    counts, d = {}, start
    while d <= end:
        status = process_day(STATE, d)
        counts[status] = counts.get(status, 0) + 1
        if status != "skipped":
            print(d, status, flush=True)
            time.sleep(1.0)
        d += timedelta(days=1)
    print(f"window {start} to {end}: {counts}")
    if counts.get("failed"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
