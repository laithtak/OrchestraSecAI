"""Contract checks for the versioned synthetic evaluation runner."""

import json

import pytest

from .evaluate_predictions import DATASET, evaluate


def test_reports_per_language_cases_and_provenance():
    reference = json.loads(DATASET.read_text())
    predictions = {
        "dataset_version": reference["version"],
        "model_id": "fixture-only",
        "model_version": "v1",
        "cases": [
            {"case_id": case["case_id"], "ranked": list(case["relevant"]), "latency_ms": 1.0}
            for case in reference["cases"]
        ],
    }
    result = evaluate(reference, predictions)
    assert set(result["languages"]) == {"en", "ar"}
    assert all(group["cases"] == 2 for group in result["languages"].values())
    assert all(group["proposal_cases"] == 0 for group in result["languages"].values())


def test_rejects_missing_and_wrong_dataset_cases():
    reference = json.loads(DATASET.read_text())
    base = {"dataset_version": reference["version"], "model_id": "fixture", "model_version": "v1"}
    with pytest.raises(ValueError):
        evaluate(reference, {**base, "cases": []})
    with pytest.raises(ValueError):
        evaluate(reference, {**base, "dataset_version": "other", "cases": []})
