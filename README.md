# IssuePilot

IssuePilot is a planned human-in-the-loop application for GitHub issue triage. It will import public issues, predict one of four categories, retrieve possible duplicates, draft a deterministic response, and require a reviewer to approve, edit, or reject the recommendation.

## Status

The local Streamlit app imports public issues, prepares one issue at a time for review, and shows analytics for saved decisions.

IssuePilot is an independent portfolio project inspired by publicly documented customer-communication and rapid product-building themes from BUILDARENA 2026. This repository does not claim participation in or affiliation with BUILDARENA, Lovable, Sinch, Nordea, or another partner organisation.

## Planned stack

- Python 3.11
- Streamlit
- SQLite
- scikit-learn
- sentence-transformers
- pytest
- Ruff

## Development documents

- `PRODUCT.md` — product scope and evidence boundaries
- `MILESTONES.md` — six testable development milestones
- `AGENTS.md` — durable instructions for Codex
- `PROJECT_STATE.md` — current progress and measured results
- `docs/DATA_CARD.md` — dataset sources, collection, and limitations
- `CODEX_PROMPT_01.md` — first bounded Codex task
- `docs/superpowers/plans/2026-12-19-issuepilot-mvp.md` — implementation plan

## Setup on Windows

From the repository root in PowerShell with `uv` installed, create and activate a Python 3.11 virtual environment and install the project.

```powershell
uv python install 3.11
uv venv --seed --python 3.11 .venv
.\.venv\Scripts\Activate.ps1
uv pip install --link-mode copy -e '.[dev]'
```

## Historical v1 dataset

Run the commands from the repository root. The first fetch used up to five pages per repository and retained 156 rows, including one feature and zero questions. The second fetch added exact-label queries to cover those two classes. The script reads `GITHUB_TOKEN` from the process environment when set.

```powershell
python scripts/fetch_training_data.py microsoft/vscode streamlit/streamlit pandas-dev/pandas scikit-learn/scikit-learn --max-pages 5
python scripts/fetch_training_data.py microsoft/vscode streamlit/streamlit pandas-dev/pandas scikit-learn/scikit-learn --max-pages 5 --label-sample pandas-dev/pandas Enhancement 2 --label-sample scikit-learn/scikit-learn Question 1
```

The command writes `data/generated/training_issues.json`, which Git ignores. The final fetch found 617 distinct issues and retained 334. It excluded 280 issues with no recognised target label and three with conflicting target labels. Each row has a repository slug, issue number, title, body, and category. GitHub returns pull requests alongside issues, so the importer skips those entries before counting issues. [GitHub REST API for repository issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues)

| Repository | Raw issues | Retained |
| --- | ---: | ---: |
| `microsoft/vscode` | 195 | 27 |
| `streamlit/streamlit` | 37 | 0 |
| `pandas-dev/pandas` | 186 | 162 |
| `scikit-learn/scikit-learn` | 199 | 145 |

## Historical v1 evaluation

```powershell
python scripts/train_model.py
```

The evaluated dataset contained 130 bug, 25 documentation, 81 feature, and 98 question rows. The stratified 80/20 split with seed 42 yielded 267 training rows and 67 held-out rows. The CLI requires at least 20 examples of each category before fitting.

| Held-out method | Accuracy | Macro-F1 |
| --- | ---: | ---: |
| Majority class (`bug`) | 0.388060 | 0.139785 |
| TF-IDF and Logistic Regression | 0.925373 | 0.923611 |

The CLI saves the fitted pipeline to `models/category_pipeline.joblib`, the evaluation and confusion matrix to `reports/category_evaluation.json`, and per-class precision, recall, and F1 to `reports/category_per_class.csv`. Git ignores these outputs. The split shares repositories across train and test. All feature rows came from pandas, all question rows came from scikit-learn, and the test split had five documentation rows. See the [data card](docs/DATA_CARD.md) for collection details and privacy limitations.

## Duplicate candidates and reply drafts

