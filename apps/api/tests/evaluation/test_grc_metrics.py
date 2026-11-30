"""Verify synthetic evaluation metrics against hand-scored examples."""

import pytest

from .grc_metrics import Prediction, Proposal, Reference, score


def test_scores_rank_and_proposal_support_with_missing_evidence():
    references = [
        Reference("supported", "en", frozenset({"e1"}), frozenset({"e1"}), "compliant"),
        Reference("missing", "en", frozenset(), frozenset(), "insufficient_evidence", abstain=True),
    ]
    predictions = [
        Prediction(
            "supported",
            ("irrelevant", "irrelevant", "e1"),
            100.0,
            Proposal(
                frozenset({"e1", "irrelevant"}),
                frozenset({"e1", "fabricated"}),
                "compliant",
                False,
                True,
                5,
            ),
        ),
        Prediction(
            "missing",
            (),
            50.0,
            Proposal(frozenset(), frozenset(), "insufficient_evidence", True, True),
        ),
    ]
    report = score(references, predictions, rank_limit=3)
    assert report == {
        "cases": 2,
        "proposal_cases": 2,
        "rank_limit": 3,
        "retrieval_recall": 1.0,
        "retrieval_mrr": 1 / 3,
        "mapping_precision": 0.5,
        "mapping_recall": 1.0,
        "citation_support_precision": 0.5,
        "status_agreement": 1.0,
        "insufficient_evidence_abstention": 1.0,
        "unsupported_output_rate": 0.5,
        "valid_output_rate": 1.0,
        "median_latency_ms": 75.0,
        "cost_reported_cases": 1,
        "observed_cost_microusd": 5,
    }


def test_invalid_model_responses_count_in_agreement_and_validity_denominators():
    reference = Reference(
        "missing", "ar", frozenset(), frozenset(), "insufficient_evidence", abstain=True
    )
    result = Prediction("missing", (), 20.0, Proposal(frozenset(), frozenset(), None, False, False))
    report = score([reference], [result])
    assert report["status_agreement"] == 0
    assert report["insufficient_evidence_abstention"] == 0
    assert report["valid_output_rate"] == 0


def test_retrieval_only_and_unknown_cost_remain_undefined_for_model_metrics():
    reference = Reference("missing", "ar", frozenset(), frozenset(), "insufficient_evidence")
    report = score([reference], [Prediction("missing", (), 20.0)])
    assert report["proposal_cases"] == 0
    assert report["status_agreement"] is None
    assert report["retrieval_mrr"] is None
    assert report["mapping_precision"] is None
    assert report["citation_support_precision"] is None
    assert report["observed_cost_microusd"] is None


def test_does_not_omit_unanswered_cases():
    reference = Reference("missing", "ar", frozenset(), frozenset(), "insufficient_evidence")
    with pytest.raises(ValueError, match="one prediction"):
        score([reference], [])
