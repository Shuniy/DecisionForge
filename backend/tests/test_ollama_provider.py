from unittest.mock import Mock, patch

from app.llm.ollama_provider import OllamaProvider
from app.llm.result import LLMResult


@patch("app.llm.ollama_provider.Client")
def test_ollama_requests_final_answer(client_class):
    client = client_class.return_value
    client.chat.return_value = Mock(
        message=Mock(content="Use a modular monolith."),
        prompt_eval_count=20,
        eval_count=6
    )

    provider = OllamaProvider("http://localhost:11434", "qwen3.5:4b")

    assert provider.generate("Recommend architecture", "Design a shop") == LLMResult(
        text="Use a modular monolith.",
        provider="ollama",
        model="qwen3.5:4b",
        input_tokens=20,
        output_tokens=6,
        estimated_api_cost_usd=0.0
    )
    assert client.chat.call_args.kwargs["think"] is False


@patch("app.llm.ollama_provider.Client")
def test_ollama_logs_empty_response(client_class, caplog):
    client_class.return_value.chat.return_value = Mock(
        message=Mock(content=""),
        done_reason="length",
        prompt_eval_count=20,
        eval_count=1000
    )

    provider = OllamaProvider("http://localhost:11434", "qwen3.5:4b")

    assert provider.generate("Recommend architecture", "Design a shop") == LLMResult(
        text="",
        provider="ollama",
        model="qwen3.5:4b",
        input_tokens=20,
        output_tokens=1000,
        estimated_api_cost_usd=0.0
    )
    assert "done_reason=length, tokens=1000" in caplog.text
