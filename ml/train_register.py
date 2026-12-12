import json
import subprocess
import tempfile
from pathlib import Path

import mlflow
import pandas as pd
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from ml.features import build_panel
from serving.forecaster import fit

TRACKING_URI = "sqlite:///mlflow.db"
EXPERIMENT = "mandi-pulse-forecaster"
MODEL_NAME = "mandi-pulse-forecaster"
ARTIFACT_ROOT = Path("mlartifacts").resolve().as_uri()
EVAL_CSV = "ml/results/volscaled_backtest.csv"


def git(*args):
    try:
        return subprocess.check_output(["git", *args], text=True).strip()
    except Exception:
        return "unknown"


def backtest_metrics():
    ev = pd.read_csv(EVAL_CSV)
    out = {}
    for (tier, h), g in ev.groupby(["tier", "horizon"]):
        out[f"backtest_pinball_{tier}_{h}d"] = float(g["pin_vol"].median())
        out[f"backtest_coverage_{tier}_{h}d"] = float(g["cov_vol"].median())
    return out


def ensure_experiment():
    client = MlflowClient()
    if client.get_experiment_by_name(EXPERIMENT) is None:
        client.create_experiment(EXPERIMENT, artifact_location=ARTIFACT_ROOT)
    mlflow.set_experiment(EXPERIMENT)
    return client


def register(client, run_id):
    try:
        client.get_registered_model(MODEL_NAME)
    except MlflowException:
        client.create_registered_model(MODEL_NAME, description="Volatility-scaled 10/50/90 price range forecaster")
    mv = client.create_model_version(MODEL_NAME, source=f"runs:/{run_id}/forecaster", run_id=run_id)
    try:
        client.get_model_version_by_alias(MODEL_NAME, "champion")
        alias = "candidate"
    except MlflowException:
        alias = "champion"
    client.set_registered_model_alias(MODEL_NAME, alias, mv.version)
    return mv, alias


def main():
    mlflow.set_tracking_uri(TRACKING_URI)
    client = ensure_experiment()
    panel = build_panel(pd.read_parquet("data/series_daily.parquet"))
    model = fit(panel, panel["date"].max())
    model["git_commit"] = git("rev-parse", "HEAD")
    with mlflow.start_run(run_name=f"fit-{model['asof']}") as run:
        mlflow.set_tags({"method": "volatility_scaled_range", "git_commit": model["git_commit"],
                         "git_dirty": str(git("status", "--porcelain") != "")})
        mlflow.log_params({"asof": model["asof"], "quantiles": "0.1,0.5,0.9", "horizons": "7,14",
                           "vol_window_days": 90, "n_series": int(panel["code"].nunique())})
        for h, v in model["horizons"].items():
            mlflow.log_metric(f"n_train_{h}d", v["n_train"])
            for q, z in zip(model["quantiles"], v["z"]):
                mlflow.log_metric(f"z{round(q * 100)}_{h}d", z)
        mlflow.log_metrics(backtest_metrics())
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "model.json"
            path.write_text(json.dumps(model, indent=2))
            mlflow.log_artifact(str(path), artifact_path="forecaster")
        run_id = run.info.run_id
    mv, alias = register(client, run_id)
    print(f"run {run_id}")
    print(f"registered {MODEL_NAME} version {mv.version} with alias '{alias}'")
    print(f"as of {model['asof']}, commit {model['git_commit'][:8]}")
    for h, v in model["horizons"].items():
        print(f"  {h}-day: n_train {v['n_train']}, z (10/50/90) {[round(x, 4) for x in v['z']]}")
    got = client.get_model_version_by_alias(MODEL_NAME, alias)
    with tempfile.TemporaryDirectory() as d:
        local = mlflow.artifacts.download_artifacts(artifact_uri=got.source, dst_path=d)
        loaded = json.loads((Path(local) / "model.json").read_text())
    assert loaded == model, "registered artifact differs from the fitted model"
    print("round trip OK: the registered artifact equals the fitted model")


if __name__ == "__main__":
    main()
