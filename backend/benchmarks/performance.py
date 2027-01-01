import argparse
import json
from pathlib import Path
from time import perf_counter

from ollama import Client

from app.llm.prompts import RECOMMENDATION_INSTRUCTIONS
from app.schemas.recommendation import RecommendationResponse


def to_ms(nanoseconds):
    return round(nanoseconds / 1_000_000, 2)


def measure_inference(client: Client, model: str) -> dict:
    start = perf_counter()

    response = client.chat(
        model=model,
        messages=[
            {
                "role": "system",
                "content": RECOMMENDATION_INSTRUCTIONS
            },
            {
                "role": "user",
                "content": "Design an e-commerce application for 10000 users."
            }
        ],
        stream=False,
        think=False,
        format=RecommendationResponse.model_json_schema(),
        options={"num_predict": 1000},
        keep_alive="5m"
    )

    elapsed_ms = (perf_counter() - start) * 1000

    generation_speed = (
        response.eval_count / (response.eval_duration / 1e9)
        if response.eval_count and response.eval_duration
        else None
    )

    return {
        "model": model,
        "wall_time_ms": round(elapsed_ms, 2),
        "total_duration_ms": to_ms(response.total_duration or 0),
        "load_duration_ms": to_ms(response.load_duration or 0),
        "prefill_duration_ms": to_ms(response.prompt_eval_duration or 0),
        "generation_duration_ms": to_ms(response.eval_duration or 0),
        "input_tokens": response.prompt_eval_count,
        "output_tokens": response.eval_count,
        "tokens_per_second": (
            round(generation_speed, 2)
            if generation_speed is not None
            else None
        )
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    client = Client(
        host="http://localhost:11434",
        timeout=120
    )

    results = []

    for run in range(1, 3):
        result = measure_inference(client, args.model)
        result["run"] = run
        results.append(result)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2))

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()