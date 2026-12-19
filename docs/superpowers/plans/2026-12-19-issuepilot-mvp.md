# IssuePilot MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local human-in-the-loop application that imports public GitHub issues, predicts a triage category, retrieves possible duplicates, drafts a deterministic reply, and persists the reviewer's decision.

**Architecture:** A single Python application separates GitHub ingestion, machine-learning services, duplicate retrieval, reply drafting, and SQLite persistence into focused modules under `src/issuepilot`. Streamlit provides the three-view interface and calls the same tested service functions used by scripts. Generated data, model artifacts, reports, secrets, and databases remain outside Git tracking.

**Tech Stack:** Python 3.11, Streamlit, pandas, requests, scikit-learn, sentence-transformers, SQLite, joblib, pytest, Ruff

**Spec:** `PRODUCT.md`

## Global Constraints

- Implement milestones in the order defined by `MILESTONES.md`.
- Use only the stack named above; do not add React, FastAPI, PostgreSQL, authentication, payments, queues, multi-agent orchestration, or a paid LLM API.
- Do not post comments, modify labels, or close issues through GitHub.
- Use public issue title/body/labels only and omit author identity and comments.
- Treat predictions, duplicate matches, and replies as recommendations that require human review.
- Never invent metrics, dataset sizes, latency, users, completion, or external affiliation.
- Tests must not require network access or download an embedding model.

## Review Focus

- GitHub returns pull requests through the Issues endpoint: ingestion must exclude any item containing `pull_request`; Task 2 tests this.
- One issue can have several conflicting labels: label mapping must exclude rows mapping to more than one target category; Task 2 tests this.
- Empty titles/bodies can reach the model: text preparation must create deterministic non-null text and prediction must fail clearly for fully empty input; Task 3 tests this.
- Similarity retrieval can return the source issue itself: duplicate search must exclude matching repository and issue number; Task 4 tests this.
- An edited review can contain an empty final reply: persistence must reject empty edited text; Task 5 tests this.

---

### Task 1: Repository foundation

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Modify: `.gitignore`
- Create: `src/issuepilot/__init__.py`
- Create: `src/issuepilot/config.py`
- Create: `app.py`
- Create: `tests/test_config.py`
- Create: `tests/test_app_copy.py`
- Modify: `README.md`
- Modify: `PROJECT_STATE.md`

**Interfaces:**
- Produces: `Settings(github_token: str | None)` and `load_settings() -> Settings`
- Produces: importable `issuepilot` package and Streamlit entry point `app.py`

- [ ] **Step 1: Write failing settings tests**

  Test `load_settings()` with `GITHUB_TOKEN` absent and present. Assert the default is `None`, the supplied value is preserved, and no secret is printed.

- [ ] **Step 2: Run the focused tests and verify failure**

  Run: `python -m pytest tests/test_config.py -v`

  Expected: FAIL because `issuepilot.config` does not exist.

- [ ] **Step 3: Implement the project and settings foundation**

  Create the `src` package, `Settings` frozen dataclass, `load_settings()`, Python 3.11 metadata, and minimal dependencies. Keep token loading local to the settings function.

- [ ] **Step 4: Write and satisfy visible-copy tests**

  Assert `app.py` contains the exact product title, subtitle, and independent-project status specified in `CODEX_PROMPT_01.md`.

- [ ] **Step 5: Verify the foundation**

  Run: `python -m pytest`

  Run: `python -m ruff check .`

  Expected: both commands pass.

- [ ] **Step 6: Verify documented setup and commit**

  Execute every setup/run command added to `README.md`, update `PROJECT_STATE.md`, then commit:

  ```bash
  git add .
  git commit -m "build IssuePilot project foundation"
  ```

### Task 2: GitHub ingestion and training dataset

**Files:**
- Create: `src/issuepilot/domain.py`
- Create: `src/issuepilot/labels.py`
- Create: `src/issuepilot/github_client.py`
- Create: `scripts/fetch_training_data.py`
- Create: `tests/test_labels.py`
- Create: `tests/test_github_client.py`
- Create: `tests/test_fetch_training_data.py`
- Modify: `PROJECT_STATE.md`

