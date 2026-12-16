import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()

SOURCE = "agmarknet"


def connect():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=int(os.getenv("POSTGRES_PORT")),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        dbname=os.getenv("POSTGRES_DB"),
        connect_timeout=10,
    )


def log_extract(state, day, status, rows=None, source_total=None, s3_key=None, error=None):
    conn = connect()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ops.extract_log "
                "(source, state, arrival_date, status, rows_extracted, source_total, s3_key, error) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (SOURCE, state, day, status, rows, source_total, s3_key, error),
            )
    finally:
        conn.close()


def already_done(state, day):
    """True if this state-day was already extracted (data or confirmed empty)."""
    conn = connect()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM ops.extract_log "
                "WHERE source = %s AND state = %s AND arrival_date = %s "
                "AND status IN ('success', 'empty') LIMIT 1",
                (SOURCE, state, day),
            )
            return cur.fetchone() is not None
    finally:
        conn.close()
