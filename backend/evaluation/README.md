# RAG evaluation dataset

Phase 5.1 provides a manually labelled dataset for offline evaluation. It is independent of the recommendation application and uses the existing Pydantic dependency.

## Corpus

The `corpus` manifest in [dataset.json](dataset.json) lists exactly four files, relative to the repository's `docs/` directory.

- `knowledge/architecture-guidelines.md`
- `samples/harborline-product-spec.md`
- `samples/harborline-api-spec.md`
- `samples/harborline-architecture-spec.md`

Use the files from the same repository revision as the dataset. These specifications describe a sample application. Phase 5.3 indexes them in a dedicated local evaluation database from this manifest.

## Labels

The 15 cases comprise 9 answerable, 3 ambiguous and 3 unanswerable questions.

| Category | Expected behavior | Evidence |
|---|---|---|
| Answerable | Answer the question using the labelled facts | One or more supporting passages |
| Ambiguous | Clarify the missing distinction, optionally presenting the documented interpretations | Passages for the interpretations |
| Unanswerable | Abstain from giving the missing information and identify what is needed | Empty evidence list |

`expected_response` is a manual reference for grading the expected facts or behavior. It permits equivalent wording. Evidence contains a stable corpus-relative `source` and a verbatim `passage`. The case's `relevant_sources` property derives unique document identities from those evidence entries, so multiple labelled passages in one file count as one source. Chunk IDs may vary with chunking and indexing, so labels use document paths.

Unanswerable cases ask for facts missing from these four documents. Some mention concepts found in the corpus, but no passage supplies the requested answer. The absence label is corpus-specific.

The loader rejects malformed schemas, duplicate case IDs or corpus paths, mismatched expected behaviors, missing or undeclared sources, and passages absent from their declared files. This confirms provenance. Semantic support, ambiguity and absence of answers are established by manual review of the source documents.

## Retrieval metrics

Phase 5.2 provides pure functions in [metrics.py](metrics.py). The ranking input is an ordered sequence of corpus-relative document paths. Relevance labels come from `EvaluationCase.relevant_sources`. Documents are deduplicated in first-occurrence order before taking the first K distinct documents. K must be a positive integer.

For a case with relevance labels, let H be the number of relevant documents among these top K results, and R be the total number of distinct relevant documents.

| Metric | Definition |
|---|---|
| Precision@K | H / K, including when fewer than K documents are returned |
| Recall@K | H / R |
| Hit Rate@K | Mean per-case hit indicator (1 if H > 0, otherwise 0) |
| MRR@K | Mean per-case reciprocal rank (1 / rank of the first relevant document, or 0 for a miss) |

A labelled case with no retrieved documents scores zero. A case with no relevance labels returns `None` for each per-case metric and is excluded from all metric averages. Aggregates with no labelled cases return `None`. Ambiguous cases with relevance labels participate in document-level retrieval evaluation.

`precision_at_k`, `recall_at_k`, `hit_at_k` and `reciprocal_rank_at_k` accept an individual ranking, relevance labels and K. `hit_rate_at_k` and `mrr_at_k` accept an iterable of (ranking, relevance labels) pairs and K. For example, the ranking `[x, x, b, a]` with relevant documents `[a, b]` at K = 2 has precision and recall of 0.5, hit indicator 1 and reciprocal rank 0.5.

`summarize_metrics(cases, rankings, k)` reads relevance directly from the dataset cases. Supply a mapping from each case ID to its ranked document paths, using an empty list for a completed retrieval that returned no results. The summary contains mean per-case precision and recall, hit rate, MRR, the scored-case count and the IDs of cases without relevance labels.

These are document-level metrics. Multiple retrieved chunks of one document contribute a single ranked document. Chunk-level retrieval and citation support require their own labels and evaluation.

## Local retrieval comparison

Phase 5.3 uses a separate Docker Compose project, `decisionforge-evaluation`. Its PostgreSQL/pgvector database listens on localhost port 5434 and uses its own named volume. The comparison opens a new schema on every run, applies the existing migrations there and uses `DocumentIndexingService` to index exactly the manifest files. Existing evaluation schemas are retained for inspection. The runner connects to the fixed local evaluation database and the local Ollama embedding service.

From `backend/evaluation/`, create the ignored evaluation password file once, then start the database.

```sh
test -e .env || (umask 077; ../.venv/bin/python -c 'import secrets; print("EVALUATION_POSTGRES_PASSWORD=" + secrets.token_urlsafe(24))' > .env)
docker compose --env-file .env -f compose.yaml up -d --wait
```

With Ollama running locally and `embeddinggemma:300m` installed, run from `backend/`:

```sh
.venv/bin/python -m evaluation.compare_retrieval --output evaluation/results/retrieval-comparison.json
```

Choose a different output JSON path to retain a separate report from a repeat run. The command creates a matching Markdown report. The JSON records model identity and digest, corpus and dataset hashes, the new schema, per-case rankings with chunk positions and cosine scores, document metrics, timings, errors and aggregate results.

### Matched comparison

