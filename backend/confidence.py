"""Deterministic confidence labels for advisory answers."""

from statistics import mean
from typing import Literal

CONFIDENCE_THRESHOLDS = {
    "good_best": 0.55,
    "good_average": 0.40,
    "weak_best": 0.30,
    "weak_average": 0.20,
}


def compute_confidence(
    retrieval_results: list[dict] | None, answer: dict
) -> tuple[Literal["High", "Medium", "Low"] | None, str | None]:
    if retrieval_results is None:
        return None, None
    if not answer["is_corpus_verified"]:
        return "Low", "Not grounded in the statute corpus"

    # These citations have already passed the advisory provenance check.
    cited_ids = {
        citation.chunk_id
        for citation in answer["citations"]
        if citation.chunk_id and citation.section_number.strip()
    }
    supporting_chunks = [
        chunk for chunk in retrieval_results if chunk["chunk_id"] in cited_ids
    ]
    if not supporting_chunks:
        return "Low", "No validated section citation"
    if any(chunk["exact_section_lookup"] for chunk in supporting_chunks):
        return "High", "Exact section match"

    scores = [
        chunk["measured_dense_similarity"]
        for chunk in retrieval_results
        if chunk["measured_dense_similarity"] is not None
    ]
    if not scores:
        return "Low", "No measured retrieval similarity"

    best, average = max(scores), mean(scores)
    thresholds = CONFIDENCE_THRESHOLDS
    if best < thresholds["weak_best"] or average < thresholds["weak_average"]:
        return "Low", "Weak retrieval similarity"

    good_similarity = best >= thresholds["good_best"] and average >= thresholds["good_average"]
    support_count = len({chunk["chunk_id"] for chunk in supporting_chunks})
    if good_similarity and support_count >= 2:
        return "High", "Strong retrieval similarity and multiple validated source chunks"
    if support_count == 1:
        return "Medium", "One validated source chunk supports the answer"
    return "Medium", "Moderate retrieval similarity with validated source chunks"
