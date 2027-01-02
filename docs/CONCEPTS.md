# DecisionForge — cumulative learning tracker

This is a topic inventory, not an assertion of mastery or completion of every experiment. "Introduced" means used or discussed in the implemented phases; future topics are marked planned. Add specific concepts after each step without renumbering or inventing counts.

## Phase 0 — Design foundations (discussed)
Requirements, non-functional requirements, constraints, architecture boundaries, modular monolith vs microservices, API contracts, architecture decisions, incremental development.

## Phase 1 — Application and deployment (introduced)
- 1.1: Client/server architecture, HTTP request-response lifecycle, REST/GET, status codes, JSON serialization, FastAPI, ASGI/Uvicorn, routing, health checks, virtual environments, package dependencies, OpenAPI/Swagger, version control, separation of concerns and SRP.
- 1.2: POST, request body, Pydantic schemas, service layer, layered architecture, business logic, mock implementation and response validation.
- 1.3: Field constraints, whitespace normalization, HTTP 422, automatic validation, dependency injection, loose coupling and DIP.
- 1.4: pytest, unit/API integration tests, assertions, TestClient, parametrization, fixtures, mocks, dependency overrides, test isolation, runtime vs development dependencies.
- 1.5: React components, TypeScript, JSX, hooks/useState, controlled inputs, local state, component composition, Vite/dev server and build tooling.
- 1.6: CORS, middleware, environment configuration, typed data contracts, fetch, headers, promises, async/await, service layer, conditional rendering, loading/error states and client/server validation.
- 1.7: Cloud hosting, PaaS, static hosting and CDN, web services, build vs runtime, monorepo deployment, Git-based continuous deployment, binding/PORT, HTTPS/TLS, infrastructure health checks, deployment logs and independent frontend/backend scaling.

## Phase 2 — LLM integration (introduced)
- 2.1–2.2: LLM inference, local vs hosted, Ollama, Gemini API, authentication/API key, model selection, system/user prompts, input/output tokens, max output, quotas, Python Protocol/structural typing, provider abstraction, adapter pattern, configuration-driven selection, all five SOLID principles in practice.
- 2.3: Role/task/constraint prompting, zero-shot/few-shot (few-shot discussed), prompt templates, controlled comparisons, output formatting and prompt isolation.
- 2.4: Structured JSON, JSON Schema, constrained generation, Pydantic schema generation/validation, defensive validation and DRY.
- 2.5: Conversation memory, context windows, stateless requests, frontend history, sliding windows, summarization and retrieval-based memory (alternatives discussed).
- 2.6: LLMResult dataclass, input/output/thought tokens, token economics, cost estimation, provider metadata normalization, latency instrumentation, logging and observability.
- 2.7: Timeouts, custom/translated exceptions, global handlers, transient vs permanent errors, bounded retry, fixed backoff, exponential backoff and jitter (latter discussed), fail-fast, graceful degradation/error codes 429/502/503/504, SDK compatibility/version pin.
- 2.8: Bearer access control, constant-time comparison, rate limits, sliding-window counters, thread safety/locks, separate usage budgets, budget-per-attempt, Retry-After, free-tier safeguards, secret handling and mock testing.

## Phase 3 — Models and benchmarks (introduced)
- 3.1: Evaluation dataset, controlled benchmark, baseline, validity rate, reproducibility, no-retry measurement, CLI/argparse and JSON reports.
- 3.2: Comparative model evaluation, median latency, qualitative/quantitative rubric, instruction following, sequential benchmarking, hardware/resource contention.
- 3.3: Tokenization, subword token IDs, model-specific tokenizers, context capacity, truncation, input/output budget, prompt processing and token-aware context (concept; production uses turn/character limits).
- 3.4: FP32/FP16/BF16 vs INT8/INT4, quantization, model weights, KV cache, prefill/decode, cold/warm inference, model keep-alive, tokens/s and separate timing components.
- 3.5: Managed inference, hardware cost, network overhead, API quotas, deployment trade-offs and cross-provider comparison.
- 3.6: Evidence-based model choice, ADR, trade-off documentation, experimental limitations and report generation. Hugging Face/tokenizer internals and training remain opportunities for later learning, not a claimed implementation.

