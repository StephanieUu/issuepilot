# IssuePilot category dataset

## v1 snapshot

The evaluated snapshot was retrieved on **2026-12-19 at 21:37:59 UTC**. The first collection requested up to five issue pages per repository. It retained 156 of 436 distinct issues. Feature had one row and question had zero, below the 20-row minimum. The final collection used the same repositories and added up to two pages labelled `Enhancement` from pandas and one page labelled `Question` from scikit-learn. Both labels already mapped to target categories. Pull requests were excluded, and overlapping issues were counted once by repository and issue number.

| Source repository | Raw issues | Retained | Missing target label | Conflicting target labels |
| --- | ---: | ---: | ---: | ---: |
| [microsoft/vscode](https://github.com/microsoft/vscode) | 195 | 27 | 168 | 0 |
| [streamlit/streamlit](https://github.com/streamlit/streamlit) | 37 | 0 | 37 | 0 |
| [pandas-dev/pandas](https://github.com/pandas-dev/pandas) | 186 | 162 | 23 | 1 |
| [scikit-learn/scikit-learn](https://github.com/scikit-learn/scikit-learn) | 199 | 145 | 52 | 2 |
| **Total** | **617** | **334** | **280** | **3** |

## Fields and label mapping

Each row retains the repository slug, issue number, title, body, and mapped category. The repository and issue number identify the public issue. The dataset metadata records the retrieval time, source counts, page limits, and supplemental label queries.

The importer trims and case-folds labels and matches whole names. Multiple aliases for one category are accepted. Issues with no matched category or matches in multiple categories are excluded.

| Category | Accepted labels | Retained | Train | Test |
| --- | --- | ---: | ---: | ---: |
| `bug` | `bug` | 130 | 104 | 26 |
| `documentation` | `documentation`, `docs` | 25 | 20 | 5 |
| `feature` | `feature`, `enhancement` | 81 | 65 | 16 |
| `question` | `question`, `help` | 98 | 78 | 20 |
| **Total** | | **334** | **267** | **67** |

## Post-Milestone-3 robustness audit

| Source repository | Bug | Documentation | Feature | Question |
| --- | ---: | ---: | ---: | ---: |
| `microsoft/vscode` | 27 | 0 | 0 | 0 |
| `streamlit/streamlit` | 0 | 0 | 0 | 0 |
| `pandas-dev/pandas` | 60 | 21 | 81 | 0 |
| `scikit-learn/scikit-learn` | 43 | 4 | 0 | 98 |
| **Total** | **130** | **25** | **81** | **98** |

The audit reconstructed the original 267/67 stratified split in the saved dataset order and reproduced its confusion matrix with the saved model. The original held-out result remains **0.925373 accuracy and 0.923611 macro-F1**. SHA-256 hashes of the existing prepared text found **zero exact-duplicate groups, zero duplicate rows, and zero held-out rows with an exact copy in training**. All rows were kept.

The repository-only confounding diagnostic used the most frequent training category for each repository slug. On the same 67 test rows it scored **0.626866 accuracy and 0.464247 macro-F1**. The slug alone carries category information in this sample.

| Repository held out | Train | Test | Test classes | Missing training classes | Accuracy | Macro-F1 |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| `microsoft/vscode` | 307 | 27 | Bug | None | 0.037037 | 0.017857 |
| `streamlit/streamlit` | 334 | 0 | None | None | — | — |
| `pandas-dev/pandas` | 172 | 162 | Bug, documentation, feature | Feature | 0.179012 | 0.161341 |
| `scikit-learn/scikit-learn` | 189 | 145 | Bug, documentation, question | Question | 0.158621 | 0.135294 |
| **Pooled evaluable folds** | | **334** | All four | | **0.158683** | **0.140014** |

Streamlit had no retained test rows. The pooled class support was 130 bug, 25 documentation, 81 feature, and 98 question. Macro-F1 averages all four target classes in every row of the table, assigning zero F1 to undefined classes. The repository-held-out scores measure transfer within this sample under uneven class coverage. The random split measures performance with repositories shared across training and test.

| Target category | “bug report” | “feature request” | “documentation” | “usage question” | Any marker |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bug | 0 | 0 | 6 | 0 | 6 |
| Documentation | 1 | 0 | 25 | 0 | 25 |
| Feature | 0 | 2 | 5 | 0 | 7 |
| Question | 0 | 2 | 5 | 13 | 20 |

Marker counts are case-insensitive, whole-phrase matches in the title or body, counted once per row per phrase. Ordinary prose can match these phrases. All 25 documentation rows contain the word “documentation”. The audit kept every row.

## Limitations

- The bounded GitHub sample reflects repository-specific labelling practices. Streamlit contributed zero retained rows. All feature rows came from pandas and all question rows came from scikit-learn. The repository holdouts cover three sources and do not establish expected performance on other repositories.
- Labels are weak supervision for issue intent. Public issues and labels can change between fetches, and the documentation class has only five held-out examples.
- Author fields and comments are excluded. Public issue text may contain self-disclosed identifiers and is **not guaranteed to be anonymised**. The importer redacts recognised patterns in the text, and repository slugs retain the owner for traceability. The raw dataset and model vocabulary stay in ignored local files.

## v2 snapshot and source manifest

V2 was collected on **2026-12-20 at 00:06:37 UTC** from the four original repositories. V1 datasets, model, and reports are preserved byte-for-byte in `data/generated/v1/`, `models/v1/`, and `reports/v1/`, with the legacy paths retained for existing commands. V2 artifacts live in the parallel `v2/` directories.

The label inventory retrieved at 00:01:50 UTC recorded 751 VS Code, 219 Streamlit, 158 pandas, and 120 scikit-learn label names and descriptions. The manifest uses the exact names below. VS Code's inventory included `docs-experience`, a topic label without a description, and `*workspace-trust-docs`, a label specifically for issues to be resolved through workspace-trust documentation. The other three sources supplied enough documentation issues using their explicit documentation labels. [Machine-readable manifest](DATA_SOURCES_V2.json)

| Source | Bug | Documentation | Feature | Question |
| --- | --- | --- | --- | --- |
| `microsoft/vscode` | `bug` | — | `feature-request` | `*question`, `*dev-question` |
| `streamlit/streamlit` | `type:bug` | `type:docs` | `type:enhancement` | `type:question` |
| `pandas-dev/pandas` | `Bug` | `Docs` | `Enhancement` | `Usage Question` |
| `scikit-learn/scikit-learn` | `Bug` | `Documentation` | `Enhancement`, `New Feature` | `Question` |

Each query requested the first page of up to 100 results for one exact label, including open and closed issues. The collector excluded pull requests, grouped repeated records by repository and issue number, and combined their labels before resolving the target. It found 1,271 distinct issues and excluded 37 with conflicting target categories. Within each repository and category, it selected up to 50 issues in descending issue-number order. A repository's cell was further limited to the combined capped count of the other repositories for that category. The dataset orders rows by category and repository, then descending issue number. The same row fields and public-text handling as v1 apply.

| Source | Bug | Documentation | Feature | Question | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| `microsoft/vscode` | 50 | 0 | 50 | 50 | 150 |
| `streamlit/streamlit` | 50 | 30 | 50 | 32 | 162 |
| `pandas-dev/pandas` | 50 | 25 | 17 | 50 | 142 |
| `scikit-learn/scikit-learn` | 50 | 5 | 50 | 50 | 155 |
| **Total** | **200** | **60** | **167** | **182** | **609** |

All distribution constraints passed. Every category spans at least three repositories and has at least 60 rows. Each repository contributes at least three categories. The largest repository share is 50% for Streamlit documentation. Prepared-text hashes found zero exact-duplicate groups, zero duplicate rows, and zero train/test crossings.

## v2 evaluation

The stratified 80/20 split at seed 42 used 487 training rows and 122 test rows. The raw and marker-masked pipelines used identical indices. For the sensitivity run, the four phrases in the v1 audit were replaced case-insensitively with `[marker]` in memory. The saved dataset and fitted v2 artifact use the original prepared text. Masking was confined to this evaluation.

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

All four folds had all target categories in training. The VS Code test fold had zero documentation rows. Pooled class support was 200 bug, 60 documentation, 167 feature, and 182 question. Macro-F1 averages all four target classes with undefined scores set to zero.

The v2 comparison reflects a changed sample and source balance. Random-holdout results use shared repositories, while the repository holdouts measure transfer among these four sources. Labels remain weak supervision, label pages change over time, and documentation support is still uneven. The marker experiment covers four explicit phrases. Other template cues and self-disclosed identifiers may remain in public issue text.
