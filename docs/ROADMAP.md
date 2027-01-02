# DecisionForge — phased implementation plan

Work on exactly one step at a time. Earlier phases describe the original plan and the implementation that has developed from it; see [progress](PROGRESS.md) for verification, and [architecture](ARCHITECTURE.md) for source-backed details. Later steps are proposed specifications, not instructions to implement now. Changes to scope need a recorded reason.

## Phase 0 — Requirements and system design (informal design baseline)
Goal: establish a project that teaches architecture and decision systems through an AI technical advisor.
- 0.1 Define user journey, functional/non-functional requirements, success criteria and explicit non-goals.
- 0.2 Establish API boundaries and choose a modular monolith instead of premature microservices.
- 0.3 Document baseline decisions, proposed data flow and trade-offs.
Exit: project specification and architecture baseline. This phase was discussed rather than separately implemented as code.

## Phase 1 — Application skeleton and first deployment
Goal: a working, initially mock-powered, deployed product.
| Step | Scope and learning |
|---|---|
| 1.1 | FastAPI setup, virtual environment, health endpoint, routing, Git checkpoint. |
| 1.2 | POST recommendation endpoint, Pydantic schemas, mock recommendation service. |
| 1.3 | Validation, error semantics and dependency injection; narrow routes. |
| 1.4 | pytest unit/API tests, TestClient, mocks, parameterization and dependency overrides. |
| 1.5 | React + TypeScript + Vite frontend, controlled form and local state. |
| 1.6 | Typed HTTP service, environment configuration, CORS, loading/errors. |
| 1.7 | Render static frontend and backend web service, Git deployment, HTTPS, configured origins and health check. |
Exit: validated mock request from the hosted UI, successful tests/build; baseline deployment documented.

## Phase 2 — LLM integration and reliability
Goal: replace mock recommendations with validated real model responses while preserving API and controlling usage.
| Step | Scope and learning |
|---|---|
| 2.1 | Integrate Ollama for development and Gemini for hosted inference; mock mode remains available. |
| 2.2 | Provider Protocol, adapters, config-based provider selection, dependency inversion. Implemented together with 2.1. |
| 2.3 | Separate prompts, constraints and structured instructions, compare prompt behavior. |
| 2.4 | JSON Schema generation, provider-specific structured outputs and Pydantic re-validation. |
| 2.5 | Multi-turn history and five-turn client-side sliding window; stateless backend. |
| 2.6 | Common LLMResult, token/latency/cost logging; distinguish unknown from zero. |
| 2.7 | Error translation, timeout, one bounded retry only for transient unavailability; quota-sensitive behavior. |
| 2.8 | Demo bearer access, request and generation budgets, tests and hosted configuration; SDK compatibility fix. |
Exit: interchangeable providers, tests that do not use live APIs, validated outputs, failure responses and access/quota controls. Live provider checks are explicit and minimal.

## Phase 3 — Model understanding, selection and benchmarking
Goal: select local/hosted models with evidence; no new runtime architecture.
| Step | Scope and learning |
|---|---|
| 3.1 | Independent benchmark runner and common requirement cases; one call per case, no retries. |
| 3.2 | Sequential local model comparison, schema validity, median latency and manual technical-quality rubric. |
| 3.3 | Tokenization, variable history lengths and context analysis; distinguish chars from tokens. |
| 3.4 | Quantization, precision, memory, prefill/decode/load timings, cold/warm inference and tokens/s. |
| 3.5 | Small local versus managed comparison; hosted call explicitly opted in. |
| 3.6 | Generate model selection report and ADR, choose local default based on quality/latency/constraints. |
Exit: stored measured benchmark results and [ADR](adr/001-model-selection.md). Schema validity is not proof of quality; small experiments are exploratory.

