# IssuePilot category dataset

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

## Limitations

- The bounded GitHub sample reflects repository-specific labelling practices. Streamlit contributed zero retained rows. All feature rows came from pandas and all question rows came from scikit-learn. The held-out split shares repositories with the training split, so it leaves performance on unseen repositories unmeasured.
- Labels are weak supervision for issue intent. Public issues and labels can change between fetches, and the documentation class has only five held-out examples.
- Author fields and comments are excluded. Public issue text may contain self-disclosed identifiers and is **not guaranteed to be anonymised**. The importer redacts recognised patterns in the text, and repository slugs retain the owner for traceability. The raw dataset and model vocabulary stay in ignored local files.
