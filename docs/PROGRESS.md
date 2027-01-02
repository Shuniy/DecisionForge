# DecisionForge — implementation progress

## Current checkpoint

- Baseline inspected: main, `74a7fd296017fee0ddb8f99e2ef90cc0db593714` (Add Harborline API and architecture specifications).
- **Phase 5 complete through Step 5.7 — [consolidated RAG evaluation report](rag-evaluation.md) and [proposed retrieval ADR](adr/002-retrieval-strategy.md).** Saved artifacts verified offline, and evaluation/backend tests passed. Human semantic review, independent evaluation and hosted validation remain pending.
- **Phase 6.1–6.4 — decision request schemas, deterministic scoring, LLM-assisted extraction and sensitivity analysis implemented and verified offline.**
- Next planned step: 6.5 — ADR schema and generator.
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
| 5 Evaluation | 5.1–5.7 complete and verified | Measured local retrieval, six matched generation cases, citation checks, 13-setting sweep, consolidated report and proposed ADR. One invalid generated response retained; human semantic review and independent evaluation pending. |
| 6 Decision engine | 6.1–6.4 implemented and verified offline | Request schemas, scoring, extraction with grounded inputs and clarification, and scenario-based sensitivity analysis. Live extraction and ADR generation pending. |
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

These paths are relative to docs/. All four are listed in the Phase 5.1 corpus manifest and verified indexed in the isolated Phase 5.3 evaluation database. Hosted index contents remain unverified.

## Phase 5 tracker

| Step | Deliverable | Status |
|---|---|---|
| 5.1 | Dataset schema, loader/tests, 15 grounded cases/corpus definition | Implemented and verified (offline) |
| 5.2 | Retrieval metric helpers and tests | Implemented and verified (offline) |
| 5.3 | Comparison runner and actual retrieval measurements | Implemented and verified (offline tests + local retrieval run) |
| 5.4 | Answer correctness and faithfulness | Implemented; offline tests passed and six-case local baseline recorded; human review pending |
| 5.5 | Citation accuracy, unsupported claims and abstention | Implemented and verified offline; semantic review pending |
| 5.6 | Configuration experiments and analysis | Implemented and verified (offline tests + local retrieval sweep) |
| 5.7 | Reproducible report and ADR | Implemented and verified offline; phase complete, ADR proposed |

## Open limitations / technical debt (do not fix ahead of requested phase)
- Verify live Render and Neon (only authorized smoke tests, not load tests); verify external quotas independently.
- Improve process-local limits before multiple instances; asynchronous indexing, dedupe/idempotency, isolation and authorization are future work.
- Evaluate exact retrieval, thresholds, chunking, history-aware retrieval, citation support and weak evidence; current behavior is a baseline.
- Audit secret placeholders: example files must not contain real tokens. If a real token was committed, rotate it; do not copy actual secret values into documentation or reports.
- The backend mock suite passed at Step 5.7, and Phase 5 saved measurements were verified offline. The earlier generation experiment recorded one invalid response and semantic review remains pending. The opt-in database integration test and live deployment remain unverified.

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

### Phase 5.3 — Semantic vs keyword vs hybrid retrieval comparison

- Status: Implemented and verified on commit `ca3b398` plus Step 5.3 changes, with mocked backend tests and real local retrieval.
- Added a dedicated evaluation Docker Compose project on `127.0.0.1:5434` with a separate volume and a fresh database schema per run. Applied existing migrations and reused `DocumentIndexingService` to index the four manifest files. Record SHA-256 hashes, document UUIDs, corpus-relative paths, chunk counts and model identity per run.
- The comparison uses one Ollama query vector for each question, two existing repository searches at candidate K=10 and existing RRF. Unfiltered rankings are compared at document K=3 separately from production-default eligibility (three chunks, threshold 0.45; analogous keyword eligibility for comparison). The report includes per-case metrics, raw chunk rankings and cosine scores, matched-case aggregates, timing and failures.
- Files added: `backend/evaluation/compose.yaml`, `backend/evaluation/corpus.py`, `backend/evaluation/comparison.py`, `backend/evaluation/compare_retrieval.py`, `backend/tests/test_retrieval_comparison.py`, `backend/evaluation/results/retrieval-comparison.json`, `backend/evaluation/results/retrieval-comparison.md`.
- Documentation updated: `backend/evaluation/README.md`, `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests (from `backend/`, using the existing virtual environment):
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_retrieval_comparison.py` — 8 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 159 passed, 1 skipped (opt-in `test_save_document`; test database intentionally unset).
- Real local commands/results:
  - From `backend/evaluation/`: `docker compose --env-file .env -f compose.yaml up -d --wait` — dedicated evaluation container healthy.
  - From `backend/`: `.venv/bin/python -m evaluation.compare_retrieval` — exit 0, both reports generated, 15/15 matched cases and zero retrieval errors.
  - Read-only SQL verification in `decisionforge_evaluation`, schema `evaluation_631da5e1473e4192a98d78f18c3aab6f`: 4 distinct documents, 7 chunks, 1 embedding model, PostgreSQL 17.12 and pgvector 1.0.0. An eval-01 `websearch_to_tsquery('english', ...)` check confirmed conjunctions between query terms.
  - Model `ollama:embeddinggemma:300m:768:retrieval-v1` (digest recorded in report). Model initially unloaded, loaded before query loop. Median query embedding time 19.198 ms. Four document embedding batches and 15 query embedding calls completed, zero embedding failures. LLM generation and Gemini calls: zero.
