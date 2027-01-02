# DecisionForge — architecture

Baseline: GitHub main at commit `74a7fd296017fee0ddb8f99e2ef90cc0db593714`. The following describes the inspected source, not a claim that the deployed services or all integration tests currently pass.

## Current system (Phases 1–4)

```mermaid
flowchart TD
    UI["React + TypeScript (Vite)"] --> API["FastAPI routes / validation / access"]
    API --> S["RecommendationService"]
    S --> R["Optional RAGService"]
    R --> E["EmbeddingProvider"]
    R --> DB["PostgresDocumentRepository"]
    S --> X["LLM execution / bounded retry / usage"]
    X --> L["LLMProvider: Ollama or Gemini"]
    UI --> D["Local-only document upload/list"]
    D --> I["DocumentIndexingService"]
    I --> P["Ingest + chunk"]
    P --> E
    I --> DB
    DB --> PG[("PostgreSQL + pgvector")]
```

### Module boundaries

| Component | Responsibility |
|---|---|
| `backend/app/main.py` | FastAPI composition, CORS, global exception handlers, conditional document router |
| `app/routes/`, `app/schemas/` | HTTP boundaries and Pydantic validation; no model/database logic in routes |
| `app/dependencies.py` | Provider selection and dependency construction |
| `app/services/recommendation.py` | Orchestrate prompt, optional RAG, LLM execution, output validation, citations and logging |
| `app/llm/` | Provider Protocol, Ollama/Gemini adapters, prompts, common LLMResult, translated exceptions and retry policy |
| `app/access.py`, `app/usage.py` | Bearer authentication and process-local thread-safe sliding-window budgets |
| `app/rag/document.py`, `ingestion.py`, `chunking.py` | Parse documents and preserve source metadata; fixed, overlapping and paragraph chunks |
| `app/rag/embeddings.py`, `embedding_providers.py` | Narrow provider contract, batch input, vector identity, validation and normalization |
| `app/rag/repository.py` | Parameterized SQL, transactional persistence, cosine and lexical search, document listing |
| `app/rag/retrieval.py` | Retrieval contracts, single query embedding, top-K, rank fusion |
| `app/rag/service.py` | Select strategy, filter evidence, construct prompt, resolve citation IDs |
| `app/rag/indexing.py` | Coordinate ingest/chunk/embed/save |
| `backend/benchmarks/` | Offline model, context and inference performance experiments |
| `backend/migrations/` | Versioned SQL for documents, chunks, vector extension and full-text GIN index |
| `backend/scripts/seed_cloud_knowledge.py` | Curated cloud seeding using Gemini embeddings |
| `frontend/src/components/` | RecommendationForm and feature-gated DocumentManager |
| `frontend/src/services/`, `types/` | HTTP communication and typed API contracts |
| `backend/tests/` | Unit/API tests with mocks and opt-in database integration |

Paths beginning with app are relative to backend. Existing code is the authoritative source for exact signatures.

### Request and indexing flows
- GET /health returns basic process health.
- POST /recommendations accepts requirements (10–5000 characters) and up to 5 prior turns from the frontend. Mock mode returns a placeholder. Real mode uses system instructions and optional RAG evidence; structured JSON is parsed against Pydantic; API returns recommendation, reasoning and citations (empty for non-RAG). History citations are excluded from model context. Conversation state is client-side and ephemeral.
- RAG embeds the latest query once, filters by compatible model identity, retrieves semantic results or combines semantic and keyword rankings, applies cosine threshold, and sends up to three passages. The model selects IDs S1–S3; backend rejects unknown IDs and resolves real metadata. Citation identity validation does not guarantee entailment.
- POST /documents (201) and GET /documents are registered only with upload flag, RAG, Ollama generation and Ollama embeddings enabled. Separate bearer token required. Upload pipeline validates file, parses text, chunks, embeds in batches and inserts document/chunks in one transaction. Listing returns latest 100 indexed documents without inference.
- Application limits: 10 MiB upload, 100 PDF pages, 500,000 extracted characters, 128 indexed chunks. Default indexed chunk length 800 characters and overlap 100; embedding batches of 16. Scanned PDFs/OCR not supported; exact token bounds not guaranteed.

### Data model
```mermaid
erDiagram
    documents ||--o{ document_chunks : contains
    documents {
        uuid id PK
        text filename
        timestamptz created_at
    }
    document_chunks {
        uuid document_id PK, FK
        int chunk_index PK
        int page_number
        text content
        text embedding_model
        vector embedding
    }
```
Embedding is VECTOR(768). The composite primary key identifies one chunk per document position; cascading deletion removes chunks with their document. The full-text expression index uses GIN on English tsvector. Exact cosine search uses pgvector distance `<=>`, converting it to similarity (1 minus distance). Keyword search uses websearch_to_tsquery and ts_rank_cd. RRF sums 1/(60 + rank) across ranked lists with deduplication by document ID/chunk index. RAG uses top-K 3, hybrid candidate K 10 and provisional cosine threshold 0.45. The hybrid keyword path also calculates cosine similarity; low-similarity keyword matches can be lost. No approximate vector index currently exists.

### Environments

| Concern | Local development | Hosted demo | Tests |
|---|---|---|---|
| UI | Vite localhost:5173 | Render static site | Build/lint, no network by default |
| API | Uvicorn localhost:8000 | Render web service | FastAPI TestClient |
| Model | Ollama qwen3.5:4b default | Gemini gemini-3.1-flash-lite configured default | Mock provider |
| Embeddings | embeddinggemma:300m | gemini-embedding-2 | Mock vectors |
| Database | Docker Compose PostgreSQL/pgvector on localhost:5433 | Neon PostgreSQL, pooled connection string for requests | Isolated local integration DB via TEST_DATABASE_URL |
| Management | Local-only, separate token | Disabled; controlled seeding | Mock repository |

