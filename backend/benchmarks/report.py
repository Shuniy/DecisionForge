import json
from pathlib import Path


RESULTS_DIR = Path(__file__).parent / "results"
DOCS_DIR = Path(__file__).resolve().parents[2] / "docs"


def main():
    local_results = json.loads(
        (RESULTS_DIR / "comparison.json").read_text()
    )

    provider_results = json.loads(
        (RESULTS_DIR / "provider_comparison.json").read_text()
    )

    lines = [
        "# Model Selection Report",
        "",
        "## Local model comparison",
        "",
        "| Model | Valid responses | Median latency (ms) |",
        "|---|---:|---:|"
    ]

    for result in local_results:
        lines.append(
            f"| {result['model']} "
            f"| {result['valid_responses']}/{result['total_cases']} "
            f"| {result['median_latency_ms']} |"
        )

    lines.extend([
        "",
        "## Local vs hosted comparison",
        "",
        "| Provider | Model | Status | Latency (ms) | Input tokens | Output tokens |",
        "|---|---|---|---:|---:|---:|"
    ])

    for result in provider_results:
        lines.append(
            f"| {result.get('provider', 'N/A')} "
            f"| {result.get('model', 'N/A')} "
            f"| {result['status']} "
            f"| {result['latency_ms']} "
            f"| {result.get('input_tokens', 'N/A')} "
            f"| {result.get('output_tokens', 'N/A')} |"
        )

    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    output = DOCS_DIR / "model-selection.md"
    output.write_text("\n".join(lines))

    print(f"Report generated: {output}")


if __name__ == "__main__":
    main()