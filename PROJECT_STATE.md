# IssuePilot Project State

## Completed milestone

Milestone 1 — Repository foundation

## Status

The Python 3.11 project installs in editable mode. The Streamlit placeholder renders the title, subtitle, and independent-project status. Settings read the optional `GITHUB_TOKEN` from the process environment and exclude it from the settings representation.

## Files changed

- Created `pyproject.toml`, `.env.example`, `app.py`, `src/issuepilot/__init__.py`, `src/issuepilot/config.py`, `tests/test_config.py`, and `tests/test_app_copy.py`.
- Updated `.gitignore`, `README.md`, and `PROJECT_STATE.md`.
- The first commit also includes the existing repository scaffold.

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

No dataset or model measurements are available at this milestone.

## Commands verified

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

- GitHub repositories use inconsistent labels; the training-data script must retain only unambiguous mappings.
- Unauthenticated GitHub API requests are rate limited; `GITHUB_TOKEN` must remain optional and secret.
- MiniLM increases installation and memory requirements; loading must be lazy.
- Model performance is unknown until real data is fetched and evaluated.

## Next milestone

Milestone 2 — GitHub ingestion and labelled dataset.
