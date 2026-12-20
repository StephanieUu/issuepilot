from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.pipeline import Pipeline

from issuepilot import service as triage
from issuepilot.classifier import Prediction, predict_issue
from issuepilot.config import load_settings
from issuepilot.domain import GitHubIssue
from issuepilot.duplicates import MiniLMEmbedder
from issuepilot.github_client import fetch_issues

_ROOT = Path(__file__).resolve().parent


@st.cache_resource(show_spinner=False)
def _category_model() -> Pipeline:
    pipeline = joblib.load(_ROOT / triage.V2_MODEL_PATH)
    if not isinstance(pipeline, Pipeline):
        raise TypeError("The local classifier artifact is not a pipeline.")
    return pipeline


def _predict(issue: GitHubIssue) -> Prediction:
    return predict_issue(_category_model(), issue.title, issue.body)


@st.cache_resource(show_spinner=False)
def _minilm() -> MiniLMEmbedder:
    return MiniLMEmbedder()


class _CachedEmbedder:
    def encode(self, texts: list[str]) -> np.ndarray:
        return _minilm().encode(texts)


def _render_import(service: triage.IssuePilotService) -> None:
    source, limit = st.columns([2, 1])
    repository = source.text_input(
        "GitHub repository", placeholder="owner/repository", key="repository"
    )
    max_pages = limit.slider("Maximum issue pages", 1, 5, 1, key="max_pages")
    if st.button("Import issues", type="primary", key="import_issues"):
        with st.spinner("Importing public issues from GitHub…"):
            try:
                imported = service.import_issues(
                    repository, max_pages=max_pages, token=load_settings().github_token
                )
            except triage.ServiceError as error:
                st.error(str(error))
            else:
                st.session_state["imported"] = imported
                st.session_state["predictions"] = {}
                for key in (
                    "selected_issue",
                    "review_payload",
                    "final_reply",
                    "decision",
                    "review_note",
                ):
                    st.session_state.pop(key, None)

    imported = st.session_state.get("imported")
    if imported is None:
        return
    st.metric("Imported issues", len(imported.issues), help=imported.repository)
    st.text(imported.repository)
    if not imported.issues:
        st.info("No issues were found in the requested pages.")
        return
    st.dataframe(
        [
            {
                "Number": issue.number,
                "Title": issue.title,
                "State": issue.state,
                "Labels": ", ".join(issue.labels),
            }
            for issue in imported.issues
        ],
        column_config={
            "Number": st.column_config.NumberColumn(width="small", format="%d"),
            "Title": st.column_config.TextColumn(width="large"),
            "State": st.column_config.TextColumn(width="small"),
            "Labels": st.column_config.TextColumn(width="medium"),
        },
        height=300,
        hide_index=True,
    )


def _render_review(service: triage.IssuePilotService) -> None:
    imported = st.session_state.get("imported")
    if imported is None or not imported.issues:
        st.info("Import a repository with issues to start a review.")
        return

    issues = {issue.number: issue for issue in imported.issues}
    number = st.selectbox(
        "Issue to review",
        list(issues),
        index=None,
        key="selected_issue",
        format_func=lambda value: f"#{value} {issues[value].title}",
    )
    if number is None:
        st.session_state.pop("review_payload", None)
        return
    issue = issues[number]
    with st.expander("Original issue"):
        st.text(f"#{issue.number} {issue.title}")
        st.text(issue.body or "No issue body.")
        st.text(f"Labels: {', '.join(issue.labels) or 'None'}")
        st.link_button("Open original issue on GitHub", issue.html_url)

    review = st.session_state.get("review_payload")
    if review is None or review.issue != issue:
        for key in ("review_payload", "final_reply", "decision", "review_note"):
            st.session_state.pop(key, None)
        with st.spinner("Preparing a prediction, candidates and reply draft…"):
            try:
                review = service.prepare_review(issue, imported.issues)
            except triage.ModelUnavailableError as error:
                st.warning(str(error))
                return
            except triage.ServiceError as error:
                st.error(str(error))
                return
        st.session_state["review_payload"] = review
        st.session_state["predictions"][issue.number] = review.prediction

    category, confidence = st.columns(2)
    category.metric("Predicted category", review.prediction.category)
    confidence.metric("Prediction confidence", f"{review.prediction.confidence:.1%}")

    candidates, draft = st.columns(2, gap="large")
    with candidates:
        st.subheader("Possible duplicate candidates (unconfirmed)")
        st.markdown(
            "**Uncalibrated similarity threshold (0.55).** Confirm each candidate before acting."
        )
        if not review.candidates:
            st.info("No candidates met the similarity threshold.")
        for candidate in review.candidates:
            item = candidate.issue
            st.text(f"{item.repository} #{item.number} · {item.title}")
            st.text(f"Cosine similarity: {candidate.similarity:.3f}")
            st.link_button(
                f"Open {item.repository} #{item.number} on GitHub", item.html_url
            )

    with draft:
        st.subheader("Reply draft")
        with st.form("review_form"):
            reply = st.text_area(
                "Reply text",
                value=review.draft.split("\n\n", 1)[-1],
                height=100,
                key="final_reply",
            )
            decision = st.radio(
                "Decision",
                ("Approve", "Edit", "Reject"),
                index=None,
                horizontal=True,
                key="decision",
            )
            note = st.text_area("Optional note", height=75, key="review_note")
            submitted = st.form_submit_button("Save review", type="primary")
        if submitted:
            if decision is None:
                st.error("Choose Approve, Edit or Reject before saving.")
                return
            try:
                receipt = service.save_review(
                    review,
                    decision.lower(),
                    "" if decision == "Reject" else reply,
                    note,
                )
            except triage.ServiceError as error:
                st.error(str(error))
            else:
                st.success(f"Review #{receipt.review_id} saved locally.")


