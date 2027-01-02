# DecisionForge — implementation progress

## Current checkpoint

- Baseline inspected: main, `74a7fd296017fee0ddb8f99e2ef90cc0db593714` (Add Harborline API and architecture specifications).
- **Latest completed step: 5.2 — retrieval evaluation metrics.** Verified with offline backend tests.
- Next planned step: 5.3 — semantic vs keyword vs hybrid retrieval comparison.
- The initial baseline documentation was prepared without tests, migrations, inference, seeding or deployment. Subsequent verification is recorded in the step log below.

Status meanings: **Implemented** = relevant code present in the inspected tree or previously user-reported work; **Verified** = specified checks actually run at a recorded revision; **Pending** = planned/needs evidence; **Not started** = no implementation expected yet. A historical check does not certify the current branch.

## Phase status

| Phase | Implementation status | Verification evidence / remaining checks |
|---|---|---|
| 0 Requirements | Design baseline | Initial specification/architecture now documented; not a separate code phase. |
| 1 Application skeleton | 1.1–1.7 implemented | User reported first deployment complete. Backend routes, service, frontend and tests present. Current Render not independently checked in this baseline. |
| 2 LLM integration | 2.1–2.8 implemented | Ollama/Gemini adapters, prompts, JSON output, history, logs, retry, bearer access and usage limits present; SDK exception fix and version pin present. Earlier review reported 40 passing tests then 45 in a temporary corrected copy; those are historical, not current suite counts. |
| 3 Model understanding | 3.1–3.6 implemented | Benchmark scripts/results, generated report and ADR committed. Earlier review regenerated report and recalculated metrics; quality assessment exploratory. Local default now qwen3.5:4b. |
| 4 RAG | 4.1–4.9.3 source implemented | Ingestion, retrieval, citation handling, local document APIs/UI, migrations, Gemini embedding quota, cloud seeding and configuration present. User reported setting up Render/Neon. Live deployed citations/current DB contents/full integration suite not independently verified by this documentation task. |
| 5 Evaluation | 5.1–5.2 implemented and verified | Four-file corpus, 15 cases, schema and loader, document-level metric helpers. Actual retrieval and generation evaluation pending. |
| 6 Decision engine | Not started | Pending Phase 5. |
| 7 Tool/agent orchestration | Not started | Pending Phase 6. |
| 8 Multi-agent/MCP | Not started | Pending Phase 7. |
| 9 Async/reliability/security | Not started | Pending Phase 8. |
| 10 CI/CD | Not started as a dedicated phase | Initial Git-based Render deployment exists; Docker currently used for local DB. |
| 11 Scaling/observability | Not started | Basic LLM latency/token logs and local benchmarks exist, not load-test results. |
| 12 Fine-tuning | Not started | Optional isolated experiment. |
| 13 Final review | Not started | Portfolio deliverables pending. |

## Completed implementation inventory

### Phase 1 (1.1–1.7)
- API health/recommendation, Pydantic models, service layer, dependency injection.
- Local frontend, typed fetch integration, CORS, errors, Git/Render deployment plan.
- Tests in backend/tests; current test totals must be rerun rather than assumed.

### Phase 2 (2.1–2.8)
- Two interchangeable real generation providers plus mock service; configurable timeouts and JSON structured responses.
- Client-side history limited to five submitted turns; provider-independent prompt construction.
- LLMResult metadata and application logs, SDK exception translation and one transient retry.
- Separate demo bearer access, request limits and generation budgets. SDK pin google-genai==3.12.0.

### Phase 3 (3.1–3.6)
Committed [model report](model-selection.md) and [ADR-001](adr/001-model-selection.md). Stored local benchmark results have 4/4 valid responses for each of qwen3.5:4b, llama3.2:latest, qwen3.5:latest and llama3.1:8b; median latencies in milliseconds are 6704.275, 5118.52, 11305.275 and 8100.46 respectively. These are small schema-validity benchmarks, not conclusive correctness tests. The provider comparison records one local and one Gemini case; it is not a statistically robust comparison. No new benchmark was executed here.

### Phase 4 (4.1–4.9.3)
- Ingestion, three chunking strategies, local/hosted embedding adapters and batch validation.
- SQL migrations, repository, exact vector similarity, English full-text search and RRF hybrid ranking.
- RAG context building, threshold and source ID resolution; recommendation API/UI citations.
- Feature-gated local upload and list endpoints with DocumentManager.
- Hosted RAG wiring, separate Gemini embedding generation budget, seed script and Neon/Render setup instructions. Hosted uploads intentionally off.

### Baseline evaluation corpus candidates
- knowledge/architecture-guidelines.md: concise technology guidance; sole file currently used by existing cloud seed script.
- samples/harborline-product-spec.md: business rules and acceptance criteria.
- samples/harborline-api-spec.md: interface behavior, idempotency and errors.
- samples/harborline-architecture-spec.md: architecture, outbox and operational targets.

These paths are relative to docs/. All four are listed in the Phase 5.1 corpus manifest. Samples are repository files, not verified indexed records. Later experiments must prepare an isolated local corpus.

## Phase 5 tracker

