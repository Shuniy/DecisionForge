from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from google.genai.errors import ClientError, ServerError

from app.access import _gemini_limiter, _request_limiter
from app.llm.result import LLMResult
from app.main import app


PAYLOAD = {"requirements": "Design an e-commerce application."}
HEADERS = {"Authorization": "Bearer test-demo-token"}
RESULT = LLMResult(
    text='{"recommendation":"Monolith","reasoning":"Simple deployment"}',
    provider="gemini",
    model="test-model"
)


@pytest.fixture(autouse=True)
def reset_limits(monkeypatch):
    for variable in (
        "DEMO_ACCESS_TOKEN", "REQUESTS_PER_MINUTE",
        "GEMINI_GENERATIONS_PER_MINUTE", "GEMINI_GENERATIONS_PER_DAY"
    ):
        monkeypatch.delenv(variable, raising=False)

    _request_limiter.cache_clear()
    _gemini_limiter.cache_clear()
    yield
    _request_limiter.cache_clear()
    _gemini_limiter.cache_clear()


@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")
    monkeypatch.setenv("GEMINI_FREE_TIER", "true")
    monkeypatch.setenv("DEMO_ACCESS_TOKEN", "test-demo-token")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "10")

    with patch("app.dependencies.GeminiProvider") as provider_class:
        provider = provider_class.return_value
        provider.generate.return_value = RESULT
        yield provider_class


def test_gemini_requires_configured_demo_token(hosted, monkeypatch):
    monkeypatch.delenv("DEMO_ACCESS_TOKEN")

    response = TestClient(app).post("/recommendations", json=PAYLOAD)

    assert response.status_code == 503
    hosted.assert_not_called()


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_unauthorised_requests_do_not_reach_inference(hosted, headers):
    client = TestClient(app)
    response = client.post("/recommendations", json=PAYLOAD, headers=headers)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    hosted.assert_not_called()
    assert client.get("/health").status_code == 200


def test_authorised_request_and_global_request_rate_limit(hosted, monkeypatch):
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "1")
    with TestClient(app) as client:
        accepted = client.post("/recommendations", json=PAYLOAD, headers=HEADERS)
        blocked = client.post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert accepted.status_code == 200
    assert accepted.json()["recommendation"] == "Monolith"
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limit"
    assert int(blocked.headers["Retry-After"]) > 0
    hosted.return_value.generate.assert_called_once()


def test_generation_budget_counts_retry_attempts(hosted, monkeypatch):
    monkeypatch.setenv("GEMINI_GENERATIONS_PER_MINUTE", "10")
    monkeypatch.setenv("GEMINI_GENERATIONS_PER_DAY", "2")
    provider = hosted.return_value
    provider.generate.side_effect = [
        ServerError(503, {"error": {"message": "Unavailable"}}), RESULT
    ]

    with patch("app.llm.execution.sleep"), TestClient(app) as client:
        accepted = client.post("/recommendations", json=PAYLOAD, headers=HEADERS)
        blocked = client.post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert accepted.status_code == 200
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "generation_limit"
    assert provider.generate.call_count == 2


def test_exhausted_budget_blocks_retry(hosted, monkeypatch):
    monkeypatch.setenv("GEMINI_GENERATIONS_PER_MINUTE", "1")
    hosted.return_value.generate.side_effect = ServerError(
        503, {"error": {"message": "Unavailable"}}
    )

    with patch("app.llm.execution.sleep"), TestClient(app) as client:
        response = client.post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert response.status_code == 429
    assert response.json()["code"] == "generation_limit"
    hosted.return_value.generate.assert_called_once()


def test_provider_quota_error_is_not_retried(hosted):
    hosted.return_value.generate.side_effect = ClientError(
        429, {"error": {"message": "Provider message"}}
    )

    response = TestClient(app).post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert response.status_code == 429
    assert response.json()["code"] == "quota"
    assert "Provider message" not in response.text
    hosted.return_value.generate.assert_called_once()


def test_gemini_requires_free_tier_configuration(hosted, monkeypatch):
    monkeypatch.setenv("GEMINI_FREE_TIER", "false")

    response = TestClient(app).post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert response.status_code == 503
    hosted.assert_not_called()


def test_gemini_requires_api_key(hosted, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")

    response = TestClient(app).post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert response.status_code == 503
    hosted.assert_not_called()


def test_invalid_history_does_not_generate(hosted):
    response = TestClient(app).post(
        "/recommendations", json={**PAYLOAD, "history": [None] * 6}, headers=HEADERS
    )

    assert response.status_code == 422
    hosted.return_value.generate.assert_not_called()


@pytest.mark.parametrize("variable", [
    "REQUESTS_PER_MINUTE", "GEMINI_GENERATIONS_PER_MINUTE", "GEMINI_GENERATIONS_PER_DAY"
])
def test_hosted_limits_cannot_be_disabled(hosted, monkeypatch, variable):
    monkeypatch.setenv(variable, "0")

    response = TestClient(app).post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert response.status_code == 503
    hosted.assert_not_called()


@pytest.mark.parametrize("error, status, code, attempts", [
    (httpx.ReadTimeout("Provider message"), 504, "timeout", 1),
    (ClientError(400, {"error": {"message": "Provider message"}}), 502, "provider_error", 1),
    (ServerError(503, {"error": {"message": "Provider message"}}), 503, "unavailable", 2)
])
def test_provider_errors_are_safe(hosted, error, status, code, attempts):
    hosted.return_value.generate.side_effect = error

    with patch("app.llm.execution.sleep"), TestClient(app) as client:
        response = client.post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert response.status_code == status
    assert response.json()["code"] == code
    assert "Provider message" not in response.text
    assert hosted.return_value.generate.call_count == attempts


def test_invalid_model_response(hosted):
    hosted.return_value.generate.return_value = LLMResult(
        text="Invalid JSON", provider="gemini", model="test"
    )

    response = TestClient(app).post("/recommendations", json=PAYLOAD, headers=HEADERS)

    assert response.status_code == 502
    assert response.json()["code"] == "invalid_response"
    hosted.return_value.generate.assert_called_once()


def test_local_ollama_without_demo_token(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "90")
    with patch("app.dependencies.OllamaProvider") as provider_class:
        provider_class.return_value.generate.return_value = RESULT
        response = TestClient(app).post("/recommendations", json=PAYLOAD)

    assert response.status_code == 200
    assert provider_class.call_args.kwargs["timeout_seconds"] == 90


def test_cors_allows_authorization_header():
    response = TestClient(app).options("/recommendations", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type"
    })

    assert response.status_code == 200
    assert "authorization" in response.headers["Access-Control-Allow-Headers"].lower()
