# IssuePilot

IssuePilot is a planned human-in-the-loop application for GitHub issue triage. It will import public issues, predict one of four categories, retrieve possible duplicates, draft a deterministic response, and require a reviewer to approve, edit, or reject the recommendation.

## Status

Milestone 3 is complete. The CLI imports public GitHub issues, trains a category classifier, and evaluates it on a held-out split. The Streamlit app displays the project title and development status.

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

## Fetch a labelled dataset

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

## Train and evaluate

```powershell
python scripts/train_model.py
```

The evaluated dataset contained 130 bug, 25 documentation, 81 feature, and 98 question rows. The stratified 80/20 split with seed 42 yielded 267 training rows and 67 held-out rows. The CLI requires at least 20 examples of each category before fitting.

| Held-out method | Accuracy | Macro-F1 |
| --- | ---: | ---: |
| Majority class (`bug`) | 0.388060 | 0.139785 |
| TF-IDF and Logistic Regression | 0.925373 | 0.923611 |

The CLI saves the fitted pipeline to `models/category_pipeline.joblib`, the evaluation and confusion matrix to `reports/category_evaluation.json`, and per-class precision, recall, and F1 to `reports/category_per_class.csv`. Git ignores these outputs. The split shares repositories across train and test. All feature rows came from pandas, all question rows came from scikit-learn, and the test split had five documentation rows. See the [data card](docs/DATA_CARD.md) for collection details and privacy limitations.

## Verify and run

```powershell
python -m pytest tests/test_classifier.py -v
python -m pytest
python -m ruff check .
python -m streamlit run app.py
```

Open `http://localhost:8501` to view the app.

Milestone 3 verification on Python 3.11.16 produced 10 passing classifier tests, 65 passing tests overall, and a clean Ruff check. Tests mock GitHub responses and write fixture artifacts to temporary directories.
