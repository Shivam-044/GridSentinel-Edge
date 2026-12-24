import pytest
from fastapi import HTTPException

from gateway import main


def test_api_rejects_requests_when_token_is_not_configured(monkeypatch):
    monkeypatch.setattr(main, "API_TOKEN", "")
    with pytest.raises(HTTPException) as error:
        main.require_api_token("any-token")
    assert error.value.status_code == 503


def test_api_rejects_missing_or_incorrect_token(monkeypatch):
    monkeypatch.setattr(main, "API_TOKEN", "a" * 40)
    for supplied in (None, "wrong-token"):
        with pytest.raises(HTTPException) as error:
            main.require_api_token(supplied)
        assert error.value.status_code == 401


def test_api_accepts_the_configured_token(monkeypatch):
    token = "grid-sentinel-test-token-" + "x" * 24
    monkeypatch.setattr(main, "API_TOKEN", token)
    assert main.require_api_token(token) is None