## Phase 4 — Retrieval-Augmented Generation
Goal: evidence-informed recommendations using a persistent knowledge base.
| Step | Scope and learning |
|---|---|
| 4.1 | Validate and parse PDF/Markdown/TXT; source metadata, file limits. |
| 4.2 | Fixed, overlapping and paragraph chunking; preserve page/filename/index. |
| 4.3 | Ollama/Gemini embedding adapters, normalized 768-dimensional vectors, batching and model identity. |
| 4.4 | Local Docker Compose PostgreSQL/pgvector; SQL migrations, repository, transactions and persistent volumes. |
| 4.5 | Cosine distance, Top-K exact vector search; discuss HNSW/IVFFlat, defer indexes. |
| 4.6 | Optional RAG prompt augmentation, context cap and retrieval error handling. |
| 4.7 | Configurable relevance threshold; generate IDs and resolve citations using request-scoped sources. |
| 4.8 | PostgreSQL full-text GIN index, lexical retrieval, hybrid RRF candidate reranking. |
| 4.9.1 | Local gated document upload and indexing API; separate access token. |
| 4.9.2 | DocumentManager UI and persistent list, indexing feedback. |
| 4.9.3 | Render + Neon configuration, Gemini embedding budget, re-embed controlled corpus with Gemini; cloud uploads disabled. |
Exit: local ingestion, retrieval and cited recommendations operate end-to-end; cloud demo can retrieve from separately seeded corpus. Verify live deployment separately. Current code has no cross-encoder reranker or query rewriting.

## Phase 5 — RAG evaluation and experimentation (complete)
Goal: measure retrieval and generation separately, determine which choices actually improve the system, and prepare reproducible evidence for interview/portfolio use. Use an independent module under backend/evaluation unless existing code has established another appropriate location. Do not change runtime contracts or add frameworks simply to evaluate.

### 5.1 — Evaluation dataset and framework
- Create a small JSON dataset with 15 manually grounded cases covering answerable, ambiguous and unanswerable categories. Use actual existing repository knowledge documents, including docs/knowledge/architecture-guidelines.md and the Harborline specifications under docs/samples.
- For each case, include unique ID, question, category, expected answer or what should be clarified/abstained, and relevant source file names (prefer stable corpus-relative paths if ambiguity within the corpus exists). Record supporting passage or source section and/or relevant facts for objective grading; do not invent claims.
- Document exactly which files constitute the evaluation corpus. The three Harborline documents are samples and are not necessarily already indexed. Do not assume they are present in the cloud database; Phase 5 experiments use an explicitly prepared isolated local corpus.
- Use a small Pydantic EvaluationCase and JSON loader; validate unique identifiers, required fields, valid categories, corpus references and category-specific expected behavior. Include tests for valid and invalid datasets. Unanswerable means absent from the chosen corpus, not unknown in the world.
- No inference, embedding, live API calls, database mutation, or retrieval metric implementation in this step.
- Acceptance: dataset loads, every answerable case has verifiable evidence, ambiguous/unanswerable outcomes are clear, schema tests pass, original application unchanged.

### 5.2 — Retrieval evaluation metrics
- Implement pure, small metric functions with tests for Precision@K, Recall@K, Hit Rate@K and Mean Reciprocal Rank (MRR@K). Define relevant item identity and denominators; handle empty results, duplicates, fewer than K results, no relevant items, and invalid K.
- Start with document-level labels and deduplicated document identities; explicitly distinguish document-level and chunk-level metrics. Introduce chunk-level labels only when stable for the fixed corpus/chunking configuration.
- For example, document-level Recall@K = unique relevant documents retrieved among the first K / total expected relevant documents. MRR uses the reciprocal rank of the first relevant item, zero for missed hits. Report no-ground-truth cases (e.g. unanswerable) separately; do not inflate recall by assigning arbitrary perfect scores.
- Provide tests using small predetermined rankings and exact expected metric values. Build a small evaluation runner or aggregation only as needed. No live LLM calls.
- Acceptance: formulas and edge cases tested, results interpretable and reproducible.