`find_duplicates()` uses the same title-and-body preparation as category prediction. `MiniLMEmbedder` loads `sentence-transformers/all-MiniLM-L6-v2` on first use and caches it for the process. The default returns up to three candidates with cosine similarity of at least `0.55`. It excludes the selected issue by repository and issue number, sorts higher scores first, and breaks ties by repository and issue number. The threshold is configurable, and all results are possible duplicate candidates requiring human confirmation.

`draft_reply()` produces a visibly marked draft for `bug`, `documentation`, `feature`, or `question` using fixed local wording. It asks for reproduction steps and environment details, the affected page or section, the use case and expected outcome, or missing question context, respectively. Unknown categories raise a `ValueError`.

Retrieval encodes the supplied corpus in memory on each call. Blank issue text and zero vectors provide no similarity evidence. The first MiniLM load needs the model files, and the default threshold has yet to be calibrated on labelled duplicate pairs.

A local smoke test loaded the real MiniLM model and produced three 384-dimensional embeddings from an in-memory corpus. Both cosine scores were finite and within the expected range. At the default threshold, the ranker returned the related issue as one candidate. Downloads were stored in the ignored `.cache/issuepilot-hf/` directory.

## Human review history

The storage API uses Python's `sqlite3` module. The `reviews` table stores `id`, `repository`, `issue_number`, `predicted_category`, `confidence`, `decision`, `final_reply`, `note`, and `created_at`. Writes create missing parent directories and initialise the schema idempotently. Each successful save commits an append-only entry and returns its integer ID. Repeated reviews of the same issue stay separate, and reads return them in ID order.

`approve` and `edit` require non-blank reply text. `reject` can keep the reply empty. Blank notes become `NULL`, and timezone-aware timestamps are converted to UTC and stored as ISO-8601 text. The acceptance rate counts approvals and edits and is `0.0` for an empty history.

A temporary-database smoke test saved and listed `approve`, `edit`, and `reject` in order with IDs `1`, `2`, and `3`. It returned `total=3`, one of each decision, `accepted_count=2`, and `acceptance_rate=0.6666666666666666`. The database was deleted afterwards. Reviews and notes are stored as local plaintext, the API reads the full history, and direct access to the SQLite file can bypass the API's append-only behavior.

## Run the Streamlit app locally

Run the following commands in PowerShell from the repository root after installing the project.

```powershell
.\.venv\Scripts\Activate.ps1
$env:HF_HOME = Join-Path (Get-Location) '.cache/issuepilot-hf'
python -m streamlit run app.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
```

Open `http://127.0.0.1:8501`. In **Import**, enter a public `owner/repository` and choose a limit of one to five issue pages. GitHub access is read-only. The app reads an optional `GITHUB_TOKEN` from the process environment and keeps imported issues in the browser session.

In **Review**, select an issue to load the classifier and prepare a reply draft. MiniLM may download model files on first use. Duplicate candidates require human confirmation, and the default cosine threshold of `0.55` is uncalibrated. Edit the draft if needed, choose **Approve**, **Edit**, or **Reject**, and select **Save review** to append an entry to `data/reviews.sqlite3`. This ignored SQLite file contains plaintext replies and notes. Analytics summarises reviewed predictions from the current import and saved decisions from the local database.

The app loads `models/v2/category_pipeline.joblib` when an issue is selected and displays metrics from `reports/v2/category_evaluation.json` when the report exists. Only load a model artifact generated locally by the project. If the dataset is missing, collect v2 from the documented repositories before fitting the model.

```powershell
python -m scripts.inventory_github_labels microsoft/vscode streamlit/streamlit pandas-dev/pandas scikit-learn/scikit-learn
python -m scripts.build_dataset_v2
python -m scripts.evaluate_dataset_v2
```

If the v2 dataset already exists, run only `python -m scripts.evaluate_dataset_v2`. Restart the app after replacing a loaded classifier so it picks up the new artifact.

## Verify

```powershell
python -m pytest tests/test_service.py -v
python -m pytest
python -m ruff check .
```

The integration checks use Streamlit AppTest and fake service dependencies. The focused suite passed 13 tests, the full suite passed 153, and Ruff passed.
