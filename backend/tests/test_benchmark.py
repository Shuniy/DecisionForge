from unittest.mock import Mock

from app.llm.result import LLMResult
from benchmarks.runner import run_case


def test_valid_response():
    provider = Mock()

    provider.generate.return_value = LLMResult(
        text='{"recommendation": "Monolith", "reasoning": "Simple architecture"}',
        provider="mock",
        model="test-model",
        input_tokens=100,
        output_tokens=50
    )

    result = run_case(
        provider,
        {
            "id": "test",
            "requirements": "Design a small application."
        }
    )

    assert result["status"] == "valid"
    assert result["input_tokens"] == 100
    assert result["output_tokens"] == 50
    assert result["latency_ms"] >= 0


def test_invalid_response():
    provider = Mock()

    provider.generate.return_value = LLMResult(
        text="Invalid JSON",
        provider="mock",
        model="test-model"
    )

    result = run_case(
        provider,
        {
            "id": "test",
            "requirements": "Design a small application."
        }
    )

    assert result["status"] == "invalid_response"