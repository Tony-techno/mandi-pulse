from datetime import date, timedelta

from ingestion.agmarknet import fetch_day
from ingestion.db import connect

state = "Madhya Pradesh"
conn = connect()
cur = conn.cursor()
print(f"{'date':<12}{'first_pull':>11}{'live_now':>10}{'change':>8}   first pulled (UTC)")
for i in range(7):
    d = date(2026, 11, 28) - timedelta(days=i)
    cur.execute(
        "SELECT rows_extracted, extracted_at FROM ops.extract_log "
        "WHERE source='agmarknet' AND state=%s AND arrival_date=%s AND status='success' "
        "ORDER BY id LIMIT 1",
        (state, d),
    )
    first, at = cur.fetchone()
    _, live = fetch_day(d, state)
    print(f"{d!s:<12}{first:>11}{live:>10}{live - first:>+8}   {at:%Y-%m-%d %H:%M}")
conn.close()
