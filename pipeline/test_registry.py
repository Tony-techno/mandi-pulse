import json

import mlflow
import pytest
from mlflow import MlflowClient

from ml.registry import alias_version, checks, load_model, promote, rollback


def model(asof, z7, z14, n=1000):
    return {"asof": asof, "horizons": {"7": {"z": z7, "n_train": n}, "14": {"z": z14, "n_train": n}}}


@pytest.fixture()
def reg(tmp_path):
    old = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path}/t.db")
    client = MlflowClient()
    exp = client.create_experiment("t", artifact_location=(tmp_path / "art").as_uri())
    client.create_registered_model("m")

    def add(payload):
        run = client.create_run(exp)
        f = tmp_path / "model.json"
        f.write_text(json.dumps(payload))
        client.log_artifact(run.info.run_id, str(f), artifact_path="forecaster")
        return client.create_model_version("m", f"runs:/{run.info.run_id}/forecaster", run.info.run_id).version

    yield client, add
    mlflow.set_tracking_uri(old)


def two_versions(client, add):
    v1 = add(model("2026-11-28", [-1.5, 0.0, 1.7], [-1.8, 0.0, 2.4]))
    client.set_registered_model_alias("m", "champion", v1)
    v2 = add(model("2026-12-16", [-1.5, 0.0, 1.7], [-1.8, 0.0, 2.4], n=1100))
    client.set_registered_model_alias("m", "candidate", v2)
    return v1, v2


def test_promote_moves_aliases(reg):
    client, add = reg
    v1, v2 = two_versions(client, add)
    assert promote(client, v2, "m") == v1
    assert alias_version(client, "champion", "m").version == v2
    assert alias_version(client, "previous", "m").version == v1
    assert alias_version(client, "candidate", "m") is None


def test_promote_current_champion_raises(reg):
    client, add = reg
    v1, _ = two_versions(client, add)
    with pytest.raises(ValueError, match="already the champion"):
        promote(client, v1, "m")


def test_rollback_toggles(reg):
    client, add = reg
    v1, v2 = two_versions(client, add)
    promote(client, v2, "m")
    assert rollback(client, "m") == (v2, v1)
    assert alias_version(client, "champion", "m").version == v1
    assert rollback(client, "m") == (v1, v2)
    assert alias_version(client, "champion", "m").version == v2


def test_rollback_without_previous_raises(reg):
    client, add = reg
    v1 = add(model("2026-11-28", [-1.5, 0.0, 1.7], [-1.8, 0.0, 2.4]))
    client.set_registered_model_alias("m", "champion", v1)
    with pytest.raises(ValueError, match="nothing to roll back"):
        rollback(client, "m")


def test_load_model_roundtrip(reg):
    client, add = reg
    payload = model("2026-11-28", [-1.5, 0.0, 1.7], [-1.8, 0.0, 2.4])
    v = add(payload)
    assert load_model(client.get_model_version("m", v)) == payload


def test_checks_pass_for_a_similar_candidate():
    ch = model("2026-11-28", [-1.5, 0.0, 1.7], [-1.8, 0.0, 2.4])
    ca = model("2026-12-16", [-1.55, 0.01, 1.75], [-1.85, 0.02, 2.45], n=1100)
    assert all(ok for _, ok, _ in checks(ch, ca))


def test_checks_fail_for_a_much_wider_candidate():
    ch = model("2026-11-28", [-1.5, 0.0, 1.7], [-1.8, 0.0, 2.4])
    ca = model("2026-12-16", [-3.0, 0.0, 3.4], [-1.8, 0.0, 2.4], n=1100)
    failed = [label for label, ok, _ in checks(ch, ca) if not ok]
    assert failed == ["7d width within 25% of the champion"]


def test_status_lists_aliases(reg, capsys):
    from ml.registry import show_status

    client, add = reg
    two_versions(client, add)
    show_status(client, "m")
    out = capsys.readouterr().out
    assert "v1  aliases ['champion']" in out and "v2  aliases ['candidate']" in out
