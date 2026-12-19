import json
from collections.abc import Callable
from unittest.mock import Mock

import pytest
import requests


@pytest.fixture(autouse=True)
def block_unmocked_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        requests.adapters.HTTPAdapter,
        "send",
        Mock(side_effect=AssertionError("Tests must mock HTTP responses")),
    )


@pytest.fixture
def github_get(monkeypatch: pytest.MonkeyPatch) -> Mock:
    get = Mock(side_effect=AssertionError("Unexpected GitHub request"))
    monkeypatch.setattr(requests.Session, "get", get)
    return get


@pytest.fixture
def github_response() -> Callable[..., requests.Response]:
    def response(payload: object, status: int = 200, **headers: str) -> requests.Response:
        result = requests.Response()
        result.status_code = status
        result.headers.update(headers)
        result.encoding = "utf-8"
        result._content = json.dumps(payload).encode("utf-8")
        return result

    return response
