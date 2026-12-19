"""Text preparation and prediction for issue categorisation."""

from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


@dataclass(frozen=True)
class Prediction:
    category: str
    confidence: float
    probabilities: dict[str, float]


def prepare_text(title: str | None, body: str | None) -> str:
    """Join the nonempty title and body with a newline."""
    parts = ((title or "").strip(), (body or "").strip())
    return "\n".join(part for part in parts if part)


def build_pipeline() -> Pipeline:
    """Construct the unfitted category pipeline."""
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=30000),
            ),
            (
                "classifier",
                LogisticRegression(
                    max_iter=1000, class_weight="balanced", random_state=42
                ),
            ),
        ]
    )


def predict_issue(
    pipeline: Pipeline, title: str | None, body: str | None
) -> Prediction:
    """Predict a category using a fitted pipeline."""
    text = prepare_text(title, body)
    if not text:
        raise ValueError("An issue needs a title or body for prediction.")

    scores = pipeline.predict_proba([text])[0]
    by_class = {
        str(category): float(score)
        for category, score in zip(pipeline.classes_, scores, strict=True)
    }
    probabilities = dict(sorted(by_class.items()))
    category = max(probabilities, key=probabilities.__getitem__)
    return Prediction(category, probabilities[category], probabilities)