## Phase 4 — RAG (introduced)
- 4.1: RAG, parsing/text extraction, PDF pages, source metadata, Unicode/UTF-8, file validation, resource limits and ingestion.
- 4.2: Chunking, character windows, overlap, paragraph grouping, granularity, context preservation, precision/recall trade-off and source traceability.
- 4.3: Embedding models, semantic vector space, dimensionality, normalization, document/query embedding formats, batch processing, model identity and incompatible spaces.
- 4.4: PostgreSQL, pgvector, Docker Compose, volumes, UUID, primary/foreign/composite keys, SQL migrations, SQL parameters, transactions, repository pattern and relational/vector data coexistence.
- 4.5: Cosine similarity/distance, dot product intuition, Top-K, nearest neighbours, exact search vs approximate HNSW/IVFFlat (indexes discussed, not implemented).
- 4.6: Retrieval-generation orchestration, augmented prompts, grounded generation, feature flags, context limits, retrieval failure and document prompt-injection boundaries.
- 4.7: Similarity threshold, provenance, request-scoped IDs, citation validation, generated vs enriched schema, history citation isolation and evidence insufficiency.
- 4.8: Sparse/lexical vs dense retrieval, English full-text search, tsvector/tsquery, GIN, ranking, candidate pool, Reciprocal Rank Fusion, deduplication, cross-encoder reranking (alternative discussed).
- 4.9.1: Multipart file upload, indexing pipeline, bounded synchronous work, route feature gates and separate upload token.
- 4.9.2: FormData, file selection/state, document aggregation query, persistent listing, UI feature flags.
- 4.9.3: Managed PostgreSQL/Neon, pooled vs direct connection, cloud seeding, environment-specific dependencies, separate embedding quota, index migration, managed infrastructure and deployment safety.

## Phase 5 — Evaluation (5.1–5.7 introduced, phase complete)
- 5.1: Ground truth and manually labelled reference responses, explicit corpus manifest, answerability categories (answer, clarify, abstain), corpus-relative document identity, verbatim evidence labels, schema and cross-record validation, provenance checks. A passage's existence is mechanically verifiable; support for the expected response and absence of requested facts require manual review. The same document can support several facts while contributing a single document-level relevance label.
- 5.2: Precision@K (relevant documents retrieved divided by K), Recall@K (relevant documents retrieved divided by all relevant documents), per-case hit and Hit Rate@K, reciprocal rank of the first relevant document and Mean Reciprocal Rank (MRR@K). Ordered deduplication before applying K, unique document relevance, fixed denominators, macro averaging over labelled cases, undefined scores for cases without relevance labels, and document-level vs chunk-level evaluation. Labelled misses score zero and contribute to averages; cases without relevance labels are reported separately.
- 5.3: Controlled semantic/lexical/RRF retrieval baselines, matched-case comparisons, isolated PostgreSQL database and per-run schemas, corpus and model identity, reuse of a query embedding across search strategies, full-text term matching and cosine tie-breaking, candidate budgets vs evidence caps, relevance eligibility, ranking failure analysis, per-case and aggregate metrics, component latency and warm/cold model state. The small local run showed that the existing full-question keyword query often returned no chunks and hybrid had the same document rankings as semantic; both retained evidence for unanswerable cases. Document recall alone cannot measure support for a generated answer.
- 5.4: Matched generation with and without RAG, read-only corpus snapshot validation, schema validity vs service acceptance, deterministic factual text-marker checks, reference-based manual correctness/faithfulness/completeness and clarification/abstention rubrics, pending and not-applicable semantic scores, paired accepted latency/token comparison, output cap and incomplete JSON failure, alternate execution order. Text-marker presence can indicate expected terms but cannot establish semantic support. No LLM judge is used; human semantic review is pending.
- 5.5: Request-scoped citation ID validity, accepted metadata consistency, distinct labelled-document precision and coverage, exact reference-passage containment, undefined metrics for missing relevance labels, micro aggregation, structured citation lists vs prose source references, unsupported-claim and claim-citation coverage review, lexical clarification/abstention cues vs semantic adequacy, prompt-injection trust boundary and mocked regression limits. All five requested IDs resolved in the saved run, while cited passage coverage was 4/6 on labelled cases. Claim support, unsupported-claim counts and adequacy scores remain pending human review.
- 5.6: One-factor-at-a-time configuration sweeps, matched controls (paragraph strategy requires zero overlap), shared query vectors, separate schemas per changed chunk configuration, fixed document metric cutoff versus variable evidence K, candidate budget, excerpt truncation, exact reference-passage coverage, context-size proxy, empty-evidence versus recall trade-off, paired comparisons and uncontrolled cache effects. Tuning/evaluation overlap is explicit (all 15 cases reused, no held-out set); threshold calibration and generalization remain unverified. Top-K 5 recovered two additional passages in the offline sweep; semantic retrieval preserved the hybrid baseline's measured quality/context within the current app budgets.
- 5.7: Consolidated reproducible reporting, evidence artifact lineage and SHA-256 verification, offline aggregate recomputation and Markdown regeneration, regression verification, experimental limitations and proposed retrieval ADR. Production-compatible settings preserve the current evidence/citation contract; top-K 5 remains experimental. A proposed decision has separate acceptance and rollout criteria. Pending human judgments and dataset overlap are retained in the final report.

