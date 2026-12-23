import joblib
import pytest

from maroc_connect.common import digest, write_json
from maroc_connect.serving import load_bundle
from maroc_connect.training import rollback


def test_integrity_check_rejects_modified_artifact(tmp_path, bundle):
    artifact = tmp_path / "models/releases/one/bundle.joblib"
    artifact.parent.mkdir(parents=True)
    joblib.dump(bundle, artifact)
    write_json(tmp_path / "models/current.json", {"path": "models/releases/one/bundle.joblib", "sha256": digest(artifact)})
    assert load_bundle(tmp_path)["version"] == bundle["version"]
    artifact.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="Empreinte"):
        load_bundle(tmp_path)


def test_rejects_artifact_path_outside_models(tmp_path):
    write_json(tmp_path / "models/current.json", {"path": "outside.joblib", "sha256": "a" * 64})
    with pytest.raises(ValueError, match="interdit"):
        load_bundle(tmp_path)


def test_rollback_restores_previous_model(tmp_path, bundle):
    for version in ["old", "new"]:
        artifact = tmp_path / f"models/releases/{version}/bundle.joblib"
        artifact.parent.mkdir(parents=True)
        joblib.dump({**bundle, "version": version}, artifact)
        release = {"run_id": version, "path": artifact.relative_to(tmp_path).as_posix(), "sha256": digest(artifact)}
        write_json(tmp_path / ("models/current.json" if version == "new" else "models/previous.json"), release)
    rollback(tmp_path)
    assert load_bundle(tmp_path)["version"] == "old"
    rollback(tmp_path)
    assert load_bundle(tmp_path)["version"] == "new"
