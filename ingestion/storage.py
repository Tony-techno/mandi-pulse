import io
import os
from datetime import datetime, timezone

import boto3
import pandas as pd
from botocore.client import Config
from dotenv import load_dotenv

load_dotenv()

BUCKET = "raw"


def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=os.getenv("MINIO_ENDPOINT"),
        aws_access_key_id=os.getenv("MINIO_ROOT_USER"),
        aws_secret_access_key=os.getenv("MINIO_ROOT_PASSWORD"),
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def raw_key(state, day, extracted_at):
    slug = state.lower().replace(" ", "_")
    ts = extracted_at.strftime("%Y%m%dT%H%M%SZ")
    return f"agmarknet/state={slug}/arrival_date={day.isoformat()}/extract_ts={ts}/data.parquet"


def write_raw(records, total, day, state):
    """Write one extract to the raw bucket as Parquet. Returns (key, rows)."""
    if not records:
        return None, 0
    extracted_at = datetime.now(timezone.utc)
    df = pd.DataFrame(records).astype(str)
    df["_extracted_at"] = extracted_at.isoformat()
    df["_source_total"] = int(total)
    buf = io.BytesIO()
    df.to_parquet(buf, engine="pyarrow", index=False)
    key = raw_key(state, day, extracted_at)
    s3_client().put_object(Bucket=BUCKET, Key=key, Body=buf.getvalue())
    return key, len(df)


def read_raw(key):
    body = s3_client().get_object(Bucket=BUCKET, Key=key)["Body"].read()
    return pd.read_parquet(io.BytesIO(body))