## Phase 6 — Decision intelligence (6.1–6.3 introduced)
- 6.1 — Multi-criteria decision analysis begins with a structured request. Requirements describe the decision context, alternatives identify the options, and criteria define the measurable dimensions, units and optimisation directions. Relative weights express the importance of each criterion and accept finite nonnegative numbers, including zero. At least one positive weight is required. A hard constraint expresses a required numeric condition independently of relative importance, such as a monthly cost of at most 100 USD.
- 6.1 — Explicit unknown values and referential integrity. Each alternative supplies a criterion value or `null` for each criterion, preserving the distinction between missing information and an actual value of zero. Field-level validation checks individual inputs; request-level validation checks uniqueness and references across nested models. Request-scoped evidence IDs link values to supplied sources and excerpts. These checks establish structural consistency. Evidence relevance and factual support require further review.
- 6.2 — Feasibility gates and incomplete information. Check every hard constraint on the original measured value before scoring. A known violation makes an alternative infeasible. An unknown mandatory or positively weighted value leaves the decision about that alternative pending as insufficient information. An unknown unconstrained zero-weight value remains null, with zero contribution from its weight. Feasible, complete alternatives define the comparison set.
- 6.2 — Min-max and weight normalization. Map an observed criterion value `x` to `(x - min) / (max - min)` for a maximizing criterion or `(max - x) / (max - min)` for a minimizing criterion. The observed bounds are calculated over eligible alternatives with known values. A constant criterion contributes the same midpoint value (0.5) to each known observation. Divide each supplied weight by the sum of all weights, multiply by the normalized criterion value, then sum the contributions into an additive score. Relative weights and criterion-level contributions make the calculation inspectable.
- 6.2 — Deterministic ranking and numerical precision. Competition ranking gives ties the same position and skips the occupied positions (1, 1, 3). The scorer groups scores at 12 decimal places with ordered IDs for deterministic display, preserving the calculated totals. Returning observed bounds and separate exclusion reasons makes the comparison reproducible. Scores depend on the comparison set and preferences, so rank can change when alternatives or data change. Even a high relative score requires review of the underlying requirements, units and evidence.
- 6.3 — LLM-assisted extraction and deterministic verification. A nullable intermediate Pydantic schema represents partially understood requirements, alternatives, criteria, preferences, hard constraints and measurements. The extractor uses the existing provider abstraction, bounded execution and optional RAG context. A complete validated extraction becomes a `DecisionRequest`; the existing deterministic scorer owns all feasibility and score calculations. Material gaps return clarification questions while preserving the partial data.
- 6.3 — Source provenance and explicit preferences. User facts and retrieved facts have source references and verbatim quotes, with retrieved identifiers resolved against the current RAG context. Model-proposed options/criteria and suggested descriptions are visible separately from grounded facts. Directions and weights come from explicit user preferences. Numeric inputs are parsed from quoted whole numeric literals, with label and unit checks to reduce incorrect associations, preserving unknowns and rejecting fabricated sources or numbers. These mechanical checks establish traceability, while semantic entailment, completeness and factual accuracy still require review. Provider generation budgets and error handling apply to extraction.
- Planned for 6.4–6.6 — Sensitivity analysis, evidence-backed ADR and human review.

## Phase 7 — Tool use and agents (planned)
Function/tool calling, tool contracts, agent loop, deterministic workflow vs agent, structured output, state, graph nodes/edges, conditional routing, checkpointing and human-in-the-loop, budgets, traces and failure behavior.

## Phase 8 — Multi-agent systems/MCP (planned)
Agent roles, delegation/handoffs, orchestration, termination, coordination costs, research/review, tool interoperability, MCP clients/servers and transport, security boundaries, comparing OpenAI Agents SDK/CrewAI/LangGraph and other frameworks conceptually.

## Phase 9 — Reliability/security (planned)
Asynchronous jobs, lifecycle state machine, background workers, durable queue, idempotency, retry/jitter, cancellation, dead-letter/failure strategy, shared quotas, authorization, user/document isolation, prompt injection and resource abuse, recovery.

## Phase 10 — CI/CD (planned)
Docker images, dependency locking, GitHub Actions, staging/production, environment/secret management, schema migration and rollback, liveness/readiness, reproducible releases and operational playbook.

## Phase 11 — Performance/scaling (planned)
Instrumentation, metrics/logs/traces, p50/p95/p99, throughput, concurrency, load testing, queue wait, bottleneck analysis, pooling, query plans, approximate vector indexing, caching, vertical vs horizontal scaling, shared resource limits and cost/request.

## Phase 12 — Model adaptation (planned/optional)
Transformers and inference internals, Hugging Face, supervised fine-tuning, dataset splits, leakage, overfitting, PEFT, LoRA, QLoRA, quantization, adapters, training/inference resource trade-offs and evaluation against prompting/RAG baselines.

## Phase 13 — Portfolio and review (planned)
Reproducibility, technical documentation, architecture review, security review, evidence-based decisions, qualitative/quantitative claims, system design interview stories and demonstration.

After each step add introduced concepts, explanations or measured examples if useful; distinguish discussed topics from implemented features and verified experiments.