- Measured document-level macro scores (12 labelled cases, three no-relevance cases separately): semantic and hybrid precision@3 0.417, recall@3 1.000, hit rate@3 1.000, MRR@3 0.917 in both views. Keyword precision@3 0.056, recall@3 0.167, hit rate@3 0.167, MRR@3 0.167 in both views. Unfiltered median retrieval time: semantic 16.562 ms, keyword 15.707 ms, hybrid 32.335 ms (sum of two measured searches and fusion).
- Reports: [readable comparison](../backend/evaluation/results/retrieval-comparison.md) and [raw JSON](../backend/evaluation/results/retrieval-comparison.json). Keyword returned no chunks for 13 of 15 queries. Hybrid matched semantic top-document order in both views for all cases. Semantic and hybrid retained eligible evidence for all three unanswerable cases. No runtime configuration decision is made from this small experiment.
- Verified recorded corpus/dataset hashes and embedding identity, 15 matched case records, 19 embedding call counts, aggregate recomputation from raw records, and exact Markdown regeneration from the saved JSON without further provider calls.
- Trade-offs: separate schemas allow repeated experiments without overwriting previously indexed evaluation data. Reusing vectors and search lists controls input variation. The production three-chunk cap is distinct from document-level metric K. Keyword ranks use the existing full-text SQL and cosine-distance tie-breaking. Hybrid cost is derived from shared sequential measurements.
- Limitations: four documents/seven chunks and one run, uncontrolled database caches, fixed sequential order, document labels only. The latency figures are local exploratory observations. No hosted checks, generation evaluation or configuration sweep. Frontend build/lint not required.
- Concepts added: isolated fixture database/schema, controlled matched comparisons, shared query embeddings, candidate retrieval vs evidence eligibility, lexical matching behavior, rank fusion, failure-aware aggregation, corpus hashes and component latency.
- Next step: 5.4 — answer correctness and faithfulness.

### Phase 5.4 — Answer correctness and faithfulness

- Status: Implemented on commit `ca9786b` plus Step 5.4 changes. Offline tests passed. The initial six-case local run recorded all generation attempts, with one invalid response. Human-review semantic scores are pending.
- Reused the Step 5.3 evaluation snapshot through a read-only database connection after checking the dataset/corpus hashes, embedding identity and digest, actual chunk contents, document IDs, counts and vector dimensions. No indexing or database mutation.
- Added an evaluation-only comparison runner that observes the existing `RecommendationService`, `RAGService` and Ollama provider without changing application behavior. It records raw and parsed responses, accepted responses, supplied excerpts and source paths, schema validity, translated failures, generation/retrieval latency and provider token metadata.
- Added deterministic factual-marker checks for all nine answerable cases and a 0–2 human-review rubric covering correctness, faithfulness, completeness, clarification and abstention. Marker presence is measured separately; human scores remain null/pending for applicable dimensions. Faithfulness applies to RAG, clarification to ambiguous cases, abstention to unanswerable cases.
- The limit is configurable and case selection is round-robin by category in dataset order. Initial six cases: eval-01, eval-10, eval-13, eval-02, eval-11, eval-14 (two per category), alternating which mode runs first. Semantic RAG uses the production defaults, up to three evidence chunks with similarity ≥ 0.45.
- Files added: `backend/evaluation/answer_checks.py`, `backend/evaluation/answer_comparison.py`, `backend/evaluation/compare_answers.py`, `backend/tests/test_answer_comparison.py`, `backend/evaluation/results/answer-comparison.json`, `backend/evaluation/results/answer-comparison.md`.
- Files updated: `backend/evaluation/corpus.py` (evaluation snapshot verifier), `backend/evaluation/README.md`, `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests (from `backend/`, existing virtual environment):
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_answer_comparison.py` — 14 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 173 passed, 1 skipped (opt-in `test_save_document`; test database intentionally unset).
- Real local run (from `backend/`): `.venv/bin/python -m evaluation.compare_answers --limit 6 --model qwen3.5:4b` — reports saved, exit 1 due to the recorded no-RAG invalid response on eval-10. That response used all 1,000 output tokens and returned incomplete JSON. The existing service rejected it; no invalid-response retry was performed.
- Local generation: 12 Ollama generation calls, 6 semantic query embedding attempts, 0 re-indexing calls, 0 Gemini calls. The generation and embedding digests and verified snapshot schema are recorded in the report. Both models were unloaded before the run.
- Measured results: no-RAG 5/6 schema-valid and accepted, semantic RAG 6/6 schema-valid and accepted. Five paired accepted cases for time/token comparison. On the two paired accepted answerable cases, no-RAG matched 1/3 factual markers and semantic RAG matched 2/3; the RAG response to eval-02 omitted the PostgreSQL 17 marker despite its presence in supplied evidence. No-RAG median total latency 4,434.17 ms, median input/output tokens 156/162. Semantic RAG median total latency 5,009.88 ms, median input/output tokens 473/136.
- Reports: [readable answer comparison and rubric](../backend/evaluation/results/answer-comparison.md) and [raw per-case records](../backend/evaluation/results/answer-comparison.json). Verified dataset/snapshot hashes, six matched question records, twelve model attempts, pending review scores, recomputed aggregate and reproducible Markdown rendering without further provider calls.
- Trade-offs and limitations: The paired design reflects application behavior including its RAG instructions and schema. Deterministic marker presence can miss equivalent wording and match unsupported or negated claims. The dataset and single run are small, with uncontrolled warm-up effects and no semantic grade or LLM judge. The invalid response remains a measured failure, excluded only from paired accepted latency/token summaries; raw output retained. Frontend build/lint not required. Hosted verification pending.
- Concepts added: matched no-RAG/RAG generation, read-only corpus reuse, structured schema validity vs acceptance, deterministic text-marker checks, manual semantic rubric, pending/not-applicable scores, paired accepted summaries, token/context and latency comparison.
- Next step: 5.5 — citation accuracy and hallucination evaluation.

