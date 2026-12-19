from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_app_renders_project_copy() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run()

    assert not app.exception
    assert app.title[0].value == "IssuePilot"
    assert app.subheader[0].value == "Human-in-the-Loop AI Issue Triage"
    assert app.info[0].value == "Independent portfolio project — MVP in development"