| Step | Deliverable | Status |
|---|---|---|
| 5.1 | Dataset schema, loader/tests, 15 grounded cases/corpus definition | Implemented and verified (offline) |
| 5.2 | Retrieval metric helpers and tests | Implemented and verified (offline) |
| 5.3 | Comparison runner and actual retrieval measurements | Pending — next |
| 5.4 | Answer correctness and faithfulness | Pending |
| 5.5 | Citation accuracy, unsupported claims and abstention | Pending |
| 5.6 | Configuration experiments and analysis | Pending |
| 5.7 | Reproducible report and ADR | Pending |

## Open limitations / technical debt (do not fix ahead of requested phase)
- Verify live Render and Neon (only authorized smoke tests, not load tests); verify external quotas independently.
- Improve process-local limits before multiple instances; asynchronous indexing, dedupe/idempotency, isolation and authorization are future work.
- Evaluate exact retrieval, thresholds, chunking, history-aware retrieval, citation support and weak evidence; current behavior is a baseline.
- Audit secret placeholders: example files must not contain real tokens. If a real token was committed, rotate it; do not copy actual secret values into documentation or reports.
- The backend mock suite passed at Step 5.2. The opt-in database integration test and live deployment remain unverified.

## Step log

### Phase 5.1 — Evaluation dataset and framework

- Status: Implemented and verified offline on the baseline revision plus Step 5.1 changes.
- Added [dataset.json](../backend/evaluation/dataset.json) with a four-document manifest and 15 manually grounded cases (9 answerable, 3 ambiguous, 3 unanswerable). Reviewed expected responses against the source specifications.
- Added `EvaluationCase`, `Evidence`, `EvaluationDataset` and `load_dataset` in a standalone evaluation package. The loader validates required fields, unique IDs and corpus paths, category/behavior consistency, evidence requirements, declared sources, real corpus files and verbatim passages.
- Files added: `backend/evaluation/__init__.py`, `backend/evaluation/dataset.py`, `backend/evaluation/dataset.json`, `backend/evaluation/README.md`, `backend/tests/test_evaluation_dataset.py`.
- Documentation updated: `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests (from `backend/`, using the existing virtual environment):
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_evaluation_dataset.py` — 31 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 106 passed, 1 skipped (opt-in `test_save_document`; test database intentionally unset).
- Local integration / hosted checks: none. Frontend build/lint not required because no frontend code changed.
- LLM/embedding calls: zero. No indexing, database mutation or deployment.
- Trade-offs: document-relative paths provide stable relevance labels across future chunking experiments. Deriving unique relevant sources from labelled passages avoids maintaining duplicate labels. Exact passage checks confirm provenance; manual review establishes semantic support, ambiguity and corpus-specific missing information. The small dataset is an exploratory baseline.
- Concepts added: ground truth, corpus manifest, answerability, evidence labels, dataset validation and document-level identity.
- Next step: 5.2 — implement retrieval metric helpers and tests.

### Phase 5.2 — Retrieval evaluation metrics

- Status: Implemented and verified offline on commit `6571c6d` plus Step 5.2 changes.
- Added pure document-level Precision@K, Recall@K, per-case hit and reciprocal rank, Hit Rate@K and MRR@K helpers in `backend/evaluation/metrics.py`. Added `summarize_metrics` for supplied rankings using `EvaluationCase.relevant_sources`.
- Document paths are deduplicated in first-occurrence order before applying K. Precision divides by K, recall by all distinct relevant documents. Hit rate and MRR average labelled cases, including zero scores for missed hits. Mean precision and recall use the same set of labelled cases.
- Cases without relevance labels have undefined scores (`None`), are excluded from means and are listed by ID in the summary. If all cases lack labels, aggregate scores are `None`. K must be a positive integer.
- Files added: `backend/evaluation/metrics.py`, `backend/tests/test_evaluation_metrics.py`.
- Documentation updated: `backend/evaluation/README.md`, `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests (from `backend/`, using the existing virtual environment):
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_evaluation_metrics.py` — 45 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 151 passed, 1 skipped (opt-in `test_save_document`; test database intentionally unset).
- Local integration / hosted checks: none. Frontend build/lint not required because no frontend code changed.
- LLM, embedding and database calls: zero. No indexing, deployment or live retrieval.
- Trade-offs: pure functions share document-ranking rules and can score any supplied ranking independently of its retrieval strategy. Fixed K penalizes short result lists consistently. Document-level scoring measures whether the right source was retrieved; it cannot establish that a specific passage was retrieved or cited correctly.
- Concepts added: Precision@K, Recall@K, Hit Rate@K, reciprocal rank, MRR@K, macro averages, ordered deduplication, undefined metrics and document-level versus chunk-level relevance.
- Limitations: verified with predetermined rankings, including dataset case labels. Retrieval quality and configuration comparisons remain pending.
- Next step: 5.3 — prepare the isolated corpus and compare retrieval strategies.

## Step log format (add one entry per implementation)
- Phase/step:
- Status (implemented/verified/blocked):
- What changed and why:
- Files changed:
- Tests/build/lint command(s) and actual result(s), including skipped tests:
- Local integration / hosted checks (if authorized):
- LLM/embedding calls, if any:
- Decision/ADR or trade-offs:
- Limitations / follow-up:
- Concepts added:
- Next step:

Keep a historical record. For a failed or partial check, document it, preserve tests and do not characterize the step as verified.
