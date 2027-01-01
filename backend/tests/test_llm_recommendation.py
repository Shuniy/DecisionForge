import pytest
from unittest.mock import Mock
from pydantic import ValidationError

from app.schemas.recommendation import RecommendationRequest
from app.services.recommendation import RecommendationService
from app.llm.result import LLMResult
from app.llm.errors import LLMError

def mock_result(text: str) -> LLMResult:
    return LLMResult(
        text=text,
        provider="mock",
        model="test-model",
        input_tokens=100,
        output_tokens=50,
        estimated_api_cost_usd=0.0
    )

def test_llm_recommendation():
    provider = Mock()

    provider.generate.return_value = mock_result("""
    {
        "recommendation": "Modular monolith",
        "reasoning": "Suitable for a small development team."
    }
    """)

    service = RecommendationService(provider)

    response = service.recommend(
        RecommendationRequest(
            requirements="Design an e-commerce application."
        )
    )

    assert response.recommendation == "Modular monolith"
    assert response.reasoning == (
        "Suitable for a small development team."
    )


@pytest.mark.parametrize("output", [
    "Invalid JSON",
    '{"recommendation": "Monolith"}',
    '{"recommendation": "", "reasoning": "Explanation"}'
])
def test_invalid_llm_output(output):
    provider = Mock()
    provider.generate.return_value = mock_result(output)

    service = RecommendationService(provider)

    with pytest.raises(LLMError) as exc:
        service.recommend(
            RecommendationRequest(
                requirements="Design an e-commerce application."
            )
        )

def test_conversation_context():
    provider = Mock()

    provider.generate.return_value = mock_result("""
    {
        "recommendation": "Horizontally scaled monolith",
        "reasoning": "Use multiple application instances."
    }
    """)

    service = RecommendationService(provider)

    request = RecommendationRequest(
        requirements="How can I scale this application?",
        history=[
            {
                "requirements": "Design an e-commerce application.",
                "response": {
                    "recommendation": "Modular monolith",
                    "reasoning": "Suitable for a small team."
                }
            }
        ]
    )

    service.recommend(request)

    prompt = provider.generate.call_args.args[1]

    assert "Modular monolith" in prompt
    assert "How can I scale this application?" in prompt