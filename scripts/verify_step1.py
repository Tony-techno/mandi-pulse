import os
import sys

import boto3
import psycopg2
from botocore.client import Config
from dotenv import load_dotenv

load_dotenv()
ok = True


def report(name, passed, detail=""):
    global ok
    ok = ok and passed
    print(f"[{'PASS' if passed else 'FAIL'}] {name} {detail}")


try:
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=int(os.getenv("POSTGRES_PORT")),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        dbname=os.getenv("POSTGRES_DB"),
    )
    cur = conn.cursor()
    cur.execute(
        "SELECT schema_name FROM information_schema.schemata "
        "WHERE schema_name IN ('raw','staging','marts','ops') ORDER BY 1"
    )
    schemas = sorted(r[0] for r in cur.fetchall())
    report("Postgres schemas", schemas == ["marts", "ops", "raw", "staging"], str(schemas))
    cur.execute("SELECT datname FROM pg_database WHERE datname IN ('mandi','airflow') ORDER BY 1")
    dbs = sorted(r[0] for r in cur.fetchall())
    report("Postgres databases", dbs == ["airflow", "mandi"], str(dbs))
    conn.close()
except Exception as e:
    report("Postgres connection", False, repr(e))

try:
    s3 = boto3.client(
        "s3",
        endpoint_url=os.getenv("MINIO_ENDPOINT"),
        aws_access_key_id=os.getenv("MINIO_ROOT_USER"),
        aws_secret_access_key=os.getenv("MINIO_ROOT_PASSWORD"),
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )
    existing = {b["Name"] for b in s3.list_buckets()["Buckets"]}
    for name in ("raw", "curated"):
        if name not in existing:
            s3.create_bucket(Bucket=name)
    buckets = sorted(b["Name"] for b in s3.list_buckets()["Buckets"])
    report("Object store buckets", {"raw", "curated"}.issubset(buckets), str(buckets))
    s3.put_object(Bucket="raw", Key="_healthcheck.txt", Body=b"ok")
    body = s3.get_object(Bucket="raw", Key="_healthcheck.txt")["Body"].read()
    s3.delete_object(Bucket="raw", Key="_healthcheck.txt")
    report("Object store write/read/delete", body == b"ok")
except Exception as e:
    report("Object store connection", False, repr(e))

print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
sys.exit(0 if ok else 1)
