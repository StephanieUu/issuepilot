# IssuePilot Project State

## Completed milestone

Milestone 6B — Local portfolio MVP and release evidence complete

## Status

The local MVP connects read-only GitHub imports, individual review, and analytics. It retains the imported corpus and current prediction in session state, caches model resources, and appends reviews to local plaintext SQLite after an explicit save. The final demonstration used public issue data. There has been no production deployment or recorded real-user use. The owner approved the public portfolio release.

## Files changed

- Added `.github/workflows/ci.yml` and the demonstration checklist and three screenshots in `docs/evidence/`.
- Updated `app.py`, `README.md`, and `PROJECT_STATE.md` for the final presentation and documentation. Increased the AppTest timeout in `tests/test_app_copy.py` and `tests/test_service.py` for cold startup.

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

### v1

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

## v2 dataset redesign and re-evaluation

The 2026-12-20 inventory recorded 751 VS Code labels, 219 Streamlit labels, 158 pandas labels, and 120 scikit-learn labels. The [source manifest](docs/DATA_SOURCES_V2.json) records the exact mappings for each repository. VS Code contributed bug, feature, and question rows. The three other sources met documentation coverage, so the collection used the original four repositories. The [data card](docs/DATA_CARD.md) records the inventory date, label choices, and sampling details.

The collector used one targeted page per manifest label. It combined labels for repeated issue identities, excluded 37 ambiguous issues from 1,271 distinct issues, capped each cell at 50 by descending issue number, and reduced any cell that would exceed the combined count of the other repositories in its category. Every distribution constraint passed before training.

| Source | Bug | Documentation | Feature | Question | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| `microsoft/vscode` | 50 | 0 | 50 | 50 | 150 |
| `streamlit/streamlit` | 50 | 30 | 50 | 32 | 162 |
| `pandas-dev/pandas` | 50 | 25 | 17 | 50 | 142 |
| `scikit-learn/scikit-learn` | 50 | 5 | 50 | 50 | 155 |
| **Total** | **200** | **60** | **167** | **182** | **609** |

The final snapshot was retrieved at `2026-12-20T00:06:37.647077+00:00`. Prepared-text hashing found zero duplicate groups, duplicate rows, or split crossings. The stratified 80/20 split used 487 train and 122 test rows at seed 42.

| Random-holdout method | Accuracy | Macro-F1 |
| --- | ---: | ---: |
| Raw text | 0.811475 | 0.796815 |
| Marker-masked text | 0.811475 | 0.796815 |
| Repository-only confounding diagnostic | 0.270492 | 0.199262 |

| Repository held out | Train | Test | Accuracy | Macro-F1 |
| --- | ---: | ---: | ---: | ---: |
| `microsoft/vscode` | 459 | 150 | 0.620000 | 0.415854 |
| `streamlit/streamlit` | 447 | 162 | 0.654321 | 0.533770 |
| `pandas-dev/pandas` | 467 | 142 | 0.718310 | 0.685948 |
| `scikit-learn/scikit-learn` | 454 | 155 | 0.716129 | 0.623766 |
| **Pooled evaluable folds** | | **609** | **0.676519** | **0.604946** |

All four repository folds contained every target class in training. VS Code still had zero documentation test rows, and scikit-learn supplied only five. Transfer to repositories outside this sample remains unmeasured. Equal marker-masked and raw scores describe the four audited phrases on this split. The evaluation kept the original text and used the same row indices in both runs.

The original v1 files have matching byte-for-byte copies in `data/generated/v1/`, `models/v1/`, and `reports/v1/`. V2 uses the corresponding `v2/` directories. The label inventory, distribution report, full evaluation, and pipelines are ignored by Git.

## Commands verified

### Milestone 6B

