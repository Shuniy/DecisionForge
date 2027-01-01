import argparse
import json
from pathlib import Path
from statistics import median

from app.llm.ollama_provider import OllamaProvider
from benchmarks.runner import run_case


def benchmark_model(model: str, cases: list) -> dict:
    provider = OllamaProvider(
        host="http://localhost:11434",
        model=model
    )

    results = [run_case(provider, case) for case in cases]

    valid_results = [
        result for result in results
        if result["status"] == "valid"
    ]

    latencies = [
        result["latency_ms"]
        for result in valid_results
    ]

    return {
        "model": model,
        "total_cases": len(results),
        "valid_responses": len(valid_results),
        "validity_rate": len(valid_results) / len(results),
        "median_latency_ms": (
            median(latencies) if latencies else None
        ),
        "results": results
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    args = parser.parse_args()

    dataset_path = Path(__file__).with_name("dataset.json")
    cases = json.loads(dataset_path.read_text())

    if not cases:
        parser.error("Evaluation dataset is empty.")

    reports = []

    for model in args.models:
        print(f"\nBenchmarking {model}...")

        report = benchmark_model(model, cases)
        reports.append(report)

        print(
            f"Validity: {report['validity_rate']:.0%}"
        )
        print(
            f"Median latency: {report['median_latency_ms']} ms"
        )

    output = Path(__file__).parent / "results/comparison.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(reports, indent=2))

    print(f"\nResults saved to {output}")


if __name__ == "__main__":
    main()