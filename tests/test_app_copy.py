from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


def test_app_renders_project_copy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from issuepilot import service

    monkeypatch.setattr(service, "REVIEW_DB_PATH", tmp_path / "reviews.sqlite3")
    monkeypatch.setattr(service, "V2_REPORT_PATH", tmp_path / "missing.json")
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=10).run()

    assert not app.exception
    assert app.title[0].value == "IssuePilot"
    assert app.subheader[0].value == "Human-in-the-Loop AI Issue Triage"
    assert app.info[0].value == "Independent portfolio project"
    assert [tab.label for tab in app.tabs] == ["Import", "Review", "Analytics"]
