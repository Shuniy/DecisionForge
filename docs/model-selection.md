# Model Selection Report

## Local model comparison

| Model | Valid responses | Median latency (ms) |
|---|---:|---:|
| qwen3.5:4b | 4/4 | 6704.275000000001 |
| llama3.2:latest | 4/4 | 5118.52 |
| qwen3.5:latest | 4/4 | 11305.275 |
| llama3.1:8b | 4/4 | 8100.46 |

## Local vs hosted comparison

| Provider | Model | Status | Latency (ms) | Input tokens | Output tokens |
|---|---|---|---:|---:|---:|
| ollama | llama3.2:latest | valid | 8191.79 | 154 | 533 |
| gemini | gemini-3.1-flash-lite | valid | 2484.96 | 150 | 230 |