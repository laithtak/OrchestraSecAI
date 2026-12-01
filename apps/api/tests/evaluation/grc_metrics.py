"""Score labeled synthetic GRC cases independently of provider response formats."""

from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True, slots=True)
class Reference:
    case_id: str
    language: str
    relevant: frozenset[str]
    supporting: frozenset[str]
    status: str
    abstain: bool = False


@dataclass(frozen=True, slots=True)
class Proposal:
    mapped: frozenset[str]
    cited: frozenset[str]
    status: str | None
    abstained: bool
    valid: bool
    cost_microusd: int | None = None


@dataclass(frozen=True, slots=True)
class Prediction:
    case_id: str
    ranked: tuple[str, ...]
    latency_ms: float
    proposal: Proposal | None = None


def _ratio(numerator: float, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def score(
    references: list[Reference],
    predictions: list[Prediction],
    *,
    rank_limit: int = 5,
) -> dict[str, float | int | None]:
    """Return micro-averaged retrieval and evidence metrics for one model and language."""
    case_ids = {reference.case_id for reference in references}
    by_id = {prediction.case_id: prediction for prediction in predictions}
    if (
        len(case_ids) != len(references)
        or len(by_id) != len(predictions)
        or by_id.keys() != case_ids
        or rank_limit < 1
        or len({reference.language for reference in references}) > 1
    ):
        raise ValueError("Use one language, one prediction per unique reference and a rank limit")

    reciprocal_ranks = []
    retrieval_hits = relevant_count = 0
    mapping_hits = mapped_count = expected_mappings = 0
    citation_hits = citation_count = 0
    proposal_cases = agreement = abstention_hits = abstention_cases = unsupported = valid_count = 0
    recorded_costs = []
    for reference in references:
        prediction = by_id[reference.case_id]
        top_ranked = prediction.ranked[:rank_limit]
        retrieval_hits += len(reference.relevant.intersection(top_ranked))
        relevant_count += len(reference.relevant)
        if reference.relevant:
            first_rank = next(
                (rank for rank, item in enumerate(top_ranked, 1) if item in reference.relevant),
                None,
            )
            reciprocal_ranks.append(1 / first_rank if first_rank else 0.0)
        proposal = prediction.proposal
        if proposal is None:
            continue
        proposal_cases += 1
        mapped = proposal.mapped if proposal.valid else frozenset()
        cited = proposal.cited if proposal.valid else frozenset()
        mapping_hits += len(reference.supporting & mapped)
        mapped_count += len(mapped)
        expected_mappings += len(reference.supporting)
        citation_hits += len(reference.supporting & cited)
        citation_count += len(cited)
        valid_count += proposal.valid
        agreement += proposal.valid and proposal.status == reference.status
        abstention_cases += reference.abstain
        abstention_hits += reference.abstain and proposal.valid and proposal.abstained
        unsupported += proposal.valid and (
            bool(cited - reference.supporting)
            or (not proposal.abstained and not cited)
            or (reference.abstain and not proposal.abstained)
        )
        if proposal.cost_microusd is not None:
            recorded_costs.append(proposal.cost_microusd)

    return {
        "cases": len(references),
        "proposal_cases": proposal_cases,
        "rank_limit": rank_limit,
        "retrieval_recall": _ratio(retrieval_hits, relevant_count),
        "retrieval_mrr": _ratio(sum(reciprocal_ranks), len(reciprocal_ranks)),
        "mapping_precision": _ratio(mapping_hits, mapped_count),
        "mapping_recall": _ratio(mapping_hits, expected_mappings),
        "citation_support_precision": _ratio(citation_hits, citation_count),
        "status_agreement": _ratio(agreement, proposal_cases),
        "insufficient_evidence_abstention": _ratio(abstention_hits, abstention_cases),
        "unsupported_output_rate": _ratio(unsupported, proposal_cases),
        "valid_output_rate": _ratio(valid_count, proposal_cases),
        "median_latency_ms": median(prediction.latency_ms for prediction in predictions)
        if predictions
        else None,
        "cost_reported_cases": len(recorded_costs),
        "observed_cost_microusd": sum(recorded_costs) if recorded_costs else None,
    }
