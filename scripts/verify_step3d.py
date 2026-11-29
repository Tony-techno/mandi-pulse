from datetime import date

from ingestion.db import already_done, connect, log_extract
from ingestion.storage import BUCKET, s3_client

state = "Madhya Pradesh"
logged_day, untouched_day = date(2026, 11, 25), date(2026, 11, 24)

print("25 Nov done before:", already_done(state, logged_day))
objs = s3_client().list_objects_v2(Bucket=BUCKET, Prefix="agmarknet/")
key = objs["Contents"][0]["Key"]
log_extract(state, logged_day, "success", rows=2757, source_total=2757, s3_key=key)
print("25 Nov done after: ", already_done(state, logged_day))
print("24 Nov done (never extracted):", already_done(state, untouched_day))

conn = connect()
cur = conn.cursor()
cur.execute("SELECT source, state, arrival_date, status, rows_extracted, s3_key FROM ops.extract_log ORDER BY id")
for row in cur.fetchall():
    print("log row:", row)
conn.close()
