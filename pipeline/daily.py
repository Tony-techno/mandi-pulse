import os
import subprocess
import sys
import time
import uuid

from dotenv import load_dotenv

load_dotenv()
PY = sys.executable
DBT = os.path.join(os.path.dirname(PY), "dbt")
STEPS = [
    ("ingest", [PY, "-m", "pipeline.ingest_new"], None),
    ("load_raw", [PY, "-m", "ingestion.load_raw"], None),
    ("freshness", [PY, "-m", "ingestion.freshness"], None),
    ("dbt_build", [DBT, "build", "--profiles-dir", "."], "dbt_project"),
    ("extract_series", [PY, "ml/extract_series.py"], None),
    ("export_champion", [PY, "-m", "serving.export_champion"], None),
    ("refresh_inputs", [PY, "-m", "serving.refresh_inputs"], None),
    ("tests", [PY, "-m", "pytest", "serving", "pipeline", "-q"], None),
    ("forecast_log", [PY, "-m", "pipeline.forecast_log"], None),
    ("restart_api", ["docker", "compose", "-f", "serving/docker-compose.yml", "restart", "forecaster"], None),
]


def run_step(cmd, cwd=None):
    t = time.time()
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, time.time() - t, (p.stdout + p.stderr)[-1500:]


def run_all(steps, record):
    for name, cmd, cwd in steps:
        code, secs, tail = run_step(cmd, cwd)
        record(name, "ok" if code == 0 else "failed", secs, tail)
        print(f"{'OK  ' if code == 0 else 'FAIL'} {name} ({secs:.0f}s)", flush=True)
        if code != 0:
            print(tail)
            return False
    return True


def db_recorder(run_id):
    def record(step, status, secs, tail):
        try:
            from ingestion.db import connect

            conn = connect()
            with conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO ops.pipeline_run (run_id, step, status, seconds, output_tail) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (run_id, step, status, round(secs, 1), tail),
                )
            conn.close()
        except Exception as e:
            print(f"warning: could not record step {step}: {e}")

    return record


def main():
    run_id = uuid.uuid4().hex[:12]
    print(f"pipeline run {run_id}", flush=True)
    ok = run_all(STEPS, db_recorder(run_id))
    print("PIPELINE OK" if ok else "PIPELINE FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