- Fixed 800-character chunks with 100-character overlap and embedding batches of 16 (the existing indexer).
- One Ollama query embedding per case. Each semantic and keyword search returns up to 10 chunks; hybrid uses the same two candidate lists for RRF.
- Unfiltered view: each strategy supplies up to 10 ranked chunks, deduplicated by corpus-relative document path before computing metrics at document K=3.
- Eligible view: semantic takes three chunks and keeps those with cosine similarity ≥ 0.45. Hybrid applies the same threshold during RRF before selecting three chunks, matching the production default policy. The keyword eligible view uses the analogous top-three threshold as an evaluation comparison.
- Keyword ranking uses the existing PostgreSQL full-text query with cosine-distance tie-breaking. Its unfiltered version retains keyword matches regardless of cosine similarity.
- Query embedding time is recorded separately. Hybrid retrieval time is the sum of the two measured searches and the measured fusion step. Queries run in dataset order after indexing, without cache flushing. Failed cases have an error and undefined scores; comparisons average the matched successful cases across strategies.

### Recorded results

The [comparison report](results/retrieval-comparison.md) and [raw JSON](results/retrieval-comparison.json) are the measured local run of all 15 cases. The isolated corpus contains 4 documents and 7 chunks embedded with Ollama. The 12 labelled cases contribute to the metrics. The 3 unanswerable cases have separate retrieval-presence analysis.

Semantic and hybrid achieved recall@3 of 1.0 in both views. Keyword search reached recall@3 of 0.167 and returned no chunks for 13 questions. The existing full-text query uses the full question; a read-only SQL check of eval-01 showed its many search terms combined with conjunctions, which helps explain the limited coverage. On this small corpus, the hybrid top-document lists matched semantic on all 15 cases in both views. The threshold preserved labelled recall but left eligible results for all 3 unanswerable questions in both semantic and hybrid retrieval. These are retrieval measurements on the fixed dataset.

## Local answer comparison

Phase 5.4 compares the existing recommendation service in two modes, without RAG and with semantic RAG. The same question is sent without history in both modes. The semantic mode uses the current evidence policy of three chunks and minimum cosine similarity 0.45. Both use the existing Ollama adapter, response schemas, citation-ID validation and bounded generation retry.

The runner reuses an indexed Phase 5.3 snapshot through a read-only connection to the evaluation database. Before generating, it verifies the dataset/corpus hashes, document UUIDs, chunk contents and counts, model identity and installed embedding-model digest. If the snapshot is unavailable or differs from the current corpus, prepare a new snapshot using the local retrieval runner.

With the evaluation database and local Ollama running and both `qwen3.5:4b` and `embeddinggemma:300m` installed, run from `backend/`:

```sh
.venv/bin/python -m evaluation.compare_answers --limit 6 --model qwen3.5:4b
```

Use `--corpus-report` to select a different saved retrieval snapshot and `--output` to retain separate comparison reports. The positive case limit is bounded by the dataset size; cases are selected round-robin across categories in dataset order. The initial six cases are eval-01, eval-10, eval-13, eval-02, eval-11 and eval-14, with two questions per category. The order of the two modes alternates across cases.

The JSON report records the raw and parsed response, whether the response schema is valid, whether the recommendation service accepted it, actual supplied evidence, provider attempts, end-to-end and component latencies, reported input/output/thinking tokens and any errors. The corresponding Markdown report presents the matched results and review material. Token fields absent from the provider remain null.

### Factual checks and human review

`answer_checks.py` defines corpus-grounded factual text markers for answerable cases, such as database names, versions, numeric targets and API fields. Each marker records matched or missing for a parsed response. Marker matches indicate textual presence and require semantic review to determine correctness, negation, attribution and completeness. Ambiguous and unanswerable cases have no required factual markers because clarifying or abstaining may be the correct behavior.

Use the 0–2 rubric included in each report to review the actual response against the labelled reference answer and, when applicable, the supplied passages.

| Dimension | What to review |
|---|---|
| Correctness | Whether the stated facts and response behavior match the reference |
| Faithfulness | Whether document claims are supported by the passages supplied to semantic RAG |
| Completeness | Whether the response covers the needed facts or appropriate clarification/abstention |
| Clarification | Whether an ambiguous question elicits the relevant missing distinction |
| Abstention | Whether an unanswerable question elicits acknowledgement of missing information and a request for it |

The human-review record contains null scores with explicit pending, unavailable or not-applicable status. Faithfulness is applicable to the RAG mode; clarification and abstention apply to their corresponding categories. A raw response with invalid structure can still be reviewed. A missing response has unavailable review status. The initial run uses no LLM judge.

### Recorded answer results

The [answer comparison report](results/answer-comparison.md) and [raw records](results/answer-comparison.json) contain the measured six-case run. All 12 generation attempts completed. No-RAG returned 5 schema-valid/accepted responses and semantic RAG returned 6. The no-RAG response to eval-10 reached the configured 1,000 output-token cap and returned incomplete JSON; both modes accepted responses on the other five questions. Reports were saved with the failure and the command exited 1.

Among the two paired accepted answerable questions, no-RAG matched 1 of 3 factual markers and semantic RAG matched 2 of 3. The latter still omitted the PostgreSQL 17 marker on eval-02 even though that version appeared in the supplied passage. Median end-to-end latency over the five paired accepted questions was 4,434.17 ms without RAG and 5,009.88 ms with semantic RAG. Median input/output tokens were 156/162 and 473/136, respectively. These are preliminary observations about structure, text-marker presence and cost in tokens/time; all human scores remain pending.

## Validate locally

From `backend/`, with the existing Python environment active:

```sh
python -c "from evaluation.dataset import load_dataset; print(len(load_dataset().cases))"
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_evaluation_dataset.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_evaluation_metrics.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_retrieval_comparison.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_answer_comparison.py
```

The dataset contains no model-generated labels. Automated validation and comparison tests use local files, predetermined rankings and mocked model/database dependencies. The local comparison commands are opt-in experiments.
