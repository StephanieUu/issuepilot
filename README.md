# IssuePilot

IssuePilot is a planned human-in-the-loop application for GitHub issue triage. It will import public issues, predict one of four categories, retrieve possible duplicates, draft a deterministic response, and require a reviewer to approve, edit, or reject the recommendation.

## Status

Milestone 1 is complete. The Streamlit app displays the project title and development status.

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

## Verify and run

```powershell
python -m pytest
python -m ruff check .
python -m streamlit run app.py
```

Open `http://localhost:8501` to view the app.
