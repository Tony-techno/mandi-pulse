import os
import subprocess
import sys
import time
import uuid

from dotenv import load_dotenv

load_dotenv()
PY = sys.executable
DBT = os.path.join(os.path.dirname(PY), "dbt")
SLEEP_NOTE_SECONDS = 120
STEPS = [
    ("ingest", [PY, "-m", "pipeline.ingest_new"], None, 900),
    ("load_raw", [PY, "-m", "ingestion.load_raw"], None, 600),
    ("freshness", [PY, "-m", "ingestion.freshness"], None, 120),
    ("dbt_build", [DBT, "build", "--profiles-dir", "."], "dbt_project", 900),
    ("extract_series", [PY, "ml/extract_series.py"], None, 300),
    ("export_champion", [PY, "-m", "serving.export_champion"], None, 180),
    ("refresh_inputs", [PY, "-m", "serving.refresh_inputs"], None, 180),
    ("tests", [PY, "-m", "pytest", "serving", "pipeline", "-q"], None, 300),
    ("forecast_log", [PY, "-m", "pipeline.forecast_log"], None, 300),
    ("monitor", [PY, "-m", "pipeline.monitor"], None, 180),
    ("restart_api", ["docker", "compose", "-f", "serving/docker-compose.yml", "restart", "forecaster"], None, 180),
]


def diagnostics():
    parts = []
    try:
        from ingestion.db import connect

        conn = connect()
        with conn, conn.cursor() as cur:
            cur.execute(
                "select pid, state, wait_event_type, wait_event, now() - query_start, pg_blocking_pids(pid), "
                "left(query, 70) from pg_stat_activity where datname = 'mandi' "
                "and pid <> pg_backend_pid() and state <> 'idle'"
            )
            for r in cur.fetchall():
                parts.append("pg: " + " | ".join(str(x) for x in r))
        conn.close()
    except Exception as e:
        parts.append(f"pg diagnostics failed: {e}")
    try:
        out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        parts.append(f"clock: WSL minus Windows = {int(time.time()) - int(out)} s")
    except Exception as e:
        parts.append(f"clock check failed: {e}")
    return "\n".join(parts)


def run_step(cmd, cwd=None, timeout=None):
    wall, mono = time.time(), time.monotonic()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        code, out = p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        code, out = 124, f"timed out after {timeout}s\n" + diagnostics()
    return code, time.time() - wall, time.monotonic() - mono, out[-3000:]


def run_all(steps, record):
    for name, cmd, cwd, timeout in steps:
        code, wall, mono, tail = run_step(cmd, cwd, timeout)
        record(name, "ok" if code == 0 else "failed", wall, mono, tail)
        print(f"{'OK  ' if code == 0 else 'FAIL'} {name} ({wall:.0f}s wall, {mono:.0f}s monotonic)", flush=True)
        if wall - mono > SLEEP_NOTE_SECONDS:
            print(f"     note: wall clock ran {wall - mono:.0f}s ahead of the monotonic clock (machine probably slept)")
        if code != 0:
            print(tail)
            return False
    return True


def db_recorder(run_id):
    def record(step, status, wall, mono, tail):
        try:
            from ingestion.db import connect

            conn = connect()
            with conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO ops.pipeline_run (run_id, step, status, seconds, monotonic_seconds, output_tail) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, step, status, round(wall, 1), round(mono, 1), tail),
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
