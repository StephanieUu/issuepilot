import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from issuepilot.domain import GitHubIssue


def issue(
    number: int, title: str, repository: str = "org/repo", body: str = ""
) -> GitHubIssue:
    return GitHubIssue(number, repository, title, body, (), "open", "")


class FakeEmbedder:
    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self.vectors = vectors
        self.batches: list[list[str]] = []

    def encode(self, texts: list[str]) -> np.ndarray:
        self.batches.append(texts)
        return np.array([self.vectors[text] for text in texts])


def test_excludes_selected_identity_but_keeps_same_number_in_another_repository() -> (
    None
):
    from issuepilot.duplicates import DuplicateCandidate, find_duplicates

    selected = issue(7, "  Crash on start  ", body=" Windows ")
    cross_repo = issue(7, "  Startup crash  ", "org/another", body=" Restart ")
    embedder = FakeEmbedder(
        {"Crash on start\nWindows": [1, 0], "Startup crash\nRestart": [2, 0]}
    )

    results = find_duplicates(
        selected,
        [selected, issue(7, "Changed title", "Org/Repo"), cross_repo],
        embedder,
    )

    assert results == [DuplicateCandidate(cross_repo, 1.0)]
    assert (
        results[0].label == "Possible duplicate candidate requiring human confirmation"
    )
    assert embedder.batches == [["Crash on start\nWindows", "Startup crash\nRestart"]]


def test_default_threshold_and_top_three_return_descending_cosine_scores() -> None:
    from issuepilot.duplicates import find_duplicates

    selected = issue(1, "selected")
    embedder = FakeEmbedder(
        {
            "selected": [2, 0],
            "low": [1, 4],
            "third": [4, 3],
            "best": [10, 0],
            "fourth": [3, 4],
            "second": [3, 1],
            "opposite": [-1, 0],
        }
    )
    corpus = [
        issue(number, title) for number, title in enumerate(embedder.vectors, start=1)
    ]

    candidates = find_duplicates(selected, corpus, embedder)

    assert [candidate.issue.title for candidate in candidates] == [
        "best",
        "second",
        "third",
    ]
    assert [candidate.similarity for candidate in candidates] == pytest.approx(
        [1.0, 3 / np.sqrt(10), 0.8]
    )
    assert [
        candidate.issue.title
        for candidate in find_duplicates(selected, corpus, embedder, top_k=5)
    ] == [
        "best",
        "second",
        "third",
        "fourth",
    ]


def test_equal_scores_are_ordered_by_repository_and_number() -> None:
    from issuepilot.duplicates import find_duplicates

    a2, a1, b1 = (
        issue(2, "same", "org/a"),
        issue(1, "same", "org/a"),
        issue(1, "same", "org/b"),
    )
    selected = issue(1, "same")
    embedder = FakeEmbedder({"same": [1, 0]})

    assert [
        result.issue
        for result in find_duplicates(selected, [b1, a2, a1], embedder, top_k=2)
    ] == [a1, a2]


@pytest.mark.parametrize("corpus", [[], [issue(1, "selected")], [issue(2, " \t ")]])
def test_empty_eligible_corpus_does_not_encode(corpus: list[GitHubIssue]) -> None:
    from issuepilot.duplicates import find_duplicates

    embedder = FakeEmbedder({})

    assert find_duplicates(issue(1, "selected"), corpus, embedder) == []
    assert embedder.batches == []


def test_blank_selected_issue_does_not_encode() -> None:
    from issuepilot.duplicates import find_duplicates

    embedder = FakeEmbedder({})
    assert find_duplicates(issue(1, "  "), [issue(2, "candidate")], embedder) == []
    assert embedder.batches == []


@pytest.mark.parametrize("top_k", [0, -1, 1.5, True])
def test_invalid_top_k_is_rejected(top_k: int) -> None:
    from issuepilot.duplicates import find_duplicates

    with pytest.raises(ValueError, match="top_k"):
        find_duplicates(issue(1, "selected"), [], FakeEmbedder({}), top_k=top_k)


@pytest.mark.parametrize("threshold", [-0.01, 1.01, float("nan"), float("inf"), "0.55"])
def test_invalid_threshold_is_rejected(threshold: float) -> None:
    from issuepilot.duplicates import find_duplicates

    with pytest.raises(ValueError, match="threshold"):
        find_duplicates(issue(1, "selected"), [], FakeEmbedder({}), threshold=threshold)


@pytest.mark.parametrize(
    "vectors",
    [
        np.empty((2, 0)),
        np.ones((1, 2)),
        np.ones(2),
        np.array([[1, 0], [np.nan, 0]]),
        np.array([[1, 0], [np.inf, 0]]),
        np.array([["a", "b"], ["c", "d"]]),
    ],
)
def test_invalid_embeddings_raise_a_clear_error(vectors: np.ndarray) -> None:
    from issuepilot.duplicates import find_duplicates

    embedder = Mock()
    embedder.encode.return_value = vectors

    with pytest.raises(ValueError, match="[Ee]mbeddings"):
        find_duplicates(issue(1, "selected"), [issue(2, "candidate")], embedder)


def test_zero_vectors_do_not_qualify_even_at_zero_threshold() -> None:
    from issuepilot.duplicates import find_duplicates

    selected, zero, orthogonal = (
        issue(1, "selected"),
        issue(2, "zero"),
        issue(3, "orthogonal"),
    )
    embedder = FakeEmbedder({"selected": [1, 0], "zero": [0, 0], "orthogonal": [0, 1]})

    results = find_duplicates(selected, [zero, orthogonal], embedder, threshold=0)
    assert [(candidate.issue, candidate.similarity) for candidate in results] == [
        (orthogonal, 0.0)
    ]
    assert find_duplicates(zero, [selected], embedder, threshold=0) == []


def test_minilm_loads_lazily_and_reuses_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from issuepilot import duplicates

    model = Mock()
    vectors = np.array([[1, 2]])
    model.encode.return_value = vectors
    constructor = Mock(return_value=model)
    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=constructor),
    )
    duplicates._load_model.cache_clear()
    try:
        first = duplicates.MiniLMEmbedder()
        second = duplicates.MiniLMEmbedder()
        constructor.assert_not_called()

        np.testing.assert_array_equal(first.encode(["one"]), vectors)
        np.testing.assert_array_equal(second.encode(["two"]), vectors)

        constructor.assert_called_once_with("sentence-transformers/all-MiniLM-L6-v2")
        assert model.encode.call_count == 2
    finally:
        duplicates._load_model.cache_clear()
