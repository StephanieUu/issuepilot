from importlib import import_module

import pytest


def test_package_is_importable() -> None:
    assert import_module("issuepilot").__name__ == "issuepilot"


def test_settings_default_to_no_token(monkeypatch: pytest.MonkeyPatch) -> None:
    from issuepilot.config import load_settings

    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    assert load_settings().github_token is None


def test_settings_load_token_without_disclosing_it(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    from issuepilot.config import load_settings

    token = "example-token-for-testing"
    monkeypatch.setenv("GITHUB_TOKEN", token)

    with caplog.at_level("DEBUG"):
        settings = load_settings()

    assert settings.github_token == token
    output = capsys.readouterr()
    assert token not in output.out
    assert token not in output.err
    assert token not in caplog.text
    assert token not in repr(settings)
