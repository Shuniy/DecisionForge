import argparse
import json
from pathlib import Path
from time import perf_counter

from app.llm.ollama_provider import OllamaProvider
from app.llm.execution import generate_once
from app.llm.prompts import (
    RECOMMENDATION_INSTRUCTIONS,
    build_user_prompt
)
from app.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse
)


def run_analysis(model: str) -> list:
    provider = OllamaProvider(
        host="http://localhost:11434",
        model=model
    )

    conversation = {
        "requirements": (
            "Design an e-commerce application for 10000 users."
        ),
        "response": {
            "recommendation": "Modular monolith",
            "reasoning": "Simple to maintain and deploy."
        }
    }

    results = []

    for history_size in [0, 1, 3, 5]:
        request = RecommendationRequest(
            requirements="How can I scale this application?",
            history=[conversation] * history_size
        )

        prompt = build_user_prompt(request)
        start = perf_counter()

        result = generate_once(
            provider,
            RECOMMENDATION_INSTRUCTIONS,
            prompt,
            response_schema=(
                RecommendationResponse.model_json_schema()
            )
        )

        results.append({
            "history_turns": history_size,
            "prompt_characters": len(prompt),
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "latency_ms": round(
                (perf_counter() - start) * 1000, 2
            )
        })

    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    args = parser.parse_args()

    results = run_analysis(args.model)

    report = {
        "model": args.model,
        "results": results
    }

    print(json.dumps(report, indent=2))

    output = Path("benchmarks/results/context_analysis.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()