from datetime import date

import pandas as pd

from ingestion.agmarknet import fetch_day
from ingestion.storage import BUCKET, read_raw, s3_client, write_raw

day, state = date(2026, 11, 25), "Madhya Pradesh"
records, total = fetch_day(day, state)
key, rows = write_raw(records, total, day, state)
print("written key:", key)
print("rows written:", rows, "| api total:", total)

back = read_raw(key)
orig = pd.DataFrame(records).astype(str)
same = back.drop(columns=["_extracted_at", "_source_total"]).equals(orig)
print("rows read back:", len(back), "| content identical to fetched data:", same)
print("meta columns:", back[["_extracted_at", "_source_total"]].iloc[0].to_dict())

objs = s3_client().list_objects_v2(Bucket=BUCKET, Prefix="agmarknet/")
for o in objs.get("Contents", []):
    print("in bucket:", o["Key"], o["Size"], "bytes")
