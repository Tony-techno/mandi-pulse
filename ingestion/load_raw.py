import io

from ingestion.db import connect
from ingestion.storage import read_raw

COLS = [
    "Arrival_Date", "Commodity", "Commodity_Code", "District", "Grade", "Market",
    "Max_Price", "Min_Price", "Modal_Price", "State", "Variety",
    "_extracted_at", "_source_total",
]
TABLE_COLS = (
    "arrival_date_raw, commodity, commodity_code, district, grade, market, "
    "max_price, min_price, modal_price, state, variety, extracted_at, source_total, s3_key"
)


def pending_keys(cur):
    cur.execute(
        "SELECT arrival_date, s3_key FROM ops.extract_log "
        "WHERE status = 'success' AND s3_key IS NOT NULL ORDER BY arrival_date, id"
    )
    wanted = cur.fetchall()
    cur.execute("SELECT DISTINCT s3_key FROM raw.agmarknet_prices")
    loaded = {r[0] for r in cur.fetchall()}
    return [(d, k) for d, k in wanted if k not in loaded]


def load_one(conn, key):
    df = read_raw(key)[COLS].copy()
    df["s3_key"] = key
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False)
    buf.seek(0)
    with conn.cursor() as cur:
        cur.copy_expert(
            f"COPY raw.agmarknet_prices ({TABLE_COLS}) FROM STDIN WITH (FORMAT csv)", buf
        )
    conn.commit()
    return len(df)


def main():
    conn = connect()
    with conn.cursor() as cur:
        todo = pending_keys(cur)
    conn.commit()
    print(f"files to load: {len(todo)}", flush=True)
    loaded_rows, failed = 0, 0
    for i, (day, key) in enumerate(todo, 1):
        try:
            loaded_rows += load_one(conn, key)
        except Exception as e:
            conn.rollback()
            failed += 1
            print(f"FAILED {day} {key}: {type(e).__name__}: {e}", flush=True)
        if i % 100 == 0:
            print(f"  {i}/{len(todo)} files, {loaded_rows} rows", flush=True)
    conn.close()
    print(f"done: {loaded_rows} rows loaded, {failed} files failed")


if __name__ == "__main__":
    main()
