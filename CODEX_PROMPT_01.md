# Codex Prompt 01 — Implement Milestone 1

Copy everything below into Codex CLI while the working directory is the IssuePilot repository.

---

Read `AGENTS.md`, `PRODUCT.md`, `MILESTONES.md`, `PROJECT_STATE.md`, and `docs/superpowers/plans/2026-12-19-issuepilot-mvp.md` completely before editing files.

Implement **Milestone 1 — Repository foundation** only. Follow Task 1 of the implementation plan using test-driven development.

Required outcome:

1. Create a Python 3.11 project using a `src/issuepilot` package layout.
2. Add `pyproject.toml` with the minimum runtime and development dependencies required by the product specification.
3. Add a minimal `app.py` that renders:
   - `IssuePilot`
   - `Human-in-the-Loop AI Issue Triage`
   - a visible status message stating `Independent portfolio project — MVP in development`.
4. Add a typed settings module that reads `GITHUB_TOKEN` as an optional environment variable without logging it.
5. Add `.env.example` containing an empty `GITHUB_TOKEN=` entry.
6. Add `.gitignore` rules for virtual environments, caches, `.env`, SQLite databases, generated datasets, generated reports, and trained model files.
7. Write tests before implementation for package import, default settings, environment-token loading, and the visible application copy.
8. Run `python -m pytest` and `python -m ruff check .`; fix all failures.
9. Update `PROJECT_STATE.md` with the exact files created, commands run, results, and remaining risks.
10. Update `README.md` with setup and run commands only after executing them successfully.
11. Stop after Milestone 1 acceptance criteria pass. Do not begin GitHub ingestion, model training, duplicate detection, SQLite reviews, or the full interface.

Do not invent metrics, dataset sizes, affiliations, or completion claims. Show a concise summary of changed files and verification output at the end.

