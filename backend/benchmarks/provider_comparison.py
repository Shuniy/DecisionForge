import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from app.llm.ollama_provider import OllamaProvider
from app.llm.gemini_provider import GeminiProvider
from benchmarks.runner import run_case


def main():
    load_dotenv(dotenv_path=".env")

    parser = argparse.ArgumentParser()
    parser.add_argument("--local-model", required=True)
    parser.add_argument("--include-gemini", action="store_true")
    args = parser.parse_args()

    dataset = Path(__file__).with_name("dataset.json")
    case = json.loads(dataset.read_text())[0]

    ollama = OllamaProvider(
        host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        model=args.local_model
    )

    local_result = run_case(ollama, case)
    results = [local_result]

    if args.include_gemini:
        if local_result["status"] != "valid":
            print("Local benchmark failed. Skipping Gemini.")

        elif os.getenv("GEMINI_FREE_TIER", "").lower() != "true":
            print("Gemini free-tier mode is not configured.")

        else:
            gemini = GeminiProvider(
                api_key=os.environ["GEMINI_API_KEY"],
                model=os.environ["GEMINI_MODEL"],
                free_tier=True
            )

            results.append(run_case(gemini, case))

    output = Path(
        "benchmarks/results/provider_comparison.json"
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2))

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()