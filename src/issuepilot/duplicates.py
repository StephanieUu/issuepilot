"""Rank possible duplicate issues for human review."""

from dataclasses import dataclass
from functools import cache
from numbers import Real
from threading import Lock
from typing import TYPE_CHECKING, ClassVar, Protocol

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from issuepilot.classifier import prepare_text
from issuepilot.domain import GitHubIssue

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_MODEL_LOAD_LOCK = Lock()


@dataclass(frozen=True)
class DuplicateCandidate:
    """An issue whose similarity warrants a human check."""

    issue: GitHubIssue
    similarity: float
    label: ClassVar[str] = "Possible duplicate candidate requiring human confirmation"


class Embedder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray:
        """Return one embedding row per input text."""
        ...


@cache
def _load_model() -> "SentenceTransformer":
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(_MODEL_NAME)


class MiniLMEmbedder:
    """Encode issue text locally with a lazily loaded, process-cached model."""

    def encode(self, texts: list[str]) -> np.ndarray:
        with _MODEL_LOAD_LOCK:
            model = _load_model()
        return model.encode(texts, convert_to_numpy=True, show_progress_bar=False)


def find_duplicates(
    selected: GitHubIssue,
    corpus: list[GitHubIssue],
    embedder: Embedder,
    top_k: int = 3,
    threshold: float = 0.55,
) -> list[DuplicateCandidate]:
    """Return review candidates whose cosine similarity meets the threshold."""
    if type(top_k) is not int or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")
    if not isinstance(threshold, Real) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1 inclusive.")

    selected_text = prepare_text(selected.title, selected.body)
    if not selected_text:
        return []

    selected_key = (selected.repository.casefold(), selected.number)
    eligible = []
    texts = [selected_text]
    for issue in corpus:
        if (issue.repository.casefold(), issue.number) == selected_key:
            continue
        text = prepare_text(issue.title, issue.body)
        if text:
            eligible.append(issue)
            texts.append(text)
    if not eligible:
        return []

    embeddings = embedder.encode(texts)
    if (
        not isinstance(embeddings, np.ndarray)
        or embeddings.ndim != 2
        or embeddings.shape[0] != len(texts)
        or embeddings.shape[1] == 0
        or embeddings.dtype.kind not in "fiu"
        or not np.isfinite(embeddings).all()
    ):
        raise ValueError(
            "Embeddings must contain one nonempty, finite numeric vector per issue."
        )

    # Scaling by the largest coordinate avoids overflow or underflow in cosine norms.
    vectors = embeddings.astype(np.float64)
    scales = np.max(np.abs(vectors), axis=1)
    nonzero = scales > 0
    if not nonzero[0]:
        return []
    vectors[nonzero] /= scales[nonzero, None]
    scores = cosine_similarity(vectors[:1], vectors[1:])[0].clip(-1.0, 1.0)
    candidates = [
        DuplicateCandidate(issue, float(score))
        for issue, score, valid in zip(eligible, scores, nonzero[1:], strict=True)
        if valid and score >= threshold
    ]
    candidates.sort(
        key=lambda candidate: (
            -candidate.similarity,
            candidate.issue.repository.casefold(),
            candidate.issue.number,
        )
    )
    return candidates[:top_k]
