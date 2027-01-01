from unittest.mock import Mock, patch

from app.llm.gemini_provider import GeminiProvider
from app.llm.result import LLMResult


@patch("app.llm.gemini_provider.genai.Client")
def test_gemini_structured_output_and_free_tier_metadata(client_class):
    client = client_class.return_value
    client.interactions.create.return_value = Mock(
        output_text='{"recommendation":"Monolith","reasoning":"Simple"}',
        usage=Mock(
            total_input_tokens=20,
            total_output_tokens=10,
            total_thought_tokens=0
        )
    )
    schema = {"type": "object"}
    provider = GeminiProvider("test-key", "test-model", free_tier=True, timeout_seconds=15)

    result = provider.generate("Instructions", "Requirements", schema)

    assert result == LLMResult(
        text='{"recommendation":"Monolith","reasoning":"Simple"}',
        provider="gemini", model="test-model", input_tokens=20,
        output_tokens=10, thinking_tokens=0, estimated_api_cost_usd=0.0
    )
    options = client_class.call_args.kwargs["http_options"]
    assert options.timeout == 15000
    assert options.retry_options.attempts == 1
    arguments = client.interactions.create.call_args.kwargs
    assert arguments["response_format"]["schema"] == schema
    assert arguments["store"] is False
