# IssuePilot Project State

## Completed milestone

Milestone 3 — Category model and evaluation

## Status

The category classifier exposes deterministic text preparation, a TF-IDF and Logistic Regression pipeline, and category probabilities. The training CLI fits a majority baseline and the category pipeline on a stratified training set, then evaluates both on the same held-out set. It saves the fitted pipeline and measured reports to ignored local paths.

## Files changed

- Created `src/issuepilot/classifier.py`, `scripts/train_model.py`, `tests/test_classifier.py`, and `docs/DATA_CARD.md`.
- Updated `scripts/fetch_training_data.py`, `src/issuepilot/github_client.py`, `src/issuepilot/labels.py`, and `tests/test_fetch_training_data.py` for collection diagnostics and supplemental label queries.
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

The final dataset was retrieved at `2026-12-19T21:37:59.347695+00:00`. Counts exclude pull requests and count each issue once per repository.

| Repository | Raw issues | Retained | Missing label | Conflicting labels |
| --- | ---: | ---: | ---: | ---: |
| `microsoft/vscode` | 195 | 27 | 168 | 0 |
| `streamlit/streamlit` | 37 | 0 | 37 | 0 |
| `pandas-dev/pandas` | 186 | 162 | 23 | 1 |
| `scikit-learn/scikit-learn` | 199 | 145 | 52 | 2 |
| **Total** | **617** | **334** | **280** | **3** |

| Category | All rows | Train | Test |
| --- | ---: | ---: | ---: |
| `bug` | 130 | 104 | 26 |
| `documentation` | 25 | 20 | 5 |
| `feature` | 81 | 65 | 16 |
| `question` | 98 | 78 | 20 |
| **Total** | **334** | **267** | **67** |

| Held-out method | Accuracy | Macro-F1 |
| --- | ---: | ---: |
| Majority class (`bug`) | 0.3880597014925373 | 0.13978494623655913 |
| TF-IDF and Logistic Regression | 0.9253731343283582 | 0.923611111111111 |

The split used a 0.2 test fraction and random state 42 with scikit-learn 1.9.1. The measured JSON report is `reports/category_evaluation.json`, with the per-class CSV at `reports/category_per_class.csv` and the fitted pipeline at `models/category_pipeline.joblib`. The initial snapshot is saved locally as `data/generated/initial_five_page_issues.json`. The final training input is `data/generated/training_issues.json`.

## Post-Milestone-3 robustness audit

Added `scripts/audit_category_model.py` and `tests/test_category_audit.py`. The command reconstructed the original split and reproduced its confusion matrix and scores with the saved model. The dataset, model, and original reports were byte-for-byte unchanged after the audit. The separate JSON diagnostic report is `reports/category_robustness_audit.json`.

| Source repository | Bug | Documentation | Feature | Question |
| --- | ---: | ---: | ---: | ---: |
| `microsoft/vscode` | 27 | 0 | 0 | 0 |
| `streamlit/streamlit` | 0 | 0 | 0 | 0 |
| `pandas-dev/pandas` | 60 | 21 | 81 | 0 |
| `scikit-learn/scikit-learn` | 43 | 4 | 0 | 98 |
| **Total** | **130** | **25** | **81** | **98** |

Hashing titles and bodies after existing text preparation found zero exact-duplicate groups and zero duplicate rows. Zero groups or rows crossed the original split, and zero held-out rows had exact text in training. The audit kept all rows.

The slug-only confounding diagnostic predicts each repository's most frequent training category. It scored **0.626866 accuracy and 0.464247 macro-F1** on the unchanged 67-row test split. Its sole purpose is to measure the category signal available from repository identity.

| Repository held out | Train | Test | Test classes | Missing training classes | Accuracy | Macro-F1 |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| `microsoft/vscode` | 307 | 27 | Bug | None | 0.037037 | 0.017857 |
| `streamlit/streamlit` | 334 | 0 | None | None | — | — |
| `pandas-dev/pandas` | 172 | 162 | Bug, documentation, feature | Feature | 0.179012 | 0.161341 |
| `scikit-learn/scikit-learn` | 189 | 145 | Bug, documentation, question | Question | 0.158621 | 0.135294 |
| **Pooled evaluable folds** | | **334** | All four | | **0.158683** | **0.140014** |