def _render_analytics(service: triage.IssuePilotService) -> None:
    imported = st.session_state.get("imported")
    st.subheader("Local review analytics")
    count, reviews, approvals, edits, rejections, rate = st.columns(6)
    count.metric("Imported issues", len(imported.issues) if imported is not None else 0)
    metrics = None
    try:
        metrics = service.analytics().metrics
    except triage.ServiceError as error:
        st.error(str(error))
    else:
        reviews.metric("Total reviews", metrics["total"])
        approvals.metric("Approvals", metrics["approve_count"])
        edits.metric("Edits", metrics["edit_count"])
        rejections.metric("Rejections", metrics["reject_count"])
        rate.metric("Acceptance rate", f"{metrics['acceptance_rate']:.1%}")
    st.subheader("V2 model evaluation")
    model_metrics = triage.read_model_metrics(_ROOT / triage.V2_REPORT_PATH)
    if model_metrics is None:
        st.info(
            "Model metrics unavailable. The generated v2 report is missing or unreadable."
        )
    else:
        random, cross_repo = st.columns(2)
        for panel, label, scores in (
            (random, "Random holdout (raw text)", model_metrics.random_holdout),
            (
                cross_repo,
                "Pooled cross-repository holdout",
                model_metrics.cross_repository,
            ),
        ):
            with panel:
                st.markdown(f"**{label}**")
                accuracy, macro_f1 = st.columns(2)
                accuracy.metric("Accuracy", f"{scores.accuracy:.3f}")
                macro_f1.metric("Macro-F1", f"{scores.macro_f1:.3f}")

    decisions, categories, confidence = st.columns(3)
    if metrics is not None:
        decisions.markdown("**Review decision distribution**")
        decisions.bar_chart(
            pd.Series(
                {
                    "Approve": metrics["approve_count"],
                    "Edit": metrics["edit_count"],
                    "Reject": metrics["reject_count"],
                },
                name="Reviews",
            ),
            height=165,
        )
    predictions = list(st.session_state.get("predictions", {}).values())
    if predictions:
        categories.markdown("**Predicted category distribution**")
        categories.bar_chart(
            pd.Series(
                Counter(prediction.category for prediction in predictions),
                name="Issues",
            ),
            height=165,
        )
        confidence.markdown("**Prediction confidence distribution**")
        bins = pd.cut(
            [prediction.confidence for prediction in predictions],
            bins=[0, 0.2, 0.4, 0.6, 0.8, 1],
            labels=["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"],
            include_lowest=True,
        )
        confidence.bar_chart(bins.value_counts().rename("Issues"), height=165)


def main() -> None:
    st.set_page_config(page_title="IssuePilot", layout="wide")
    st.title("IssuePilot")
    st.subheader("Human-in-the-Loop AI Issue Triage")
    st.info("Independent portfolio project")

    service = triage.IssuePilotService(
        fetch_issues,
        _predict,
        _CachedEmbedder(),
        triage.SQLiteReviews(_ROOT / triage.REVIEW_DB_PATH),
    )
    import_tab, review_tab, analytics_tab = st.tabs(["Import", "Review", "Analytics"])
    with import_tab:
        _render_import(service)
    with review_tab:
        _render_review(service)
    with analytics_tab:
        _render_analytics(service)


if __name__ == "__main__":
    main()
