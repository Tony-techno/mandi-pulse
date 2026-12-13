import json
import tempfile
from pathlib import Path

import mlflow
from mlflow import MlflowClient

from ml.train_register import MODEL_NAME, TRACKING_URI

OUT = Path("serving/state/model.json")


def main(alias="champion"):
    mlflow.set_tracking_uri(TRACKING_URI)
    mv = MlflowClient().get_model_version_by_alias(MODEL_NAME, alias)
    with tempfile.TemporaryDirectory() as d:
        local = mlflow.artifacts.download_artifacts(artifact_uri=mv.source, dst_path=d)
        model = json.loads((Path(local) / "model.json").read_text())
    model["registry"] = {"name": MODEL_NAME, "version": int(mv.version), "alias": alias, "run_id": mv.run_id}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(model, indent=2))
    print(f"exported {MODEL_NAME} version {mv.version} (alias '{alias}', run {mv.run_id[:8]}) to {OUT}; fitted as of {model['asof']}")


if __name__ == "__main__":
    main()
