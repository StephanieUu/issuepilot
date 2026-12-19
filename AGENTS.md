# IssuePilot Repository Instructions

## Mission

Build the smallest credible IssuePilot MVP described in `PRODUCT.md`. Follow `MILESTONES.md` in order and implement only the requested milestone during each Codex run.

## Required reading order

1. `PRODUCT.md`
2. `MILESTONES.md`
3. `PROJECT_STATE.md`
4. The active implementation plan under `docs/superpowers/plans/`

## Scope rules

- Use Python 3.11, Streamlit, SQLite, scikit-learn, sentence-transformers, pytest, and Ruff.
- Keep one deployable Python application; do not add React, FastAPI, PostgreSQL, authentication, payment, queues, or multi-agent orchestration.
- Do not call a paid LLM or add an external generative-AI dependency.
- Do not post comments, change labels, or close issues through GitHub.
- Do not expand a milestone with optional features.
- Prefer small modules with one responsibility.

## Accuracy rules

- Never invent dataset sizes, evaluation metrics, latency, user counts, or affiliations.
- Read measured values from generated artifacts before documenting them.
- Describe duplicate matches as candidates, not confirmed duplicates.
- Describe reply text as a draft until a reviewer approves it.
- Describe the repository as an independent project. BUILDARENA and partner names may appear only in the documented inspiration statement unless participation is later verified.

## Development rules

- Use test-driven development for parsing, label mapping, model interfaces, similarity ranking, reply templates, and persistence.
- Run the narrowest relevant test first, then the complete suite before committing.
- Mock GitHub HTTP calls in tests.
- Inject or fake the embedding interface in tests; test runs must not download MiniLM.
- Use typed functions and dataclasses for domain objects.
- Keep secrets, databases, generated datasets, model binaries, and caches out of Git.
- Update `PROJECT_STATE.md` after each milestone with commands run, results, remaining risks, and the next milestone.
- Stop after the active milestone passes its acceptance criteria.

## Standard verification commands

```bash
python -m pytest
python -m ruff check .
python -m streamlit run app.py
```

## Completion standard

A milestone is complete only when its acceptance criteria pass, tests and lint pass, `PROJECT_STATE.md` is current, and the changes are committed with a focused message.