**Interfaces:**
- Produces: `GitHubIssue(number: int, repository: str, title: str, body: str, labels: tuple[str, ...], state: str, html_url: str)`
- Produces: `validate_repository(value: str) -> str`
- Produces: `fetch_issues(repository: str, token: str | None, state: str = "all", max_pages: int = 5) -> list[GitHubIssue]`
- Produces: `map_target_category(labels: tuple[str, ...]) -> str | None`

- [ ] **Step 1: Write failing label-mapping tests**

  Assert recognised bug, feature/enhancement, question/help, and documentation/docs labels map correctly; unknown, empty, and conflicting target labels return `None`.

- [ ] **Step 2: Implement label mapping and domain type**

  Use normalised case-insensitive label matching and return only the four target strings pinned in `PRODUCT.md`.

- [ ] **Step 3: Write failing GitHub-client tests**

  Mock paginated responses and assert repository validation, pagination limit, pull-request exclusion, retained fields, timeout handling, 403 rate-limit errors, 404 errors, and malformed JSON behavior.

- [ ] **Step 4: Implement the GitHub client**

  Use an injectable `requests.Session`, explicit timeouts, GitHub API headers, and typed project exceptions with user-readable messages.

- [ ] **Step 5: Write and implement dataset-script tests**

  Assert only unambiguous mapped issues are emitted and metadata includes repository sources, retrieval time, raw issue count, and retained issue count without author identity.

- [ ] **Step 6: Verify and commit**

  Run: `python -m pytest tests/test_labels.py tests/test_github_client.py tests/test_fetch_training_data.py -v`

  Run: `python -m pytest && python -m ruff check .`

  Commit: `git commit -am "add reproducible GitHub issue ingestion"` after staging new files.

### Task 3: Category model and evaluation

**Files:**
- Create: `src/issuepilot/classifier.py`
- Create: `scripts/train_model.py`
- Create: `tests/test_classifier.py`
- Modify: `PROJECT_STATE.md`

**Interfaces:**
- Consumes: labelled issue rows created by Task 2
- Produces: `Prediction(category: str, confidence: float, probabilities: dict[str, float])`
- Produces: `prepare_text(title: str | None, body: str | None) -> str`
- Produces: `build_pipeline() -> sklearn.pipeline.Pipeline`
- Produces: `predict_issue(pipeline, title: str | None, body: str | None) -> Prediction`
- Produces: model artifact `models/category_pipeline.joblib` and reports under `reports/`

- [ ] **Step 1: Write failing text and pipeline tests**

  Assert deterministic title/body joining, null handling, rejection of fully empty input, pinned TF-IDF/Logistic Regression parameters, sorted probability keys, and confidence within `[0, 1]`.

- [ ] **Step 2: Implement classifier interfaces**

  Use the exact model design in `PRODUCT.md` and keep file I/O outside the pure prediction functions.

- [ ] **Step 3: Write a failing reproducibility test for the training script**

  On a small fixture, assert stratified 80/20 splitting with `random_state=42`, a majority baseline, accuracy, macro-F1, per-class metrics, confusion-matrix output, and traceable train/test counts.

- [ ] **Step 4: Implement training and evaluation**

  Write JSON and CSV reports using measured values. Fail with a clear message when a class lacks enough samples for a stratified split.

- [ ] **Step 5: Run the real training workflow**

  Fetch documented public data, train the model, inspect class counts, and record exact results in `PROJECT_STATE.md`. Do not add a success threshold that could hide an honest weak result.

- [ ] **Step 6: Verify and commit**

  Run: `python -m pytest tests/test_classifier.py -v`

  Run: `python -m pytest && python -m ruff check .`

  Commit: `git commit -am "train and evaluate issue category model"` after staging new files.

### Task 4: Duplicate candidates and reply drafts

**Files:**
- Create: `src/issuepilot/duplicates.py`
- Create: `src/issuepilot/replies.py`
- Create: `tests/test_duplicates.py`
- Create: `tests/test_replies.py`
- Modify: `PROJECT_STATE.md`

**Interfaces:**
- Consumes: `GitHubIssue` from Task 2
- Produces: `DuplicateCandidate(issue: GitHubIssue, similarity: float)`
- Produces: `Embedder.encode(texts: list[str]) -> numpy.ndarray` protocol
- Produces: `find_duplicates(selected: GitHubIssue, corpus: list[GitHubIssue], embedder: Embedder, top_k: int = 3, threshold: float = 0.55) -> list[DuplicateCandidate]`
- Produces: `draft_reply(category: str, issue: GitHubIssue) -> str`