- `python -m pytest tests/test_service.py tests/test_app_copy.py -v` reported `14 passed`, `python -m pytest` reported `153 passed`, and `python -m ruff check .` reported `All checks passed!`.
- Ran the README's uv setup, test and lint, v2 inventory, build, and evaluation commands in an isolated checkout. The 153 tests also passed with external socket connections blocked. The live refresh retained 609 rows across the same four repositories with the same class counts. It fetched a different set of issue records, so its evaluation differed. The measured v2 snapshot, pipeline, and metrics shown here and in the README use the original local artifacts.
- Ran the README's headless Streamlit command. `GET /_stcore/health` returned HTTP `200` with body `ok`. The real browser flow imported 38 issues from one page of `pallets/click`, displayed the feature prediction and one candidate for `#3937`, saved one edited reply, and displayed the updated analytics with both v2 metric sections. Verified no horizontal page overflow at 1366×768 across all three tabs.
- Opened and visually inspected the three final **1366×1120** PNGs under `docs/evidence/`. The isolated demonstration database was verified and deleted. [Demonstration checklist](docs/evidence/DEMO_CHECKLIST.md)
- The tracked-content and reachable-history scan found no likely credentials, non-fixture email addresses in files, machine paths, local account names, or tracked private/generated artifacts. The affiliation text describes the project as independent. The historical Git author and committer emails were subsequently rewritten to the GitHub noreply address. An independent download verified nine rewritten commits on remote `main`, including all three screenshots and the demo checklist. [Private CI run](https://github.com/StephanieUu/issuepilot/actions/runs/50661896963) passed 153 tests and Ruff on Python 3.11.

### Milestone 6A

- `python -m pytest tests/test_service.py -v` reported `13 passed` using fake GitHub, classifier, embedder, and database dependencies. Streamlit AppTest covered import, review, save, analytics, validation, and the missing-model state. The workflow test confirmed that saving an edited draft reuses the prediction and candidate embeddings.
- `python -m pytest` reported `153 passed` on Python 3.11.16. `python -m ruff check .` reported `All checks passed!`.
- Started `python -m streamlit run app.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false` with the existing ignored MiniLM cache and `HF_HUB_OFFLINE=1`. `GET http://127.0.0.1:8501/_stcore/health` returned `HTTP 200` with body `ok`.
- Drove a live local Microsoft Edge session with Playwright at 1366×768. Imported one page from `pallets/click` and received 38 issues. Selected issue `#3937`, saw a v2 prediction and one unconfirmed duplicate candidate, edited the draft, and saved review ID `1`. Analytics showed one review, one edit, `100.0%` acceptance, and both v2 evaluation sections. The rate describes the single smoke-test decision.
- Queried SQLite to confirm the saved edit on `pallets/click` issue `#3937`, stopped Streamlit, and removed the smoke-test `data/reviews.sqlite3` and the temporary browser-verification directory `.cache/issuepilot-browser/`.

### Milestone 5

- The SQLite `reviews` table stores `id`, `repository`, `issue_number`, `predicted_category`, `confidence`, `decision`, `final_reply`, nullable `note`, and `created_at` as ISO-8601 UTC text. The storage API creates missing parent directories and schema on writes, appends each review with bound SQL parameters, and lists reviews by ascending inserted ID. Failed writes roll back, and connections close after success or failure.
- `approve` and `edit` require non-blank final replies. `reject` allows empty replies. Blank notes become `NULL`. Reads reconstruct timezone-aware UTC timestamps. The metrics count approvals and edits as accepted, with a rate of `0.0` for an empty history.
- The initial storage tests and `python -m pytest tests/test_storage.py -k review_metrics -q --tb=short` failed before their respective interfaces existed. `python -m pytest tests/test_storage.py -v` reported `31 passed` after implementation, including validation, insertion ordering, and rollback after a SQLite trigger failed after insertion.
- `python -m pytest` reported `140 passed`. `python -m ruff check .` reported `All checks passed!`.
- An inline `python -` smoke test used a temporary nested SQLite database. It saved and listed IDs `[1, 2, 3]` as `approve`, `edit`, and `reject`, then calculated `total=3`, `approve_count=1`, `edit_count=1`, `reject_count=1`, `accepted_count=2`, and `acceptance_rate=0.6666666666666666`. The smoke test confirmed that the temporary database was deleted.

### Milestone 4

- `find_duplicates()` uses the existing title/body preparation, excludes the selected issue by case-insensitive repository slug and issue number, and sorts by descending cosine similarity with repository and issue number as tie-breakers. The defaults are three candidates and an inclusive threshold of `0.55`. Matches require human confirmation.
- `draft_reply()` selects a fixed template and prefixes `Draft reply for issue #<number>`. Bug drafts ask for reproduction steps and environment details. Documentation drafts ask for the affected page or section. Feature drafts ask for the use case and expected outcome. Question drafts acknowledge the question and ask for missing context. Unsupported categories raise a `ValueError`.
- `python -m pytest tests/test_duplicates.py -q --tb=short` and `python -m pytest tests/test_replies.py -q --tb=short` produced the expected initial failures before the modules existed.
- `python -m pytest tests/test_duplicates.py tests/test_replies.py -v` reported `31 passed`. Unit tests use fake embeddings and a mocked MiniLM constructor.
- `python -m pytest` reported `109 passed`. `python -m ruff check .` reported `All checks passed!`.
- `uv pip check` confirmed the installed packages were compatible.
- An inline `python -` smoke test used the real `sentence-transformers/all-MiniLM-L6-v2` encoder with `HF_HOME` set to `.cache/issuepilot-hf`. Three in-memory issues produced a `(3, 384)` embedding matrix. The two comparison scores were finite and within `[-1, 1]`, with `0.957179` for the related issue and `0.022595` for the unrelated issue. The default call returned one possible candidate. Hugging Face reported unauthenticated access and a Windows symlink cache fallback, and the run exited successfully.

### Milestone 3B

- `python -m scripts.inventory_github_labels microsoft/vscode streamlit/streamlit pandas-dev/pandas scikit-learn/scikit-learn` retrieved the four inventories before collection.
- `python -m scripts.build_dataset_v2` collected and validated 609 rows. A subsequent collection encountered a GitHub rate limit and succeeded on retry with the same source counts.
- `python -m scripts.evaluate_dataset_v2` wrote the new pipeline and diagnostic report. On the final dataset it produced the measured results above.
- `python -m pytest tests/test_label_inventory.py tests/test_dataset_v2.py -v` reported `6 passed` with mocked HTTP responses.
- `python -m pytest` reported `78 passed`. `python -m ruff check .` reported `All checks passed!`.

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

- GitHub imports require network access. Local review preparation needs the v2 classifier artifact and may download MiniLM on the first attempt if the cache is empty. Restart Streamlit after replacing a loaded classifier artifact. The prediction charts cover only issues prepared for review in the current import.
- The database is local plaintext and the storage API reads the full review history into memory. Append-only behavior applies to writes through this API. A user with direct access to the file can alter it.
- The configurable MiniLM threshold of `0.55` is a starting point. The project has no labelled duplicate-pair evaluation for tuning it. Ranking encodes the supplied corpus in memory on each call and excludes blank text and zero vectors.
- Public issues and their labels can change between runs. The metadata records when each dataset was fetched.
- Free-text redaction covers identifiable author logins, GitHub mentions and profile links, email patterns, common GitHub token formats, and the configured token. Unmarked identifiers in public text can escape pattern-based redaction. Source repository slugs include the owner for traceability.
- GitHub rate limits can interrupt retrieval, and the sample reflects repository-specific labelling practices. Streamlit contributed zero retained rows.
- All feature rows came from pandas and all question rows came from scikit-learn. Leaving out either source removes its associated class from training. The random hold-out contains five documentation rows, and the repository-held-out audit does not establish performance beyond these sources.

## Release status

IssuePilot is publicly available at [github.com/StephanieUu/issuepilot](https://github.com/StephanieUu/issuepilot). All commits reachable from public `main` use the GitHub noreply address for both author and committer metadata.

The original GitHub object store is retained separately in the private, read-only `issuepilot-private-archive` repository. The nine pre-rewrite commit identifiers return `404` from the public repository. The public repository contains the MIT licence, README, demonstration evidence, screenshots and CI workflow.

The initial public CI run passed 153 tests and Ruff on Python 3.11 with mocked GitHub responses and MiniLM offline. The project remains a local-first demonstration with no production deployment or recorded real-user use.