Different embedding models produce incompatible spaces even with 768 dimensions. Store model ID and re-embed corpus on model or formatting change. Only public/synthetic corpus content should be sent to hosted inference. `GEMINI_FREE_TIER=true` expresses app policy and does not verify billing.

Configuration keys (values come from local ignored files or hosting secrets, not Git): LLM_PROVIDER, OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_TIMEOUT_SECONDS, GEMINI_API_KEY, GEMINI_MODEL, GEMINI_FREE_TIER, GEMINI_TIMEOUT_SECONDS, FRONTEND_ORIGIN, DEMO_ACCESS_TOKEN, REQUESTS_PER_MINUTE, GEMINI_GENERATIONS_PER_MINUTE/DAY, GEMINI_EMBEDDINGS_PER_MINUTE/DAY, DATABASE_URL, POSTGRES_PASSWORD (local Docker only), EMBEDDING_PROVIDER, RAG_ENABLED, RAG_RETRIEVAL_STRATEGY, RAG_MIN_SIMILARITY, DOCUMENT_UPLOAD_ENABLED, DOCUMENT_UPLOAD_TOKEN (local only). The frontend needs VITE_API_BASE_URL and VITE_DOCUMENT_UPLOAD_ENABLED; no secrets in Vite. Use direct Neon connection for admin/seeding and pooled connection for hosted requests. Apply existing migrations in numerical order.

### Reliability and security boundaries

Backend timeouts and one bounded retry on transient generation unavailability; no retry on quota, timeout, invalid output or permanent failure. Each attempt counts against the generation budget. The SDK is pinned to google-genai 3.12.0 for current error mapping. Hosted requests require a demo bearer token; separate per-process request/generation/embedding limits protect quota. Upload routes are feature gated at startup and runtime. CORS restricts origins but does not replace authentication. Logs capture generation latency, token counts and estimated API cost; they are not end-to-end tracing. No shared limits, user accounts, distributed auth, durable queues, or comprehensive prompt-injection mitigation yet.

### Current known limitations
- Synchronous ingestion, process-local limits reset at restart; multiple instances need shared limits.
- No deduplication by content/hash or robust idempotent ingestion (seed script checks filename/model in recent list).
- Exact search baseline; new indexes, caching and pooling inside application should only follow measurement.
- Similarity threshold uncalibrated; last-turn query only, character-based chunks; citation IDs prove provenance, not answer correctness.
- Original upload content not stored as a separate object; only extracted chunks persist. List limit 100.
- The cloud seed script indexes the small architecture-guidelines document only. Harborline sample files exist in docs/samples; they are not proven indexed locally or in Neon.
- Hosted settings, live credentials, provider quotas, external database contents and successful actual deployment cannot be inferred from source inspection.

## Internal decision workflow (Phases 6.1–6.3)

```mermaid
flowchart TD
    IN["Current user requirements"] --> EX["DecisionExtractionService"]
    EX --> RAG["Optional existing RAGService"]
    EX --> LLM["LLMProvider / bounded execution"]
    RAG --> CTX["Request-scoped evidence"]
    CTX --> EX
    LLM --> VAL["Intermediate schema + source/literal validation"]
    CTX --> VAL
    VAL -->|Material inputs missing| Q["Partial extraction + clarification questions"]
    VAL -->|Complete| DR["DecisionRequest"]
    DR --> SCORE["Deterministic score_decision()"]
    SCORE --> OUT["Ranks, contributions, exclusions and provenance"]
```

The internal service lives in `app/decision/extraction.py`. Its intermediate schema in `app/decision/extraction_schemas.py` permits incomplete inputs and distinguishes current user quotations, retrieved quotations and model suggestions. Numeric inputs are copied from quoted literals. Source IDs resolve through the existing RAG context, and the validated complete input passes through the standalone request schema and scoring module. An injected generation limiter and existing execution wrapper govern provider calls. The workflow is callable from Python with mocked dependencies, independently of the existing HTTP recommendation flow. Live extraction behavior remains unverified.

## Planned target architecture (do not implement ahead of roadmap)

```mermaid
flowchart TD
    UI["React UI: requirements, evidence, ADR, human review"] --> API["FastAPI"]
    API --> OR["Deterministic workflow / optional LangGraph"]
    OR --> RAG["RAG / evidence tools"]
    OR --> DEC["Decision engine: scores + sensitivity"]
    OR --> AG["Optional research/review agents + MCP tools"]
    OR --> MODEL["Provider adapters"]
    API --> JOB["Durable job API"]
    JOB --> Q["Queue + workers"]
    RAG --> DB[("PostgreSQL / pgvector")]
    DEC --> DB
    Q --> DB
    API --> OBS["Metrics / logs / traces / evaluation"]
    OR --> OBS
    Q --> OBS
```

Start with a modular monolith and keep code local and testable. Phase 5 adds offline evaluation without altering runtime contracts. Phase 6 adds deterministic scoring and ADR generation. Phases 7–8 add bounded orchestration/tools/MCP only where measurable benefits justify them. Phase 9 introduces durable processing/access controls. Phases 10–11 add reproducible deployments and controlled scaling. Phase 12 is an isolated model adaptation experiment. Avoid splitting microservices or adding infrastructure prematurely.
