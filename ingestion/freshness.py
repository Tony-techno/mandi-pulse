import sys
from datetime import date

from ingestion.db import SOURCE, connect

MAX_LAG_DAYS = 2


def main():
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "SELECT state, max(arrival_date) FROM ops.extract_log "
        "WHERE source = %s AND status IN ('success', 'empty') GROUP BY state",
        (SOURCE,),
    )
    latest = cur.fetchall()
    cur.execute(
        "SELECT count(DISTINCT f.arrival_date) FROM ops.extract_log f "
        "WHERE f.source = %s AND f.status = 'failed' AND NOT EXISTS ("
        "  SELECT 1 FROM ops.extract_log s WHERE s.source = f.source AND s.state = f.state "
        "  AND s.arrival_date = f.arrival_date AND s.status IN ('success', 'empty'))",
        (SOURCE,),
    )
    unresolved = cur.fetchone()[0]
    conn.close()

    today = date.today()
    ok = True
    for state, newest in latest:
        lag = (today - newest).days
        breach = lag > MAX_LAG_DAYS
        ok = ok and not breach
        print(f"{'FAIL' if breach else 'OK  '} {state}: newest day {newest}, lag {lag} days (limit {MAX_LAG_DAYS})")
    print(f"{'FAIL' if unresolved else 'OK  '} unresolved failed days: {unresolved}")
    sys.exit(0 if ok and unresolved == 0 else 1)


if __name__ == "__main__":
    main()