- [ ] **Step 1: Write failing duplicate-ranking tests**

  Inject a fake embedder and assert self-exclusion, descending order, threshold filtering, top-three limit, empty corpus, and deterministic ties.

- [ ] **Step 2: Implement duplicate retrieval**

  Keep MiniLM behind a lazy cached adapter and pure ranking logic behind the injected protocol.

- [ ] **Step 3: Write failing reply-template tests**

  Assert every category returns non-empty text containing a visible draft marker and category-appropriate next step; reject unknown categories.

- [ ] **Step 4: Implement deterministic templates**

  Keep templates concise and avoid claiming that a prediction or duplicate match is confirmed.

- [ ] **Step 5: Verify and commit**

  Run: `python -m pytest tests/test_duplicates.py tests/test_replies.py -v`

  Run: `python -m pytest && python -m ruff check .`

  Commit: `git commit -am "add duplicate candidates and reply drafts"` after staging new files.

### Task 5: Human review persistence

**Files:**
- Create: `src/issuepilot/storage.py`
- Create: `tests/test_storage.py`
- Modify: `PROJECT_STATE.md`

**Interfaces:**
- Produces: `ReviewRecord(repository: str, issue_number: int, predicted_category: str, confidence: float, decision: str, final_reply: str, note: str | None, created_at: datetime)`
- Produces: `initialise_database(path: Path) -> None`
- Produces: `save_review(path: Path, record: ReviewRecord) -> int`
- Produces: `list_reviews(path: Path) -> list[ReviewRecord]`
- Produces: `review_metrics(records: list[ReviewRecord]) -> dict[str, float | int]`

- [ ] **Step 1: Write failing schema and validation tests**

  Use a temporary database. Assert round-trip persistence, allowed decisions, confidence bounds, empty edited-reply rejection, optional notes, and UTC timestamps.

- [ ] **Step 2: Implement SQLite persistence**

  Use parameterised queries and initialise the schema idempotently.

- [ ] **Step 3: Write and implement review-metric tests**

  Assert total count, approve/edit/reject counts, and acceptance rate where accepted means approve or edit; define zero records as a zero rate.

- [ ] **Step 4: Verify and commit**

  Run: `python -m pytest tests/test_storage.py -v`

  Run: `python -m pytest && python -m ruff check .`

  Commit: `git commit -am "persist human issue reviews"` after staging new files.

### Task 6: Streamlit integration and release evidence

**Files:**
- Create: `src/issuepilot/service.py`
- Modify: `app.py`
- Create: `tests/test_service.py`
- Modify: `README.md`
- Modify: `PROJECT_STATE.md`
- Create: `docs/evidence/DEMO_CHECKLIST.md`

**Interfaces:**
- Consumes: Tasks 2–5 public interfaces
- Produces: one local Streamlit application with Import, Review, and Analytics views
- Produces: release evidence with exact measured values and reproducible commands

- [ ] **Step 1: Write failing orchestration tests**

  With fake GitHub, model, embedder, and database dependencies, assert the service imports issues, prepares one review payload, and persists a reviewer decision without network or model downloads.

- [ ] **Step 2: Implement the orchestration service**

  Keep Streamlit calls out of service functions so the workflow remains testable.

- [ ] **Step 3: Implement the three Streamlit views**

  Add explicit loading, empty, validation, API-error, missing-model, and successful-review states. Do not show stack traces for expected failures.

- [ ] **Step 4: Perform the primary-flow demonstration**

  At a 1366×768 viewport, import a public repository, select an issue, inspect the prediction and candidates, edit a draft, persist the review, and view updated analytics. Record observations in `docs/evidence/DEMO_CHECKLIST.md`.

- [ ] **Step 5: Verify documentation and evidence**

  Run every README command from a clean environment. Add only measured dataset/model values from generated artifacts to `PROJECT_STATE.md` and the CV evidence section.

- [ ] **Step 6: Run final checks and commit**

  Run: `python -m pytest`

  Run: `python -m ruff check .`

  Expected: both pass.

  Commit: `git commit -am "complete IssuePilot MVP"` after staging new files and evidence.

