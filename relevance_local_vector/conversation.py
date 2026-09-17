"""Whole-focus cosine and contextual, scale-relative user priority."""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from itertools import islice
from typing import Any

import numpy as np

from .store import Document
from .vectors import cosine_f32


@dataclass(frozen=True, slots=True)
class RankedMessage:
    document: Document
    cosine: float
    priority: float
    context_match: dict[str, str]


def reference_key(reference: Any) -> tuple[str, str, str]:
    return reference["authority_id"], reference["brane_id"], reference["version_brane_id"]


def rank_conversation(
    *,
    documents: tuple[Document, ...],
    focus: tuple[tuple[dict[str, str], tuple[float, ...]], ...],
    nominate: Callable[[tuple[float, ...], int], tuple[Document, ...]] | None,
    assessments: tuple[dict[str, Any], ...],
) -> tuple[tuple[RankedMessage, ...], float, int]:
    if not focus:
        raise ValueError("conversation focus is empty")
    focus_keys = {reference_key(reference) for reference, _ in focus}
    eligible = {
        item.key: item
        for item in documents
        if reference_key(item.claim_payload["target"]) not in focus_keys
    }
    neutral = {}
    # This provider-owned nomination budget is independent of page size and
    # feedback. Alternatives remain available when visible leaders are demoted.
    if nominate is None:
        neutral = dict(eligible)
    elif eligible:
        desired = min(512, len(eligible))
        for _, vector in focus:
            count = min(len(documents), desired)
            while True:
                candidates = nominate(vector, count)
                accepted = {item.key: item for item in candidates if item.key in eligible}
                if len(accepted) >= desired or count >= len(documents):
                    neutral.update(islice(accepted.items(), desired))
                    break
                count = min(len(documents), max(count + 1, count * 2))
    scores = score_candidates(tuple(neutral.values()), focus)
    sigma = statistics.pstdev(score for score, _ in scores.values()) if scores else 0.0
    votes = {}
    for assessment in assessments:
        command = assessment["command"]
        target = command["target"]
        if command["kind"] == "context_usefulness":
            votes[(target["authority_id"], target["brane_id"], target["version_id"])] = (
                command["direction"] * command["strength"]
            )
    promoted = tuple(
        item
        for item in eligible.values()
        if item.key not in neutral and votes.get(reference_key(item.claim_payload["target"]), 0) > 0
    )
    scores.update(score_candidates(promoted, focus))
    ranked = []
    for item in (*neutral.values(), *promoted):
        score, anchor = scores[item.key]
        vote = votes.get(reference_key(item.claim_payload["target"]), 0)
        ranked.append((RankedMessage(item, score, score + vote * sigma / 2, anchor), vote))
    ranked.sort(
        key=lambda item: (
            -item[0].priority,
            -item[1] if sigma == 0 else 0,
            -item[0].cosine,
            item[0].document.key,
        )
    )
    return tuple(item for item, _ in ranked), sigma, len(neutral)


def score_candidates(
    documents: tuple[Document, ...],
    focus: tuple[tuple[dict[str, str], tuple[float, ...]], ...],
) -> dict[tuple[str, ...], tuple[float, dict[str, str]]]:
    """Bounded BLAS nomination followed by the exact f32-product oracle.

    Float64 accumulation's rounding bound admits every possible winning anchor;
    math.fsum resolves those candidates, including ties, deterministically.
    """
    result = {}
    if not documents:
        return result
    dimensions = len(focus[0][1])
    epsilon = np.finfo(np.float64).eps
    tolerance = 4 * dimensions * epsilon / (1 - dimensions * epsilon)
    ordered_focus = tuple(sorted(focus, key=lambda pair: reference_key(pair[0])))
    focus_matrix = np.asarray([vector for _, vector in ordered_focus], dtype=np.float64)
    for offset in range(0, len(documents), 64):
        batch = documents[offset : offset + 64]
        matrix = np.asarray([item.vector for item in batch], dtype=np.float64)
        best = [(-math.inf, None) for _ in batch]
        for focus_offset in range(0, len(ordered_focus), 128):
            anchors = ordered_focus[focus_offset : focus_offset + 128]
            queries = focus_matrix[focus_offset : focus_offset + 128]
            estimates = np.clip(matrix @ queries.T, -1.0, 1.0)
            for index, item in enumerate(batch):
                threshold = max(float(estimates[index].max()), best[index][0]) - tolerance
                for anchor_index in np.flatnonzero(estimates[index] >= threshold):
                    reference, vector = anchors[int(anchor_index)]
                    exact = cosine_f32(item.vector, vector)
                    previous, previous_reference = best[index]
                    if exact > previous or (
                        exact == previous
                        and (
                            previous_reference is None
                            or reference_key(reference) < reference_key(previous_reference)
                        )
                    ):
                        best[index] = exact, reference
        for item, value in zip(batch, best, strict=True):
            if not math.isfinite(value[0]) or value[1] is None:
                raise ValueError("conversation scoring is unavailable")
            result[item.key] = value
    return result


def canonical_priority(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError("priority must be finite")
    text = f"{value:.12f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text