### 5.3 — Semantic vs keyword vs hybrid retrieval comparison
- Seed/prepare a dedicated local evaluation corpus from Phase 5.1 using existing ingestion and embedding functions, with model identity and manifest recorded. Never delete non-evaluation records or seed Neon for this experiment. Isolate explicit fixture database/corpus; avoid irrelevant documents changing the results.
- Compare exact semantic search, keyword ranking, and hybrid RRF with the same queries, corpus, embedding model, K and thresholds; cache/reuse one embedding per query when possible. Retain raw rankings and cosine similarities.
- Evaluate untuned retrieval, and separately evaluate the production evidence eligibility policy if applied. Keyword-only baseline must not be misreported when it actually requires cosine filtering. Record cold/warm conditions, elapsed retrieval time and errors.
- Report per-case and aggregate retrieval metrics. Unanswerable/ambiguous false retrievals are a separate analysis.
- Acceptance: reproducible comparison report with actual measurements, no Gemini calls by default; identify failures instead of declaring hybrid always superior.

### 5.4 — Answer correctness and faithfulness
- Extend runner to assess generated responses with and without RAG on the same evaluation cases. Reuse existing recommendation and provider interfaces.
- Distinguish JSON validity, task correctness, grounding/faithfulness to evidence, completeness and correct clarification/abstention. Start with deterministic checks for known factual fields and a small human rubric for open-ended text.
- If later using an LLM judge, document prompt, model and rubric; validate a subset manually, avoid treating judge output as independent truth. Use local Ollama and explicit case limits; no hosted evaluation by default.
- Record response, evidence, latency, tokens, configuration and failures. Compare matched cases and report uncertainty.
- Acceptance: baseline results and clear error analysis using measured, not fabricated, outcomes.

### 5.5 — Citation accuracy and hallucination evaluation
- Measure citation identity validity (already structurally checked), source relevance and whether cited excerpts support factual claims. Separate citation precision/coverage from generic factual correctness.
- Include unsupported claims, fabricated source IDs, weak/irrelevant citations, no-evidence cases, ambiguous questions and document-instruction injection examples. Do not interpret a cited document alone as proof of support.
- Add regression tests for invalid and absent citation IDs, and non-RAG or insufficient-evidence behavior. Use human review for semantic support where simple exact checks are insufficient.
- Acceptance: documented per-case failure taxonomy and citation/abstention measures, no claims of guaranteed factuality.

### 5.6 — Configuration experiments
- Compare chunk size/overlap/paragraph strategy, top-K, candidate K and similarity threshold on identical source content. Re-index in isolated evaluation storage for each chunking or embedding change; no mixing models or incompatible configurations.
- Use a small representative sweep rather than a large grid. Keep a held-out subset or document that tuning and evaluation share cases if dataset too small. Compare recall, precision, abstention, latency and context/token budget. Compare RAG against long-context/no-RAG only where feasible.
- Test whether more retrieval actually helps and whether thresholds harm exact matches. Do not equate a universal threshold to a calibrated model-specific value.
- Acceptance: measured configuration comparison; propose changes with evidence and trade-offs, no unexplained runtime defaults.

### 5.7 — Evaluation report and ADR
- Produce a reproducible Markdown report containing corpus/version, dataset composition, configs, providers/models, metric definitions, sample size, metrics, failures, limitations and recommendation.
- Document why the selected retrieval strategy and settings were chosen. Record qualitative and quantitative uncertainty and distinguish experimental from production results. If no approach improves, say so.
- Add ADR for retrieval strategy/config if justified. Keep regression tests and instructions; update progress/concepts.
- Acceptance: evidence-backed retrieval decision and a repeatable evaluation command, no invented results. Only separately authorized changes affect hosted deployment.

Phase 5 exit has been recorded in the [consolidated evaluation report](rag-evaluation.md) and [proposed retrieval ADR](adr/002-retrieval-strategy.md). Semantic human review and independent evaluation remain pending.

