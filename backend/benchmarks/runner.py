import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from pydantic import ValidationError

from app.llm.errors import LLMError
from app.llm.execution import generate_once
from app.llm.ollama_provider import OllamaProvider
from app.llm.prompts import RECOMMENDATION_INSTRUCTIONS
from app.llm.provider import LLMProvider
from app.schemas.recommendation import RecommendationResponse


def run_case(provider: LLMProvider, case: dict) -> dict:
    start = perf_counter()

    try:
        result = generate_once(
            provider,
            RECOMMENDATION_INSTRUCTIONS,
            case["requirements"],
            response_schema=(
                RecommendationResponse.model_json_schema()
            )
        )

    except LLMError as exc:
        return {
            **case,
            "status": exc.code,
            "latency_ms": round(
                (perf_counter() - start) * 1000, 2
            )
        }

    record = {
        **case,
        "model": result.model,
        "latency_ms": round(
            (perf_counter() - start) * 1000, 2
        ),
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "provider": result.provider,
        "thinking_tokens": result.thinking_tokens,
        "estimated_api_cost_usd": result.estimated_api_cost_usd,
    }

    try:
        response = RecommendationResponse.model_validate_json(
            result.text
        )

        return {
            **record,
            "status": "valid",
            "response": response.model_dump()
        }

    except ValidationError:
        return {
            **record,
            "status": "invalid_response",
            "raw_response": result.text
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--limit", type=int)

    args = parser.parse_args()

    dataset_path = Path(__file__).with_name("dataset.json")
    cases = json.loads(dataset_path.read_text())

    if args.limit is not None:
        if args.limit < 1:
            parser.error("--limit must be positive")
        cases = cases[:args.limit]

    provider = OllamaProvider(
        host=os.getenv(
            "OLLAMA_HOST", "http://localhost:11434"
        ),
        model=args.model
    )

    results = []

    for case in cases:
        result = run_case(provider, case)
        results.append(result)
        print(case["id"], result["status"])

    valid_count = sum(
        result["status"] == "valid"
        for result in results
    )

    report = {
        "model": args.model,
        "total_cases": len(results),
        "valid_responses": valid_count,
        "validity_rate": valid_count / len(results),
        "results": results
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path.write_text(
        json.dumps(report, indent=2)
    )

    print(f"Results saved to {output_path}")


if __name__ == "__main__":
    main()