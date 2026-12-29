"""Score a versioned synthetic GRC set against saved model predictions.

Run from apps/api with ``python tests/evaluation/evaluate_predictions.py predictions.json``.
"""

import argparse
import json
from pathlib import Path

try:
    from .grc_metrics import Prediction, Proposal, Reference, score
except ImportError:
    from grc_metrics import Prediction, Proposal, Reference, score


DATASET = Path(__file__).parent / "fixtures" / "synthetic_grc_v1.json"


def evaluate(reference_data: dict, prediction_data: dict) -> dict:
    if prediction_data.get("dataset_version") != reference_data.get("version"):
        raise ValueError("Prediction dataset version differs from reference version")
    if not prediction_data.get("model_id") or not prediction_data.get("model_version"):
        raise ValueError("Predictions require model_id and model_version")
    references = [
        Reference(
            case["case_id"],
            case["language"],
            frozenset(case["relevant"]),
            frozenset(case["supporting"]),
            case["status"],
            case["abstain"],
        )
        for case in reference_data["cases"]
    ]
    predictions = []
    for case in prediction_data["cases"]:
        raw_proposal = case.get("proposal")
        proposal = None
        if raw_proposal is not None:
            proposal = Proposal(
                frozenset(raw_proposal["mapped"]),
                frozenset(raw_proposal["cited"]),
                raw_proposal["status"],
                raw_proposal["abstained"],
                raw_proposal["valid"],
                raw_proposal.get("cost_microusd"),
            )
        predictions.append(
            Prediction(case["case_id"], tuple(case["ranked"]), case["latency_ms"], proposal)
        )
    scores = {}
    for language in sorted({case.language for case in references}):
        language_ids = {case.case_id for case in references if case.language == language}
        scores[language] = score(
            [case for case in references if case.language == language],
            [case for case in predictions if case.case_id in language_ids],
        )
    if len(predictions) != len(references):
        raise ValueError("Predictions contain an unknown or duplicate case")
    return {
        "dataset_version": reference_data["version"],
        "model_id": prediction_data["model_id"],
        "model_version": prediction_data["model_version"],
        "languages": scores,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "predictions", type=Path, help="JSON predictions with dataset and model versions"
    )
    parser.add_argument("--references", type=Path, default=DATASET)
    args = parser.parse_args()
    result = evaluate(
        json.loads(args.references.read_text()), json.loads(args.predictions.read_text())
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
