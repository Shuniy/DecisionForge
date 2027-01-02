# RAG evaluation dataset

Phase 5.1 provides a manually labelled dataset for offline evaluation. It is independent of the recommendation application and uses the existing Pydantic dependency.

Phase 5 is complete through Step 5.7. See the [consolidated evaluation report](../../docs/rag-evaluation.md) for measurements, reproduction and verification instructions, and the [proposed retrieval strategy ADR](../../docs/adr/002-retrieval-strategy.md) for the recommended production-compatible and experimental settings. Semantic human review remains pending.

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

## Offline citation and claim evaluation

Phase 5.5 uses the saved Phase 5.4 answer report and the existing dataset labels. It verifies the saved dataset and corpus hashes, case labels and source mapping. Run from `backend/`:

```sh
.venv/bin/python -m evaluation.evaluate_citations
```

The default input is `evaluation/results/answer-comparison.json`. Use `--input` and `--output` for other saved runs and separate report paths. The command generates JSON and Markdown using local files only.

### Deterministic checks

| Check | Definition |
|---|---|
| Citation identity validity | Distinct requested IDs present in the current supplied evidence / all distinct requested IDs |
| Accepted citation metadata | Compare enriched citations with those reconstructed by the existing request-scoped citation resolver |
| Labelled citation precision | Distinct validly cited documents with relevance labels / distinct validly cited documents |
| Labelled document coverage | Distinct labelled documents cited / all distinct labelled documents |
| Supplied/cited reference passage coverage | Labelled reference passages fully contained in an individual supplied/cited excerpt of the same source / all labelled reference passages |

Document and passage metrics use accepted RAG responses with relevance labels. The aggregate fractions sum per-question numerators and denominators. Citation identity includes inspectable rejected attempts. Empty lists have undefined precision/identity ratios and zero labelled coverage; missing or malformed citation fields are recorded separately. No-RAG and unanswerable cases have undefined label-based ratios. Reference containment normalizes whitespace.

The evaluator also records prose source-ID mentions outside the structured citation list, missing citations, off-label evidence, unavailable context and lexical clarification/abstention cues. Cues and diagnostic flags identify review targets. In the labelled corpus, a relevant document or an exact reference passage can still fail to support a particular answer claim.

### Semantic review

The JSON includes the actual responses, supplied excerpts, reference passages, sentence-sized claim review candidates and pending review fields for claim support, claim citation coverage, unsupported claims, abstention and clarification. Split candidate units into atomic factual claims as needed. Review whether the claims are supported by the supplied and cited passages, which claims lack support, whether the response acknowledges unavailable facts, and whether it asks the relevant clarifying question. Use the Phase 5.4 rubric for abstention and clarification. No semantic scores or hallucination counts are assigned mechanically.

### Recorded citation results

The [citation evaluation report](results/citation-evaluation.md) and [raw offline evaluation](results/citation-evaluation.json) cover the six saved questions in both modes. Semantic RAG had 5/5 valid requested IDs and matching enriched metadata for all six accepted responses. On the four labelled cases, citation precision was 4/4, document coverage 4/6 and exact cited reference-passage coverage 4/6; all 6/6 labelled documents and reference passages were supplied.

The ambiguous eval-10 response contained S3 and S2 references in prose but returned an empty structured citation list. Eval-14 cited S1 despite having no relevance labels and had no detected abstention cue. Among parsed unanswerable responses, abstention cues were present in 2/2 no-RAG responses and 1/2 RAG responses. Clarification cues were present in 1/1 parsed no-RAG ambiguous responses (one invalid response unavailable) and 0/2 RAG responses. Semantic adequacy and unsupported-claim counts remain pending.

Mocked regressions exercise fabricated IDs, missing/empty citation lists, off-label and insufficient evidence, ambiguous inputs and document-instruction injection. The injection test checks that retrieved instructions stay in the evidence payload, that the existing system instruction treats them as untrusted, and that the backend rejects an unknown ID from the controlled model output. Real model resistance and the semantic success of abstention are unverified.

## Retrieval configuration experiments

Phase 5.6 runs a one-parameter-at-a-time sweep on the same four corpus files and 15 questions. The baseline matches the current local configuration, hybrid retrieval with fixed 800-character chunks, 100-character overlap, top-K 3, candidate K 10 and threshold 0.45. The application source still defaults to semantic retrieval unless the environment selects hybrid.

With the isolated evaluation database and Ollama embedding model running, use the verified Phase 5.3 snapshot from `backend/`:

```sh
.venv/bin/python -m evaluation.sweep_configuration
```

Use `--corpus-report` to select a compatible saved baseline snapshot and `--output` to retain reports from another run. The runner verifies and opens the baseline snapshot read-only, then uses the existing ingestion, configurable chunking, embedding and repository functions to index each distinct changed chunk configuration into a new evaluation schema. Retrieval-only changes reuse the corresponding schema. Each question is embedded once and the resulting vector is reused across all configurations. Search order rotates by question to reduce fixed ordering effects.

The 13 configurations include the baseline, chunk sizes 400 and 1200, overlaps 0 and 200, paragraph chunks (compared with the fixed zero-overlap control), top-K 2 and 5, candidate K 3 and 5, thresholds 0.35 and 0.60, and the semantic retrieval control. Metrics use document K=3 throughout, independently of the selected evidence chunk cap. Context size sums selected excerpt characters after the existing 800-character cap; the report also retains raw chunk size, empty-evidence frequency and exact reference-passage coverage. Top-K 5 is an offline retrieval experiment because the current application supports up to three evidence chunks and citation IDs.

### Recorded configuration results

The [configuration report](results/configuration-comparison.md) and [raw records](results/configuration-comparison.json) contain all 195 matched comparisons (13 settings × 15 questions), with no retrieval failures. One baseline schema was reused and five new isolated schemas were indexed, using 20 document embedding batches and 15 query embedding calls.

- Top-K 5 preserved baseline document recall and MRR and increased complete reference-passage coverage from 14/17 to 16/17, with mean context increasing from 1,773.3 to 1,970.9 characters. It recovered missing reference passages in eval-04 and eval-12, while eval-09 remained incomplete. This is the proposed setting for further offline evaluation.
- Within the current application budgets, semantic retrieval at threshold 0.45 and the unchanged 800/100 chunk configuration preserved all measured baseline quality and context metrics, with median retrieval latency of 11.66 ms versus 22.31 ms for hybrid.
- The 0.60 threshold reduced mean context to 607.5 characters and left two unanswerable cases without evidence, but recall fell to 0.625 and three labelled cases also lost all evidence. The 0.35 threshold increased mean context to 2,199.9 characters without adding reference coverage.
- Candidate K 3 and 5 matched the baseline quality and context on this small corpus. The 400-character chunks reduced context but lost recall and reference coverage; 1200-character chunks increased MRR but lost reference coverage after the 800-character excerpt cap.

The same 15 questions are used for tuning and evaluation. There is no held-out set, and the measurements are exploratory. Empty evidence on an unanswerable question is a retrieval signal, not a measured abstention outcome. No generation was performed in this experiment. The Phase 5.4 report contains the separate with/without-RAG generation baseline.

## Validate locally

From `backend/`, with the existing Python environment active:

```sh
python -c "from evaluation.dataset import load_dataset; print(len(load_dataset().cases))"
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_evaluation_dataset.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_evaluation_metrics.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_retrieval_comparison.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_answer_comparison.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_citation_evaluation.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_configuration_sweep.py
```

The dataset contains no model-generated labels. Automated validation and comparison tests use local files, predetermined rankings and mocked model/database dependencies. The local comparison commands are opt-in experiments.