### Phase 5.5 — Citation accuracy and hallucination evaluation

- Status: Implemented and verified offline on commit `71e9df4` plus Step 5.5 changes. Deterministic metrics recomputed from the saved six-case answer report; semantic judgments remain pending.
- The evaluator checks saved dataset/corpus hashes, case labels and source UUID/path mapping. It measures distinct request-scoped citation IDs, duplicate IDs, enriched metadata resolution using the existing `RAGContext` resolver, labelled document precision/coverage and normalized exact reference-passage coverage in supplied/cited excerpts. Empty, missing, invalid and unavailable citation fields are separate statuses. Label-based metrics are undefined for unanswerable or no-RAG responses.
- Added prose source-ID diagnostics, lexical abstention/clarification cues, flags for absent/off-label citations and evidence gaps, and claim review candidates with pending claim support, claim citation coverage, unsupported counts and category-specific human-review fields. Textual indicators and reference containment are deterministic; semantic judgments are null.
- Files added: `backend/evaluation/citation_checks.py`, `backend/evaluation/evaluate_citations.py`, `backend/tests/test_citation_evaluation.py`, `backend/evaluation/results/citation-evaluation.json`, `backend/evaluation/results/citation-evaluation.md`.
- Documentation updated: `backend/evaluation/README.md`, `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Regression coverage: fabricated IDs rejected by the existing service; missing vs empty lists; duplicate sources; irrelevant or insufficient evidence; relevant document with missing passage; unsupported claim review pending even with exact reference coverage; accepted metadata mismatch; ambiguous and unanswerable questions; no-RAG and invalid responses; document instructions retained in untrusted evidence with unknown citation rejection; mismatched saved labels/provenance.
- Tests (from `backend/`, existing virtual environment):
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_citation_evaluation.py` — 17 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 190 passed, 1 skipped (opt-in `test_save_document`; test database intentionally unset).
- Offline report command (from `backend/`): `.venv/bin/python -m evaluation.evaluate_citations` — exit 0, both reports written from the saved Phase 5.4 JSON. Source report hash and configuration recorded. LLM, embedding, and database calls: zero.
- Measured results (semantic RAG): 5/5 valid distinct requested citation IDs across the six cases, 6/6 accepted enriched citation lists matched current evidence (including empty lists). Across four labelled accepted responses, micro citation document precision 4/4 (1.000), document coverage 4/6 (0.667), supplied document and exact passage coverage 6/6 (1.000), cited exact passage coverage 4/6 (0.667). Two unanswerable questions excluded from label-based denominators.
- Diagnostic observations: eval-10 contained prose references S3 and S2 but an empty structured citation list; eval-14 cited S1 with no relevance labels. Both unanswerable RAG questions had supplied evidence. Lexical abstention cues: 2/2 parsed no-RAG and 1/2 RAG unanswerable responses; clarification cues: 1/1 parsed no-RAG (one invalid output unavailable) and 0/2 RAG ambiguous responses. These counts are textual indicators; all applicable semantic scores remain pending.
- Reports: [citation comparison and review worksheet](../backend/evaluation/results/citation-evaluation.md), [raw evaluation JSON](../backend/evaluation/results/citation-evaluation.json). The earlier invalid no-RAG response is retained.
- Trade-offs and limitations: The evaluator uses labelled-document and exact-passage coverage as deterministic proxies, preserving the distinction from claim-level support and citation coverage. An empty citation list may be appropriate when no factual claim requires support. Sentence-sized review units require manual decomposition and grading. The mocked injection regression verifies the prompt trust boundary and request-scoped ID checks, not real model resistance. No new generation or hosted verification, and no application behavior changes. Frontend build/lint not required.
- Concepts added: citation identity vs semantic support, distinct document precision/coverage, exact reference-passage containment, structured vs prose citation references, corpus-relative unanswerability, claim citation coverage and unsupported-claim review, lexical cues vs abstention adequacy, document prompt-injection regression boundaries.
- Next step: 5.6 — configuration experiments.

