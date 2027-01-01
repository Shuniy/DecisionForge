import pytest
from unittest.mock import Mock, patch

from ollama import ResponseError

from app.llm.errors import LLMError
from app.llm.execution import generate_with_retry
from app.llm.result import LLMResult


@patch("app.llm.execution.sleep")
def test_retry_temporary_failure(mock_sleep):
    provider = Mock()

    provider.generate.side_effect = [
        ResponseError("Unavailable", status_code=503),
        LLMResult(
            text="Success",
            provider="mock",
            model="test"
        )
    ]

    result = generate_with_retry(
        provider, "Instructions", "Prompt"
    )

    assert result.text == "Success"
    assert provider.generate.call_count == 2
    mock_sleep.assert_called_once_with(1)


def test_no_retry_on_quota_failure():
    provider = Mock()

    provider.generate.side_effect = ResponseError(
        "Quota exceeded",
        status_code=429
    )

    with pytest.raises(LLMError) as exc:
        generate_with_retry(
            provider, "Instructions", "Prompt"
        )

    assert exc.value.code == "quota"
    assert provider.generate.call_count == 1


@patch("app.llm.execution.sleep")
def test_retry_limit(mock_sleep):
    provider = Mock()

    provider.generate.side_effect = ResponseError(
        "Unavailable",
        status_code=503
    )

    with pytest.raises(LLMError):
        generate_with_retry(
            provider, "Instructions", "Prompt"
        )

    assert provider.generate.call_count == 2