## Phase 6 — Decision intelligence and explainable ADRs
Goal: make architecture recommendations explicit, testable decisions; use LLM for extraction/explanation, not unvalidated arithmetic.
| Step | Scope and learning |
|---|---|
| 6.1 | Specify decision request schemas: requirements, constraints, alternatives, criteria, direction, weights and evidence; validate required data and identify missing information. |
| 6.2 | Add small deterministic scoring component using normalized comparable criterion values and nonnegative weights. Define hard constraints and treatment of unknowns; reject invalid inputs rather than invent defaults. Test scores, ties and infeasible alternatives. |
| 6.3 | Integrate LLM requirement extraction/option descriptions with Pydantic validation and RAG evidence. Keep score calculations outside LLM. Ask for clarification if material inputs are missing. |
| 6.4 | Sensitivity analysis: vary one criterion weight or scenario, report rank changes and uncertainty; keep experiments small and deterministic. |
| 6.5 | ADR schema and generator: context, decision, alternatives, criteria, evidence, assumptions, consequences and proposed/accepted status. Add API and UI only as needed. |
| 6.6 | User review/approval or revision; tests, evaluation and ADR for scoring architecture. |
Exit: example architecture decision with traceable evidence and deterministically reproducible scores; the user can understand or reject the recommendation. Do not present an arbitrary weighted sum as universally optimal.

## Phase 7 — Tool calling and agent orchestration
Goal: understand when deterministic control beats agent autonomy and add one bounded agent workflow.
| Step | Scope and learning |
|---|---|
| 7.1 | Define narrow typed, read-only tools (retrieve evidence, look up a saved decision when supported, calculate scores); parameter validation and fake tools in tests. |
| 7.2 | Implement a simple deterministic tool workflow and provider-independent function-call/result contract. No general shell/browser tool. |
| 7.3 | Introduce one tool-using agent and bounded tool loop, explicit step/call/token/time budgets, errors and structured outputs. |
| 7.4 | Model workflow with LangGraph nodes, edges, shared typed state and conditional transitions. Add only after the baseline is understandable. |
| 7.5 | Human-in-the-loop pause/resume/approval for important decisions; inspect checkpointing choices, avoid uncontrolled side effects. |
| 7.6 | Compare deterministic and agentic paths on the same cases for quality, tool calls, cost, latency and reliability. |
Exit: safe controlled single-agent decision assistant with reproducible workflow tests and documented trade-offs.

## Phase 8 — Multi-agent systems and MCP
Goal: compare coordination against a simpler baseline and learn interoperable tool interfaces.
| Step | Scope and learning |
|---|---|
| 8.1 | Research agent gathers evidence with existing tools; review agent checks claims, assumptions and alternatives. Clear roles and structured handoff. |
| 8.2 | Bounded multi-agent workflow with explicit stop conditions, shared state, failure handling and human escalation. No unlimited conversations. |
| 8.3 | Expose an existing read-only tool via an MCP server using the official SDK; typed input, validated output, permissions and error handling. |
| 8.4 | Connect MCP client to the tool and demonstrate agent use with local/mock tests. Understand transport and trust boundaries. |
| 8.5 | Compare single vs multi-agent quality, latency, token/tool calls and failure modes. Briefly compare representative frameworks (OpenAI Agents SDK, CrewAI, LangGraph, others) conceptually; do not install all of them. |
Exit: optional multi-agent path and MCP demonstration, with evidence whether the added coordination is worthwhile.

## Phase 9 — Asynchronous processing, reliability and security
Goal: robust longer-running operations and safer deployment.
| Step | Scope and learning |
|---|---|
| 9.1 | Specify job/resource lifecycle (queued/running/succeeded/failed), status API and persistent records; design idempotency keys and dedupe. |
| 9.2 | Add background queue/worker for ingestion or long decision analysis only when needed; choose simple Redis-compatible queue or appropriate durable alternative. |
| 9.3 | Handle retry/backoff/jitter, deadlines, cancellation, recovery, poison jobs and restart behavior; test failure paths. |
| 9.4 | Improve authentication/authorization, separate user/document access, quotas, upload/resource limits, sensitive-data handling and prompt-injection tests. Public uploads remain disabled until requirements are met. |
| 9.5 | Shared/persistent rate limiting and budgeting across workers/instances; test concurrency and prevent quota bypass. |
| 9.6 | Document operational failure modes and verify recovery using local isolated infrastructure. |
Exit: jobs have observable durable status, resource limits and safe recovery; no claims of production security until verified.

