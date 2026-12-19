# IssuePilot

IssuePilot is a planned human-in-the-loop application for GitHub issue triage. It will import public issues, predict one of four categories, retrieve possible duplicates, draft a deterministic response, and require a reviewer to approve, edit, or reject the recommendation.

## Status

Milestone 2 is complete. The dataset command imports and labels public GitHub issues. The Streamlit app displays the project title and development status.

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

Run the command from the repository root with one or more public repository slugs. Replace the example slugs with your sources. `--max-pages` limits requests to that many issue pages per repository and defaults to five. The script reads `GITHUB_TOKEN` from the process environment when set.

```powershell
python scripts/fetch_training_data.py --help
python scripts/fetch_training_data.py owner/repository another-owner/another-repository --max-pages 2
```

The command writes `data/generated/training_issues.json`, which Git ignores. The metadata records the source repositories, UTC retrieval time, page limit, issue count before label filtering, and retained count. Each row has a repository slug, issue number, title, body, and category. GitHub returns pull requests alongside issues, so the importer skips those entries before counting issues. [GitHub REST API for repository issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues)

## Verify and run

```powershell
python -m pytest
python -m ruff check .
python -m streamlit run app.py
```

Open `http://localhost:8501` to view the app.

Milestone 2 verification on Python 3.11.16 produced 50 passing focused tests, 54 passing tests overall, and a clean Ruff check. The CLI help command ran successfully. The tests mock GitHub responses and write fixture data to temporary directories.

```powershell
python -m pytest tests/test_labels.py tests/test_github_client.py tests/test_fetch_training_data.py -v
```
