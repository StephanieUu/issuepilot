# IssuePilot local portfolio demonstration

Verified on **2026-12-20** in a local Microsoft Edge session using public GitHub issue data. The recorded decision and metrics describe one demonstration review.

| Check | Observed result |
| --- | --- |
| Streamlit health | `GET /_stcore/health` returned HTTP `200` with body `ok` |
| Repository and page limit | `pallets/click`, one page |
| Imported issues | 38 |
| Reviewed issue | `pallets/click#3937` |
| Predicted category and displayed confidence | `feature`, `30.7%` |
| Possible duplicate candidates | One unconfirmed candidate, `pallets/click#3914`, with displayed cosine similarity `0.627` |
| Similarity threshold | The review showed that `0.55` is uncalibrated and candidates require confirmation |
| Review decision | Edited the deterministic draft and saved local review ID `1` |
| Review analytics | 1 total, 0 approvals, 1 edit, 0 rejections, `100.0%` acceptance |
| Model analytics | Both generated v2 sections were present. The UI showed `0.811` accuracy and `0.797` macro-F1 for the raw-text random holdout, and `0.677` accuracy and `0.605` macro-F1 for the pooled repository holdouts |
| Browser viewport | All three tabs passed the horizontal-overflow check at 1366×768. Screenshots use a consistent 1366×1120 viewport |
| Screenshot review | Each PNG was opened and visually inspected. The images show the intended tab without passwords or prompts, tokens, local paths, private account details, email addresses, or stack traces |
| Local cleanup | The SQLite record was checked, the server stopped, and `data/reviews.sqlite3` was deleted. No SQLite sidecars remained. All three PNGs were preserved |
| GitHub writes | None. The demonstration imported public issues with the read-only API and recorded its decision in local SQLite |

## Screenshots

- [Import](issuepilot-import.png) shows the one-page import and issue table.
- [Review](issuepilot-review.png) shows the prediction, unconfirmed candidate, edited draft, and successful local save.
- [Analytics](issuepilot-analytics.png) shows the saved decision and both v2 evaluation sections.
