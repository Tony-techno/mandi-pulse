import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import mlflow
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from ml.train_register import MODEL_NAME, TRACKING_URI

MAX_WIDTH_CHANGE = 0.25
MAX_MEDIAN = 0.1


def load_model(mv):
    with tempfile.TemporaryDirectory() as d:
        local = mlflow.artifacts.download_artifacts(artifact_uri=mv.source, dst_path=d)
        return json.loads((Path(local) / "model.json").read_text())


def alias_version(client, alias, name=MODEL_NAME):
    try:
        return client.get_model_version_by_alias(name, alias)
    except MlflowException:
        return None


def promote(client, version, name=MODEL_NAME):
    version = str(version)
    client.get_model_version(name, version)
    cur = alias_version(client, "champion", name)
    if cur is not None and str(cur.version) == version:
        raise ValueError(f"version {version} is already the champion")
    if cur is not None:
        client.set_registered_model_alias(name, "previous", cur.version)
    client.set_registered_model_alias(name, "champion", version)
    cand = alias_version(client, "candidate", name)
    if cand is not None and str(cand.version) == version:
        client.delete_registered_model_alias(name, "candidate")
    return cur.version if cur is not None else None


def rollback(client, name=MODEL_NAME):
    prev, cur = alias_version(client, "previous", name), alias_version(client, "champion", name)
    if prev is None or cur is None:
        raise ValueError("nothing to roll back to: no 'previous' alias")
    client.set_registered_model_alias(name, "champion", prev.version)
    client.set_registered_model_alias(name, "previous", cur.version)
    return cur.version, prev.version


def checks(champion, candidate):
    out = []
    for h in ("7", "14"):
        c, n = champion["horizons"][h], candidate["horizons"][h]
        z = n["z"]
        out.append((f"{h}d quantiles ordered", z[0] < z[1] < z[2], str([round(v, 3) for v in z])))
        out.append((f"{h}d median near zero", abs(z[1]) <= MAX_MEDIAN, f"{z[1]:.3f}"))
        change = (z[2] - z[0]) / (c["z"][2] - c["z"][0]) - 1
        out.append((f"{h}d width within {MAX_WIDTH_CHANGE:.0%} of the champion", abs(change) <= MAX_WIDTH_CHANGE, f"{change:+.1%}"))
        out.append((f"{h}d at least as many training rows", n["n_train"] >= c["n_train"], f"{n['n_train']} vs {c['n_train']}"))
    out.append(("fitted later than the champion", candidate["asof"] > champion["asof"], f"{candidate['asof']} vs {champion['asof']}"))
    return out


def show_status(client, name=MODEL_NAME):
    held = {}
    for alias in ("champion", "candidate", "previous"):
        v = alias_version(client, alias, name)
        if v is not None:
            held.setdefault(str(v.version), []).append(alias)
    for mv in sorted(client.search_model_versions(f"name='{name}'"), key=lambda m: int(m.version)):
        m = load_model(mv)
        n7, n14 = m["horizons"]["7"]["n_train"], m["horizons"]["14"]["n_train"]
        print(f"v{mv.version}  aliases {held.get(str(mv.version)) or '-'}  fitted {m['asof']}  n_train {n7}/{n14}  commit {str(m.get('git_commit', '?'))[:8]}")


def apply_serving():
    from serving.export_champion import main as export

    export()
    r = subprocess.run(["docker", "compose", "-f", "serving/docker-compose.yml", "restart", "forecaster"])
    print("API restarted" if r.returncode == 0 else "API restart FAILED; the daily job will retry it")


def main(argv=None):
    p = argparse.ArgumentParser(prog="ml.registry")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    pr = sub.add_parser("promote")
    pr.add_argument("version")
    pr.add_argument("--force", action="store_true")
    pr.add_argument("--yes", action="store_true")
    rb = sub.add_parser("rollback")
    rb.add_argument("--yes", action="store_true")
    a = p.parse_args(argv)
    mlflow.set_tracking_uri(TRACKING_URI)
    client = MlflowClient()
    if a.cmd == "status":
        show_status(client)
        return 0
    cur, prev = alias_version(client, "champion"), alias_version(client, "previous")
    if a.cmd == "rollback":
        if prev is None or cur is None:
            print("nothing to roll back to")
            return 2
        if not a.yes:
            print(f"dry run: champion v{cur.version} would be replaced by v{prev.version}; add --yes to roll back")
            return 1
        undone, now = rollback(client)
        print(f"champion is now v{now} (was v{undone})")
        apply_serving()
        return 0
    if cur is not None and str(cur.version) == str(a.version):
        print(f"v{a.version} is already the champion")
        return 2
    target = client.get_model_version(MODEL_NAME, a.version)
    results = checks(load_model(cur), load_model(target)) if cur else []
    for label, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {label}: {detail}")
    if any(not ok for _, ok, _ in results) and not a.force:
        print("sanity checks failed; add --force to override")
        return 2
    if not a.yes:
        print(f"dry run: v{a.version} would replace v{cur.version if cur else '-'}; add --yes to promote")
        return 1
    before = promote(client, a.version)
    print(f"champion is now v{a.version} (was v{before}); roll back with: python -m ml.registry rollback --yes")
    apply_serving()
    return 0


if __name__ == "__main__":
    sys.exit(main())