### Phase 5.6 — Configuration experiments

- Status: Implemented and verified on commit `fcb266a` plus Step 5.6 changes. All 13 settings completed all 15 questions (195 matched comparisons) in the isolated local database with Ollama embeddings and no retrieval errors.
- Baseline: current local `RAG_RETRIEVAL_STRATEGY=hybrid` and `RAG_MIN_SIMILARITY=0.45` settings, fixed 800-character chunks with overlap 100, top-K 3, candidate K 10. Checked only the relevant local configuration fields. The production source defaults and deployment configuration remain unchanged.
- Added one-parameter comparisons for fixed chunk sizes 400/1200, overlaps 0/200, paragraph strategy against the fixed zero-overlap control, top-K 2/5, candidate K 3/5, thresholds 0.35/0.60, and the semantic strategy control. Document metrics remain at K=3 for fair comparison; context measures selected excerpt characters with the existing 800-character excerpt cap.
- Reused the verified Step 5.3 baseline schema read-only. Created five isolated schemas for distinct changed chunk configurations using existing ingestion, chunking, embedding, migrations and persistence functions. All retrieval-only variants reused the baseline schema. Each of the 15 queries was embedded once and reused across settings. Retrieval ran in rotating configuration order per question.
- Files added: `backend/evaluation/configuration.py`, `backend/evaluation/sweep_configuration.py`, `backend/tests/test_configuration_sweep.py`, `backend/evaluation/results/configuration-comparison.json`, `backend/evaluation/results/configuration-comparison.md`.
- Documentation updated: `backend/evaluation/README.md`, `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests (from `backend/`, existing virtual environment):
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_configuration_sweep.py` — 16 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 206 passed, 1 skipped (opt-in `test_save_document`; test database intentionally unset).
- Real local sweep (from `backend/`): `.venv/bin/python -m evaluation.sweep_configuration` — exit 0; JSON and Markdown reports generated. Six total corpus schemas (one reused, five new). 20 document embedding batches and 15 query embedding attempts with no failures; LLM generation and Gemini calls: zero. Source/model/dataset hashes and schema IDs recorded in JSON.
- Measured baseline: precision@3 0.417, recall@3 1.000, MRR@3 0.917, exact reference-passage coverage 14/17, median retrieval 22.31 ms, mean context 1,773.3 characters; zero empty-evidence cases, evidence supplied on all three unanswerable questions.
- Top-K 5 retained precision/recall/MRR and improved exact passage coverage to 16/17, recovering reference passages for eval-04 and eval-12. Mean context increased to 1,970.9 characters; median retrieval 22.78 ms. Recommended for further offline evaluation using the measured quality/context rule; it exceeds the current application's three-chunk/citation cap.
- Within the current application contract, the tested semantic 800/100, top-K 3, threshold 0.45 configuration matched baseline document metrics, passage coverage, mean context and empty-evidence counts, with median retrieval 11.66 ms. Candidate K 3 and 5 matched baseline quality and context but showed no median latency improvement in this tiny corpus.
- Additional trade-offs: 400-character chunks reduced mean context to 921.6 but recall fell to 0.875 and exact passage coverage to 10/17. 1200-character chunks reached MRR 1.000 with exact coverage 13/17 after clipping. Paragraph chunks reduced context versus fixed zero overlap but recall fell to 0.917. Threshold 0.35 increased context to 2,199.9 characters with unchanged coverage; 0.60 reduced context to 607.5 and unanswerable evidence from 3 to 1 while labelled recall fell to 0.625, with five total empty-evidence cases (three labelled). No threshold calibration claim.
- Reports: [configuration comparison](../backend/evaluation/results/configuration-comparison.md), [raw JSON](../backend/evaluation/results/configuration-comparison.json). Verified hashes/model identity and 195 recorded comparisons, 35 embedding call counts, aggregate recomputation and report regeneration from saved measurements without further provider calls.
- Limitations: all 15 questions are shared between tuning and evaluation, zero held-out cases. Four-document corpus, one sequential timing run, uncontrolled database caches. Context size is a character proxy, not measured generation tokens. Empty evidence measures retrieval behavior; semantic abstention and correctness remain unreviewed. No new long-context/no-RAG generation; prior Step 5.4 comparison remains available. No hosted checks or production default changes.
- Concepts added: one-factor-at-a-time sweep, controlled paragraph comparison, re-indexing by chunk configuration, shared query vectors, fixed document metric cutoff vs evidence budget, excerpt truncation, exact reference coverage, empty-evidence/recall trade-offs, context proxy, overlap between tuning and evaluation and exploratory configuration selection.
- Next step: 5.7 — reproducible evaluation report and ADR.

