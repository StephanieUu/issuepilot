# IssuePilot Product Specification

## Project identity

**Working title:** IssuePilot — Human-in-the-Loop AI Issue Triage

**Current status:** Independent portfolio project.

**External context:** The product direction is inspired by publicly documented customer-communication and rapid product-building themes from BUILDARENA 2026. Until the creator is accepted to and completes a BUILDARENA event, the repository and CV must not describe IssuePilot as a BUILDARENA, Lovable, Sinch, Nordea, or partner-company project.

## Problem

Software teams receive issue reports with inconsistent labels, duplicated requests, missing context, and uneven prioritisation. Manual triage takes time and makes it harder to respond consistently.

IssuePilot imports public GitHub issues, predicts a triage category, retrieves possible duplicates, drafts a deterministic response, and sends every recommendation through an explicit human review step.

## Target users

- Maintainers of small open-source projects.
- Support or product teams using GitHub Issues as an intake channel.
- Reviewers who need assistance but retain final responsibility for every decision.

## MVP goals

1. Import issues from a public GitHub repository.
2. Train and evaluate a reproducible four-class text classifier.
3. Predict `bug`, `feature`, `question`, or `documentation` with confidence scores.
4. Retrieve up to three semantically similar issues as duplicate candidates.
5. Draft a category-specific reply without calling a paid LLM API.
6. Require the reviewer to approve, edit, or reject every recommendation.
7. Persist review decisions in SQLite.
8. Show measured model and review metrics in a Streamlit interface.

## Non-goals

- Posting comments, changing labels, or closing issues on GitHub.
- User accounts, role-based access, billing, subscriptions, or team administration.
- Multi-agent orchestration.
- Production-scale queues or real-time processing.
- Medical, legal, financial, or safety-critical decisions.
- Claiming affiliation with BUILDARENA or its partners.

## Primary user flow

1. The reviewer enters a public repository in `owner/repository` format.
2. IssuePilot imports issues through the GitHub REST API and excludes pull requests.
3. The reviewer selects an issue.
4. The system shows the predicted category, confidence, and up to three duplicate candidates.
5. The system produces a deterministic reply draft.
6. The reviewer chooses `Approve`, `Edit`, or `Reject` and may add notes.
7. The decision is stored locally and reflected in the analytics view.

## Functional requirements

### FR-1: Repository input

- Accept only `owner/repository` values containing GitHub-valid alphanumeric characters plus `.`, `_`, and `-`.
- Show a clear validation message for invalid input.
- Read an optional token from `GITHUB_TOKEN`; never display or log it.

### FR-2: GitHub ingestion

- Use the GitHub REST API.
- Support pagination and an explicit page limit.
- Exclude entries containing the `pull_request` field.
- Retain only issue number, title, body, labels, state, and public URL.
- Handle 403 rate limits, 404 repositories, timeouts, and malformed responses with user-readable errors.

### FR-3: Training data

- Fetch issues from documented public repositories.
- Map GitHub labels to exactly four target categories.
- Exclude issues with no recognised category or more than one target category.
- Omit author identity and comments from the stored dataset.
- Store repository name and issue number so rows remain traceable.

### FR-4: Category model

- Combine title and body into one text field.
- Use a scikit-learn pipeline with TF-IDF and Logistic Regression.
- Use a stratified 80/20 split with `random_state=42`.
- Report accuracy, macro-F1, per-class precision/recall/F1, and confusion matrix.
- Save the fitted pipeline and measured reports locally.
- Never hard-code or invent performance values.

### FR-5: Duplicate candidates

- Use `sentence-transformers/all-MiniLM-L6-v2` embeddings.
- Exclude the selected issue from its own candidates.
- Return at most three candidates above a configurable similarity threshold.
- Treat each result as a suggestion requiring human confirmation.

### FR-6: Reply drafting

- Use deterministic category-specific templates.
- Include a request for missing reproduction or context details where appropriate.
- Clearly label the output as a draft.
- Do not call an external generative-AI API in the MVP.

### FR-7: Human review

- Require one of `approve`, `edit`, or `reject`.
- Store the original prediction, confidence, final decision, final text, optional note, repository, issue number, and timestamp.
- Never present an unreviewed output as an accepted decision.

### FR-8: Analytics

- Display imported issue counts by predicted category.
- Display prediction-confidence distribution.
- Display review decisions and reviewer acceptance rate.
- Display model metrics only when a real report file exists.

## Model design

### Category classification

- `TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=30000)`
- `LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)`

The majority-class classifier is the required baseline. The report must show both baseline and trained-model metrics.

### Duplicate retrieval

- Encoder: `sentence-transformers/all-MiniLM-L6-v2`
- Similarity: cosine similarity
- Default threshold: `0.55`
- Default maximum candidates: `3`

The threshold is an implementation starting point and must be described as configurable, not universally optimal.

## Data and privacy boundaries

- Use public issue text only.
- Do not store GitHub usernames, email addresses, avatars, or comments.
- Document source repositories and retrieval date in generated dataset metadata.
- Do not redistribute an undocumented dataset snapshot as if it were owned by the project.
- Keep tokens and local databases out of Git.

## User interface

The Streamlit MVP contains three views:

1. **Import:** repository input, import status, error messages, and issue list.
2. **Review:** selected issue, category prediction, confidence, duplicate candidates, draft reply, and review controls.
3. **Analytics:** model metrics, category distribution, decision distribution, and acceptance rate.

The interface must remain usable at a 1366×768 viewport without horizontal scrolling in the primary workflow.

## Acceptance criteria

- `python -m pytest` passes.
- `python -m ruff check .` passes.
- A reviewer can import a public repository, inspect a prediction, review duplicate suggestions, edit a reply, and persist a decision.
- The application handles invalid repositories and API errors without crashing.
- Model metrics are generated from a real held-out test split.
- The README contains reproducible setup, training, testing, and run commands.
- No secret, local database, trained model binary, or fabricated metric is committed.
- The repository describes the project as independent until an actual external affiliation is established.

## Evidence required before adding CV bullets

- Commit hash or release tag for the completed MVP.
- Screenshot or live demo link.
- Number of public issues used after filtering.
- Exact train/test sizes.
- Accuracy and macro-F1 from the saved report.
- Review-workflow demonstration using test or public issue data.
- Clear statement that duplicate results are suggestions and replies require human approval.

