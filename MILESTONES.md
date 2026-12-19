# IssuePilot MVP Milestones

Each milestone must finish with passing tests, an updated `PROJECT_STATE.md`, and one Git commit. Codex should stop after the milestone acceptance criteria pass.

## Milestone 1 — Repository foundation

**Deliverable:** Installable Python project with a Streamlit placeholder and working test suite.

**Acceptance criteria:**

- Python 3.11 virtual environment instructions exist.
- `pyproject.toml` defines runtime and development dependencies.
- `src/issuepilot/` is importable.
- `app.py` renders the project title and independent-project status.
- `python -m pytest` passes.
- `python -m ruff check .` passes.

## Milestone 2 — GitHub ingestion and labelled dataset

**Deliverable:** Tested GitHub client, label mapping, and reproducible dataset-fetch script.

**Acceptance criteria:**

- Valid `owner/repository` inputs are accepted and invalid values are rejected.
- Pagination works with a configurable page limit.
- Pull requests are excluded.
- API failures return typed, user-readable errors.
- Only unambiguous target-labelled issues enter the training dataset.
- Dataset metadata records repository sources and retrieval time.
- Tests use mocked HTTP responses and require no network.

## Milestone 3 — Category model and evaluation

**Deliverable:** Reproducible classifier-training pipeline and real evaluation report.

**Acceptance criteria:**

- Title and body are combined deterministically.
- The split is stratified 80/20 with `random_state=42`.
- Majority baseline and Logistic Regression metrics are both reported.
- Accuracy, macro-F1, per-class metrics, and confusion matrix are saved.
- The trained pipeline is saved outside Git tracking.
- No performance number is copied into documentation automatically unless read from the generated report.

## Milestone 4 — Duplicate retrieval and reply drafts

**Deliverable:** Tested duplicate-candidate retrieval and deterministic reply templates.

**Acceptance criteria:**

- MiniLM loading is lazy and cached.
- Tests inject a fake embedder and do not download a model.
- The selected issue cannot match itself.
- Results are sorted by descending similarity and limited to three.
- Reply drafts cover all four categories and are visibly marked as drafts.

## Milestone 5 — Human review and persistence

**Deliverable:** SQLite-backed review workflow.

**Acceptance criteria:**

- The schema stores prediction, confidence, decision, final reply, note, repository, issue number, and timestamp.
- Only `approve`, `edit`, and `reject` are accepted.
- Editing requires non-empty final text.
- Tests use a temporary database.
- Review metrics are calculated from stored decisions.

## Milestone 6 — Streamlit integration and release evidence

**Deliverable:** Complete local MVP, documentation, screenshots, and measured CV evidence.

**Acceptance criteria:**

- Import, Review, and Analytics views complete the primary user flow.
- Invalid inputs and expected API errors are displayed without stack traces.
- Model metrics appear only when generated report files exist.
- `python -m pytest` and `python -m ruff check .` pass from a clean checkout.
- README commands have been executed exactly as written.
- A screenshot and demonstration checklist are saved under `docs/evidence/`.
- `PROJECT_STATE.md` contains the exact measured dataset and model results.