Streamlit had no retained test rows. The pooled predictions cover 130 bug, 25 documentation, 81 feature, and 98 question rows. Macro-F1 averages all four classes with zero for undefined class scores. The original random-split scores describe performance with repositories shared across train and test. The repository-held-out scores describe transfer across this dataset's repositories with their observed class coverage.

| Target category | “bug report” | “feature request” | “documentation” | “usage question” | Any marker |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bug | 0 | 0 | 6 | 0 | 6 |
| Documentation | 1 | 0 | 25 | 0 | 25 |
| Feature | 0 | 2 | 5 | 0 | 7 |
| Question | 0 | 2 | 5 | 13 | 20 |

These are case-insensitive whole-phrase counts, with one count per row per phrase. No rows were removed or modified based on marker matches.

## Commands verified

### Robustness audit

- `python -m pytest tests/test_category_audit.py -q --tb=short` reported seven expected failures before the audit existed. `python -m pytest tests/test_category_audit.py -v` then reported `7 passed` on local fixtures.
- `python scripts/audit_category_model.py` saved the diagnostics. `Get-FileHash` before and after the command confirmed the original dataset, pipeline, JSON evaluation, and per-class CSV had identical hashes.
- `python -m pytest` reported `72 passed`. `python -m ruff check .` reported `All checks passed!`.
- `git check-ignore reports/category_robustness_audit.json` confirmed the audit report is ignored. `git ls-files -- data/generated models reports` returned no tracked files.

### Milestone 3

- `python -m pytest tests/test_classifier.py tests/test_fetch_training_data.py -v --tb=short` produced the expected initial failures for the missing classifier and collection diagnostics. After implementation, `python -m pytest tests/test_classifier.py tests/test_fetch_training_data.py -v` passed all 11 then-current tests.
- `python -m pytest tests/test_classifier.py -k training_cli -v --tb=short` failed before the training script existed. `python -m pytest tests/test_classifier.py -k training_cli -v` then passed both CLI tests. The supplemental fetch test also failed before the CLI option existed and passed afterwards.
- `python scripts/fetch_training_data.py microsoft/vscode streamlit/streamlit pandas-dev/pandas scikit-learn/scikit-learn --max-pages 5` fetched 436 raw issues and retained 156. There were 130 bug, 25 documentation, one feature, and zero question rows. The fetch excluded 280 issues with no recognised target label and zero with conflicting labels.
- Inspected public label catalogs and aggregate counts from the GitHub issue endpoint before making the adjustment. The existing `Enhancement` and `Question` mappings matched the pandas and scikit-learn source labels, respectively. Their targeted pages had enough unambiguous matches to address the shortages while leaving the mapping unchanged.
- `python scripts/fetch_training_data.py microsoft/vscode streamlit/streamlit pandas-dev/pandas scikit-learn/scikit-learn --max-pages 5 --label-sample pandas-dev/pandas Enhancement 2 --label-sample scikit-learn/scikit-learn Question 1` fetched the final snapshot. Its exclusion and class counts were inspected before training.
- `python scripts/train_model.py` completed successfully. A second run on the same dataset produced identical evaluation JSON.
- `python -m pytest tests/test_classifier.py -v` reported `10 passed`.
- `python -m pytest` reported `65 passed` on Python 3.11.16.
- `python -m ruff check .` reported `All checks passed!`.
- `git check-ignore data/generated/initial_five_page_issues.json data/generated/training_issues.json models/category_pipeline.joblib reports/category_evaluation.json reports/category_per_class.csv` confirmed all artefacts are ignored. `git ls-files -- data/generated models reports` returned no tracked files.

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
- GitHub rate limits can interrupt retrieval, and the sample reflects repository-specific labelling practices. Streamlit contributed zero retained rows.
- All feature rows came from pandas and all question rows came from scikit-learn. Leaving out either source removes its associated class from training. The random hold-out contains five documentation rows, and the repository-held-out audit does not establish performance beyond these sources.

## Next milestone

Milestone 4 — Duplicate retrieval and reply drafts.