## Phase 10 — Deployment architecture and CI/CD
Goal: repeatable releases and operationally safe configuration.
| Step | Scope and learning |
|---|---|
| 10.1 | Containerize backend, lock/version relevant dependencies, set up reproducible builds; preserve existing Render deployment. |
| 10.2 | Organize local Compose and staging/production configuration, migration workflow, database backup/rollback plan and secrets. |
| 10.3 | GitHub Actions CI for unit tests, type checking, lint/build and mock-safe integration tests; no real provider tokens in CI. |
| 10.4 | Deploy staging then approved production changes, health/readiness checks, sufficient diagnostics and reproducible release instructions. |
| 10.5 | Practice rollback/redeployment, document infrastructure topology and cost/plan constraints. |
Exit: a reproducible tested release workflow; distinguish CI success from live deployment verification.

## Phase 11 — Scaling, performance and observability
Goal: measure bottlenecks before optimizing; learn how scaling changes constraints.
| Step | Scope and learning |
|---|---|
| 11.1 | Define and instrument latency spans (API/retrieval/LLM), errors, tokens/cost, throughput, resource and worker/queue metrics; sanitize logs. |
| 11.2 | Use k6 or equivalent controlled local tests for 1, 5, 20, 50 simulated users as practical. Cheap/mock endpoints first; isolate real inference and obtain permission for hosted load. |
| 11.3 | Profile database/query plans; compare exact vs HNSW/IVFFlat on adequate local corpus, reporting recall and latency; consider pooling, indexes and caches only with measured need. |
| 11.4 | Compare synchronous/async and caching/no caching, evaluate bottlenecks, queue wait, connection usage and rate limits. |
| 11.5 | Compare vertical/horizontal scaling, one vs multiple instances only where feasible and authorized; use shared limits, evaluate bottleneck shifts and managed-provider quotas. |
| 11.6 | Publish performance baseline, before/after measured results, p50/p95/p99, throughput, resource constraints and cost per successful request. |
Exit: reproducible load-test report and evidence-based optimization decision; never equate simulated throughput with real production scale.

## Phase 12 — Model adaptation and fine-tuning (isolated experiment)
Goal: understand model training and whether adaptation helps a defined task; not required for the deployed app.
| Step | Scope and learning |
|---|---|
| 12.1 | Build small clean instruction/completion dataset for ADR formatting or extraction. Separate training, validation and held-out tests; avoid private/copyright-restricted data and leakage. |
| 12.2 | Establish prompt-only and RAG baselines; understand tokenizers, supervised fine-tuning, trainable parameters and overfitting. |
| 12.3 | Review Hugging Face model/pipeline/PEFT interfaces; choose a small appropriately licensed model and resource fit; implement LoRA on a feasible environment. |
| 12.4 | Compare QLoRA/low-bit options if supported by local hardware or approved optional compute; document unsupported setup or skip rather than assume GPU resources. |
| 12.5 | Evaluate same held-out cases, validity, quality, latency, model size and training cost; adapters vs full model; distinguish inference quantization from training. |
| 12.6 | Decide whether prompting/RAG or adapted model is justified; keep experiment outside default deployment unless evidence supports integration. |
Exit: reproducible adaptation report with limitations and no claim that fine-tuning improves factual grounding without evidence.

## Phase 13 — Final review and portfolio
Goal: demonstrate architecture and engineering decisions in a coherent case study.
| Step | Scope and learning |
|---|---|
| 13.1 | Review repository, tests, docs, security boundaries, dependency/config and reproducibility; fix only meaningful issues. |
| 13.2 | Produce concise README, as-built architecture and user/demo walkthrough; link evaluation/benchmark/ADR results. |
| 13.3 | Verify intended local flow and authorized hosted smoke test; record known limits and operating-cost assumptions. |
| 13.4 | Prepare interview case study: requirements, alternatives, trade-offs, observed failures, improvements and future work. |
Exit: working demo, tested reproducible setup, evidence-backed design decisions and clear portfolio narrative.

Each phase ends with measured or explicitly reported checks, concepts update and status. If a planned technique is unnecessary or infeasible, document the comparison and reason rather than adding dead code.
