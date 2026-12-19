# IssuePilot Project State

## Completed milestone

Milestone 2 — GitHub ingestion and labelled dataset

## Status

The GitHub client validates repository slugs, verifies public visibility, fetches bounded pages, excludes pull requests, and reports typed failures. The CLI takes source repositories as arguments and writes a single JSON dataset with source metadata and unambiguous labels. The Streamlit placeholder remains at Milestone 1.

## Files changed

- Created `src/issuepilot/domain.py`, `src/issuepilot/labels.py`, `src/issuepilot/github_client.py`, and `scripts/fetch_training_data.py`.
- Created `tests/conftest.py`, `tests/test_labels.py`, `tests/test_github_client.py`, and `tests/test_fetch_training_data.py`.
- Updated `README.md` and `PROJECT_STATE.md`.

## Confirmed decisions

- Independent portfolio project.
- Python 3.11 and Streamlit.
- Local SQLite review storage.
- TF-IDF plus Logistic Regression for four-class issue categorisation.
- MiniLM embeddings for duplicate candidates.
- Deterministic reply templates.
- No paid LLM API in the MVP.
- Human approval is required for every output.

## Measured results

Verification used mocked GitHub responses. No live dataset was downloaded, and there are no dataset or model measurements to report.

## Commands verified

### Milestone 2

- `python -m pytest tests/test_labels.py -v` reported 10 expected failures before label mapping existed and 10 passes after implementation.
- `python -m pytest tests/test_github_client.py -v --tb=short` reported 36 expected failures before the client existed. `python -m pytest tests/test_github_client.py -v` then reported 36 passes.
- `python -m pytest tests/test_fetch_training_data.py -v --tb=short` reported three expected failures before the CLI existed. `python -m pytest tests/test_fetch_training_data.py -v` then reported three passes.
- `python -m pytest tests/test_github_client.py -k author_redaction -v` reproduced a target-label collision with an author login and passed after the fix.
- `python -m pytest tests/test_labels.py tests/test_github_client.py tests/test_fetch_training_data.py -v` reported `50 passed`.
- `python -m pytest` reported `54 passed` on Python 3.11.16.
- `python -m ruff check .` reported `All checks passed!` after fixes for temporary-file handling and session variable naming.
- `python scripts/fetch_training_data.py --help` printed CLI usage and exited successfully.
- `git check-ignore data/generated/training_issues.json` confirmed the generated dataset path is ignored.

### Milestone 1

- `uv python install 3.11` installed CPython 3.11.16. `py -3.11 -m venv .venv` could not locate that interpreter. `uv venv --seed --python 3.11 .venv`, `.\.venv\Scripts\Activate.ps1`, and `python --version` verified the Python 3.11 environment.
- `python -m pip install pytest streamlit` installed the tools for the initial test runs. An early test invocation found pytest still installing. Once pytest was available, `python -m pytest tests/test_config.py -v` produced three expected failures because the package did not exist. After `uv pip install --no-deps -e .`, all three passed.
- `python -m pytest tests/test_app_copy.py -v` failed as expected before `app.py` existed and passed after the placeholder was created.
- `uv pip install --link-mode copy -e '.[dev]'` installed the project with its runtime and development dependencies.
- `uv pip check` confirmed that all installed packages are compatible.
- `python -m pytest` reported `4 passed` on Python 3.11.16.
- `python -m ruff check .` reported `All checks passed!`.
- `python -m streamlit run app.py` started the local app in headless mode. The health endpoint returned `200 OK`, and the rendering test checked all three required strings.
- `git check-ignore` verified the local environment, SQLite sidecars, generated datasets, reports, trained models, and editable-install metadata rules.
- `git diff --cached --check` passed for the milestone files after removing pre-existing trailing blank lines from the edited Markdown and ignore files.

## Open risks

- Public issues and their labels can change between runs. The metadata records when each dataset was fetched.
- Free-text redaction covers identifiable author logins, GitHub mentions and profile links, email patterns, common GitHub token formats, and the configured token. Unmarked identifiers in public text can escape pattern-based redaction. Source repository slugs include the owner for traceability.
- GitHub rate limits can interrupt retrieval, and class coverage depends on the selected repositories.
- Model performance is unknown until real data is fetched and evaluated.

## Next milestone

Milestone 3 — Category model and evaluation.