### Phase 5.7 — Evaluation report and retrieval ADR

- Status: Phase 5 implementation complete and Step 5.7 verified offline on commit `0522aad` plus documentation changes. Local Phase 5 experiments retain their recorded results and failure statuses; semantic human scores and independent evaluation remain pending.
- Added [RAG evaluation report](rag-evaluation.md), consolidating the dataset/corpus and artifact hashes, model identities, isolated environment, methodology and metric denominators, all measured retrieval/generation/citation/configuration results, failure observations and limitations. It includes offline verification commands and separately opt-in local experiment reproduction using the existing runners.
- Added [ADR-002](adr/002-retrieval-strategy.md) with Proposed status. Recommended production-compatible evaluation setting: exact semantic retrieval, fixed 800-character chunks with 100 overlap, top-K 3 and provisional threshold 0.45. In Step 5.6 it matched the hybrid baseline on measured document metrics, reference-passage coverage (14/17), context and empty-evidence counts; median retrieval was 11.66 ms versus 22.31 ms. Retain hybrid as an option. Top-K 5 remains an offline alternative (16/17 reference passages and +11.1% mean context), outside the current evidence/citation cap.
- Files added: `docs/rag-evaluation.md`, `docs/adr/002-retrieval-strategy.md`.
- Documentation updated: `backend/evaluation/README.md`, `docs/ROADMAP.md`, `docs/PROGRESS.md`, `docs/CONCEPTS.md`. No source or saved result artifacts changed.
- Verification (from `backend/`, existing virtual environment):
  - Ran the offline Python verification documented in [report section 8](rag-evaluation.md#8-reproduction-and-verification): dataset/corpus and linked artifact hashes, model identity, all four recomputed summaries, exact Markdown reproduction, pending semantic scores, recommendation and tuning/evaluation overlap all matched. Re-executed the documented block and checked local document links.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_evaluation_dataset.py tests/test_evaluation_metrics.py tests/test_retrieval_comparison.py tests/test_answer_comparison.py tests/test_citation_evaluation.py tests/test_configuration_sweep.py` — 131 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 206 passed, 1 skipped (opt-in database test `test_save_document`, database intentionally unset).
- Local integration / hosted checks: prior Phase 5 measured experiments are linked in the report. No new integration or hosted checks; frontend build/lint not required for documentation-only changes.
- LLM/embedding/database calls during Step 5.7: zero. No new dependencies or production settings changes.
- Trade-offs and limitations: same four-document corpus and 15 questions used for tuning/evaluation, no held-out set, small generation subset, one invalid no-RAG response and pending semantic claim/correctness/abstention review. Local latency is exploratory, and hosted provider model identities and threshold behavior require separate evidence. ADR adoption and deployment are separate decisions.
- Concepts added: artifact lineage and integrity verification, reproducible metric recomputation, consolidated experimental evidence, proposed architecture decision and acceptance criteria, production-compatible versus exploratory settings.
- Next step: 6.1 — decision request schemas.

### Phase 6.1 — Decision request schemas

- Implemented and verified offline on commit `6e9982f` plus Step 6.1 changes. The standalone `app.decision.schemas` module depends on Pydantic and the standard library.
- Added `DecisionRequest`, `Alternative`, `Criterion`, `CriterionValue`, `HardConstraint` and `Evidence` models. A request requires nonblank requirements, at least two alternatives and at least one criterion. Each criterion declares a unit or scale, an optimisation direction (`minimize` or `maximize`) and a finite nonnegative relative weight. At least one weight must be positive. Weights are preserved as supplied.
- Request-scoped identifiers are case-sensitive, consist of up to 64 ASCII letters, digits, hyphens or underscores, and start with a letter or digit. IDs are unique within each collection. Each alternative has exactly one value entry per declared criterion. An explicit `null` represents an unknown value, and `missing_criterion_values` identifies the affected alternative/criterion pairs. Missing entries, invalid numbers, duplicate entries and undeclared references are rejected.
- Hard constraints reference criteria and use numeric comparison operators and thresholds in the criterion's declared unit. Zero-weight criteria can still have hard constraints. Evidence entries contain a source and excerpt, and criterion values can reference multiple evidence IDs. Duplicate evidence references within a value are rejected. An empty evidence list records the absence of supplied support.
- Files added — `backend/app/decision/__init__.py`, `backend/app/decision/schemas.py`, `backend/tests/test_decision_schemas.py`.
- Documentation updated — `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests from `backend/`, using the existing virtual environment.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_decision_schemas.py` — 66 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 272 passed, 1 skipped (opt-in `test_save_document`, database intentionally unset).
- LLM, embedding and database calls — zero. Local integration and hosted checks were outside this step.
- Trade-offs and limitations — explicit nullable entries make data gaps visible and distinguish numeric zero from an unknown value. Numeric thresholds support quantitative hard constraints. Evidence references establish internal request consistency; assessing the source's authenticity and claim support requires further evidence and review. The schemas define inputs for later scoring and feasibility evaluation. Qualitative constraints and policy for handling unknowns during scoring remain future design work.
- Concepts added — decision requirements, alternatives, criteria and units, optimisation directions, relative weights, hard constraints, explicit unknown values, cross-model referential integrity and evidence traceability.
- Next step — 6.2, deterministic scoring, constraint evaluation and handling unknown values.

### Phase 6.2 — Deterministic decision scoring

- Implemented and verified offline on commit `629df58` plus Step 6.2 changes. Added the standalone `app.decision.scoring.score_decision(request: DecisionRequest) -> ScoringResult` function and typed result dataclasses. The function reuses the existing Pydantic request validation, including revalidation of edited request objects.
- Feasibility and missing-data policy. Every hard constraint compares the original criterion value against its threshold using the declared operator (`<`, `<=`, `==`, `>=`, `>`). A known violation excludes the alternative as `infeasible`. An unknown constraint value or unknown positively weighted criterion excludes it as `insufficient_information` when there is no known violation. All applicable reasons are returned, including both types when present. Mandatory constraints apply even to zero-weight criteria.
- An unconstrained zero-weight criterion may have an unknown value. Its raw and normalized values remain `None` and its contribution is zero because its weight is zero. Required values remain required even if a very small positive weight rounds to zero after normalization. Missing data is never imputed.
- Normalization bounds are the minimum (`m`) and maximum (`M`) of known values from the alternatives eligible for ranking, after both constraint and missing-value checks. For `M > m`, the benefit score for a criterion with value `x` is `(x - m) / (M - m)` when maximizing and `(M - x) / (M - m)` when minimizing. Both map better values towards 1 and worse values towards 0. When `M == m`, the normalized value is 0.5 for every known observation, including when there is only one eligible alternative. A criterion with no known eligible observations has undefined bounds (`None`).
- Normalized weights follow `w_i / sum(w)` using all declared criterion weights. A criterion contribution is the normalized value multiplied by its normalized weight. The sum gives a total score on the 0–1 scale. Scaling before summation and before subtracting opposite-sign extremes avoids overflow on finite inputs. Binary floating-point precision still applies.
- Alternatives are ordered by descending total score. Scores equal when rounded to 12 decimal places share a competition rank (e.g. 1, 1, 3), with tied alternatives displayed in ascending ID order. Returned totals and contributions retain their calculated precision. An empty eligible set yields no ranked alternatives, undefined bounds, normalized weights and the relevant exclusion reasons.
- `ScoringResult` returns ranked alternative IDs, ranks, totals, per-criterion original/normalized values, normalized weights and contributions, the `(minimum, maximum)` bounds by criterion ID, and excluded alternative IDs with status and individual reason codes, criterion/constraint IDs and explanatory messages. These IDs link back to the original decision request and its supplied evidence.
- Files added — `backend/app/decision/scoring.py`, `backend/tests/test_decision_scoring.py`.
- Documentation updated — `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests from `backend/`, using the existing virtual environment.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_decision_schemas.py tests/test_decision_scoring.py` — 89 passed (66 schema cases and 23 scoring cases).
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 295 passed, 1 skipped (opt-in `test_save_document`, database intentionally unset).
- LLM, embedding and database calls — zero. Local integration and hosted checks were outside this step. The scorer uses the standard library and existing schemas, with no new dependencies or application wiring.
- Trade-offs and limitations — min-max normalization makes criteria with different units comparable using observed ranges. The result is relative to the eligible alternatives and supplied weights. Adding/removing an alternative or resolving an unknown can change the bounds, scores and ranks. A single feasible alternative receives neutral constant-criterion scores. The method assumes comparable measurements within each criterion and linear trade-offs between weighted criteria. Numeric constraint checking and evidence references depend on the user-supplied values. Sensitivity analysis and the scoring architecture ADR remain scheduled for later steps.
- Concepts added — feasibility, hard constraints as eligibility gates, insufficient information, min-max normalization, benefit/cost directions, weight normalization, additive weighted scoring, constant criteria, competition ranking, numerical precision and candidate-dependent bounds.
- Next step — 6.3, LLM-assisted extraction and option descriptions with Pydantic validation and RAG evidence.

### Phase 6.3 — LLM-assisted decision extraction

- Implemented and verified offline on commit `862674a` plus Step 6.3 changes. `DecisionExtractionService(provider, generation_limiter=None, rag_service=None).extract(requirements: str)` is an internal entry point. It reuses `RecommendationRequest` for the current user text and optional `RAGService.build_context()` for retrieval. The existing `LLMProvider` protocol, structured JSON schema, `generate_with_retry()`, generation budgets and translated provider errors are reused.
- Added the intermediate Pydantic `DecisionExtraction` schema with requirements, alternatives, criteria, direction preferences, weights, constraints, measurements, source references, model suggestions and clarification questions. It accepts partial inputs with explicit nulls or absent measurement entries and validates identifier uniqueness, relationships, types and allowed enum values. Model-supplied scores are undeclared fields and are rejected.
- Provenance policy. A fact reference contains an exact quotation and source ID (`user` or a current retrieved source). The user supplies relative weights and optimisation directions. Proposed alternatives or criteria have null references, and suggested option descriptions and free-form suggestions are explicitly labelled as model output. The prompt excludes numerical estimates and citations in suggestion/question prose, and validation rejects standalone numeric tokens and bracketed source IDs there. Sourced definitions and units must appear in their quotes. Measurements identify their alternatives, and preferences identify their criteria.
- Numerical input policy. Each weight, constraint threshold and known measurement must copy a finite numeric literal from within its quoted passage, matched as a whole number token in the original source. The backend parses the literal and rejects invalid forms, unsupported float ranges and negative weights. Measurement and threshold quotes identify the declared unit, with a literal adjacent to its unit when several numbers appear in the quote. Weight quotations identify one distinct explicit numeric weight. Shorthand multipliers are rejected when they would otherwise be interpreted as unscaled numbers. The prompt asks for nulls when units conflict, data is ambiguous or values would require estimates, range selection or unit conversion. Qualitative preferences or equal-importance statements without numeric weights require clarification.
- Evidence validation resolves all referenced retrieved IDs with the existing request-scoped `RAGContext.resolve_citations()` and verifies quoted text against the exact current user text or retrieved excerpt before returning any result. Unavailable sources and quotations without matching current evidence are rejected, including citations when retrieval is disabled. Returned `SourceCitation` metadata comes from the backend. The converted decision includes user evidence separately and links measurements to the corresponding evidence ID. Retrieved requirement quotations are preserved with source labels.
- Clarification policy. Missing decision context, alternatives, criteria, units, explicit directions/weights, unresolved hard constraints, unconfirmed definitions or material criterion values produce deterministic questions alongside model-reported ambiguities. The service returns the partial extraction and valid citations with null decision/scoring results. Clarification covers mandatory or potentially/positively weighted measurements across the candidate set before ranking. An unconstrained zero-weight measurement can remain unknown; complete inputs with that gap are converted with a null criterion value.
- Complete extractions are converted to the existing `DecisionRequest` and passed directly to `score_decision()` for constraint evaluation, normalization, rankings and contributions. The service accepts current user text only. This prevents previous model responses from becoming automatically trusted facts. Invalid structured output or evidence raises `LLMError("invalid_response")`; existing bounded retry, limit and retrieval failure behavior is preserved.
- Files added — `backend/app/decision/extraction_schemas.py`, `backend/app/decision/extraction.py`, `backend/tests/test_decision_extraction.py`.
- Documentation updated — `docs/ARCHITECTURE.md`, `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests from `backend/`, using the existing virtual environment.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_decision_extraction.py` — 72 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 367 passed, 1 skipped (opt-in `test_save_document`, database intentionally unset).
- LLM, embedding and database calls — zero live calls. Mocked tests exercise complete extraction with and without RAG, source filtering/metadata, scorer reuse, missing material data, invalid schemas and provenance, provider errors, retry budgeting and retrieval failure. No new dependencies, routes, frontend changes or production configuration changes.
- Trade-offs and limitations — exact quotations, number-token checks and quoted context establish traceability and reject many unsupported inputs. Semantic association, omissions, relevance, truth, applicability of constraints, and sophisticated document instructions still require human review and evaluation. Conservative quotation/unit rules can ask for clarification on differently worded units or preferences. Live structured-output compatibility and quality on the configured models, including their existing output-token cap, remain unverified.
- Concepts added — extraction vs deterministic calculation, intermediate schema, source provenance, literal verification, explicit preferences, conservative clarification, structured output validation, request-scoped citations, and dependency injection across the extraction, retrieval and scoring boundaries.
- Next step — 6.4, sensitivity analysis.

### Phase 6.4 — Deterministic sensitivity analysis

- Implemented and verified offline on commit `2134f2a` plus Step 6.4 changes. The standalone `app.decision.sensitivity.analyze_sensitivity(request, scenarios)` function scores the validated `DecisionRequest` once as the baseline and delegates every scenario to the existing `score_decision()` function. Each scenario starts from a deep copy of the same baseline. The caller's request, scenarios and evidence remain intact.
- Scenario inputs use the existing identifier and numeric types. A `WeightScenario(id="lower-cost-weight", criterion_id="cost", weight=1)` replaces one absolute raw criterion weight. The scorer normalizes all weights again, with other raw weights preserved. A `ValueScenario(id="revised-cost", changes=[ValueChange(alternative_id="b", criterion_id="cost", value=5)])` contains one or more overrides in the criterion's declared units. The value may explicitly be `None` to explore missing information. Each value scenario applies its overrides together. Edited measurements have their old evidence references cleared in the hypothetical copy, preserving the distinction from sourced baseline facts.
- Scenario validation requires a nonempty batch, unique scenario IDs and unique alternative/criterion pairs within each value scenario. It rejects unknown references, invalid IDs, nonfinite values, negative weights, and mixed weight/value inputs. The existing decision schema also rejects a scenario that makes all weights zero. Scenarios with unchanged values or weights can serve as controls.
- `SensitivityResult` returns the baseline `ScoringResult` and one `ScenarioComparison` per scenario with its full scoring result, comparisons for every alternative, tied-rank groups, top-ranked IDs and changed normalization-bound criterion IDs. Alternative outcomes distinguish `ranked` (feasible and scorable), `infeasible` and `insufficient_information`. Exclusion reasons remain in the respective scorer results.
- Score change is scenario score minus baseline score. Rank change is scenario rank minus baseline rank, so a positive rank change means worse placement and a negative change means improved placement. Both changes are undefined (`None`) if either outcome is excluded. A feasibility change records any transition among the three outcome statuses. Ties are grouped by the scorer's existing competition ranks, including its 12-decimal ranking precision.
- Top-ranked stability compares the entire set of alternatives with rank 1 in each scenario to the baseline set. Losing or gaining a tied winner counts as a change. The aggregate `top_ranked_stability` is the fraction of supplied scenarios preserving that set. If the baseline has a winner and a scenario has none, that scenario is unstable. If the baseline has no rankable alternative, stability is undefined. The fraction describes the selected deterministic scenarios and does not estimate a probability of winning.
- Normalization policy. Every scenario recalculates min-max bounds from its eligible alternatives using the existing scorer. Baseline and scenario bounds are retained, with `changed_bounds` identifying criteria whose bounds differ (including undefined bounds). Score differences are relative to the new comparison set and preferences. For example, the test baseline minimizes cost with weight 3 and maximizes throughput with weight 1. Alternative A has cost 10 and throughput 10, B has cost 20 and throughput 30, C has cost 15 and throughput 20. Replacing B's cost with 5 changes the cost bounds from `(10, 20)` to `(5, 15)`; unchanged alternative A's score falls from 0.75 to 0.375. Weight changes can also affect bounds when unknown values become required or cease to be required. Interpret rank and score differences together with eligibility and bounds.
- Files added — `backend/app/decision/sensitivity.py`, `backend/tests/test_decision_sensitivity.py`.
- Documentation updated — `docs/PROGRESS.md`, `docs/CONCEPTS.md`.
- Tests from `backend/`, using the existing virtual environment.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_decision_sensitivity.py` — 35 passed.
  - `env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v` — 402 passed, 1 skipped (opt-in `test_save_document`, database intentionally unset).
- LLM, embedding and database calls — zero live calls. Unit tests cover independent raw weight changes, grouped value overrides, changed bounds, missing values, feasibility transitions, tied and absent winners, input validation, nonmutation and scorer reuse. No new dependencies or API wiring.
- Trade-offs and limitations — analysis is limited to the supplied hypothetical scenarios and the existing relative min-max scoring model. Changing the candidate set can shift ranks even when some inputs stay fixed. Results are reproducible comparisons of assumptions, with no calibrated uncertainty or automatic optimisation of weights. Formal scoring architecture ADR and human review remain scheduled for later steps.
- Concepts added — one-at-a-time sensitivity analysis, baseline versus scenario, hypothetical assumptions and evidence provenance, score and rank deltas, eligibility transitions, normalization-bound dependence, tied top-ranked sets and scenario-based stability.
- Next step — 6.5, ADR schema and generator.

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
