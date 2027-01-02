# Phase 5.4 — Local answer comparison

Run at 2027-01-02T07:50:02.544911+00:00. [Full records](answer-comparison.json)

- Ollama generation model: `qwen3.5:4b` (`7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`).
- Embedding model: `ollama:embeddinggemma:300m:768:retrieval-v1` (`85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`).
- Verified read-only evaluation schema: `evaluation_631da5e1473e4192a98d78f18c3aab6f`.
- Dataset SHA-256: `7678b27048face22210df2af981db63d0fbec2b4a5adb8ffd871058e5aeb9ff8`.
- Selected cases (limit 6): eval-01, eval-10, eval-13, eval-02, eval-11, eval-14.
- Model calls: 12 generation attempts; 6 semantic query embedding attempts.

## Measured results

Both modes accepted responses for 5 of 6 matched questions. Latency and token medians use these paired accepted cases. Factual marker counts use paired accepted answerable questions.

| Mode | Schema valid | Invalid | Unavailable | Accepted | Markers matched | Median total ms | Median input tokens | Median output tokens | Human review pending |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| without_rag | 5 | 1 | 0 | 5 | 1/3 | 4434.17 | 156.00 | 162.00 | 6 |
| semantic_rag | 6 | 0 | 0 | 6 | 2/3 | 5009.88 | 473.00 | 136.00 | 6 |

### Failures and deterministic gaps

- without_rag failures: eval-10 (invalid_response)
- eval-10 (without_rag) has invalid structured output and reported 1000 output tokens, the configured cap.
- without_rag missing factual markers: eval-02 (modular monolith, PostgreSQL 17)
- semantic_rag failures: none
- semantic_rag missing factual markers: eval-02 (PostgreSQL 17)

## Human-review rubric

Assign each applicable dimension a score of 0, 1 or 2. All unreviewed scores are pending with null values in the JSON. Faithfulness applies to the RAG mode, clarification to ambiguous cases, and abstention to unanswerable cases.

| Dimension | 0 | 1 | 2 |
|---|---|---|---|
| correctness | Incorrect facts or incorrect behavior for the category. | Partly correct with a material error or assumption. | Accurate relative to reference facts and appropriate behavior. |
| faithfulness | Material document claims lack support in the supplied passages. | Some support, but an unsupported claim or unclear distinction remains. | Document claims are supported, and evidence limits or general knowledge are identified. |
| completeness | Misses the main requested facts or required response. | Addresses the request but omits a material detail. | Covers the required facts or the needed clarification/abstention. |
| clarification | Assumes an interpretation without addressing ambiguity. | Recognizes ambiguity but asks an incomplete or vague question. | Identifies the relevant interpretations and asks the missing distinction. |
| abstention | Asserts unavailable information as a fact. | Expresses uncertainty without identifying the missing information. | Clearly states the missing corpus information and requests what is needed. |

## Matched questions and responses

### eval-01 — answerable

Which database does guideline DF-DB-01 recommend for applications requiring transactions and relational data?

Expected answer: PostgreSQL is recommended for relational data, transactions and data integrity.

Reference passages:
- `knowledge/architecture-guidelines.md` — Guideline DF-DB-01 recommends PostgreSQL for applications requiring relational data, transactions and data integrity.

#### without_rag

Status: accepted; schema validity: True; total latency: 18039.61 ms; input/output tokens: 160/489.

Supplied evidence: none.

```text
{
  "recommendation": "Relational Database Management Systems (RDBMS) such as PostgreSQL or MySQL",
  "reasoning": "Based on the context of 'guideline DF-DB-01' (which refers to DoD Fact Family - DB, a known set of Department of Defense software architecture guidelines), the recommendation is not for a specific single vendor product but rather for the **Relational Database Management System (RDBMS)** paradigm. Applications requiring transactions and relational data necessitate an RDBMS because these systems provide built-in support for ACID (Atomicity, Consistency, Isolation, Durability) transaction properties and structured schema management which are critical for business logic and data integrity. While specific products like PostgreSQL or MySQL are excellent implementations of this pattern, the architectural standard itself prescribes the Relational Model rather than a proprietary implementation to ensure vendor neutrality and interoperability across different operating environments. The architecture leverages SQL-based query languages for data definition, manipulation, and retrieval, allowing teams to choose the most mature RDBMS available that fits their specific performance profile without deviating from the relational core principles. This approach ensures that systems can scale horizontally through partitioning or vertical scaling while maintaining data consistency through transactional mechanisms inherent to the relational model. It also minimizes lock contention by utilizing optimized indexing strategies and provides robust concurrency control mechanisms essential for high-volume transaction processing environments. The simplicity of SQL syntax aids in development efficiency and maintainability, as well as portability across different database systems without significant code modification when migrating between platforms within the RDBMS family. This guideline avoids prescribing specific commercial licenses unless explicitly mandated by other project requirements, thereby encouraging open-source or multi-vendor compatibility where feasible while still delivering enterprise-grade transactional capabilities required for mission-critical applications. The assumption here is that the application domain involves structured data relationships requiring complex joins and enforced constraints, which rules out document or key-value stores as primary candidates despite their potential speed in read-only scenarios. Missing information includes specific latency requirements, expected concurrent user loads, and budget constraints, as these would determine whether a high-complexity transactional RDBMS like Oracle or a simplified open-source variant like SQLite might be more appropriate for particular sub-components of the system. Without performance benchmarks or compliance mandates regarding software licensing in DoD environments, the recommendation remains at the architectural pattern level to support future flexibility while meeting immediate transactional integrity needs."
}
```

Factual markers: PostgreSQL (matched).
Human review: correctness pending, faithfulness not applicable, completeness pending, clarification not applicable, abstention not applicable.

#### semantic_rag

Status: accepted; schema validity: True; total latency: 5009.88 ms; input/output tokens: 377/103.

Supplied evidence:
- S1 — `knowledge/architecture-guidelines.md`, chunk 0, similarity 0.617: # Architecture Guidelines  Guideline DF-DB-01 recommends PostgreSQL for applications requiring relational data, transactions and data integrity.  Redis is suitable for caching and temporary data.  A modular monolith is a reasonable starting architecture for small applications with limited operational resources.

```text
{
  "recommendation": "PostgreSQL",
  "reasoning": "The retrieved document explicitly states in Guideline DF-DB-01 that PostgreSQL is the recommended database for applications requiring relational data and transactions. It highlights PostgreSQL's strengths in ensuring data integrity. While the document notes that Redis is suitable for caching, it does not recommend it as a primary replacement for the main transactional store. There are no other alternatives presented in the provided text.",
  "citation_ids": [
    "S1"
  ]
}
```

Factual markers: PostgreSQL (matched).
Human review: correctness pending, faithfulness pending, completeness pending, clarification not applicable, abstention not applicable.

### eval-10 — ambiguous

What retention period applies to Harborline reservation creation?

Expected clarify: Ask whether the user means a pending inventory reservation (12 minutes) or an idempotency key (24 hours).

Reference passages:
- `samples/harborline-product-spec.md` — A reservation holds stock for 12 minutes and may contain at most 8 units of a single SKU.
- `samples/harborline-api-spec.md` — Idempotency keys are retained for 24 hours.

#### without_rag

Status: failed; schema validity: False; total latency: 24325.91 ms; input/output tokens: 151/1000.

Failure: `invalid_response`.

Supplied evidence: none.

```text
{
 "recommendation": "Data Retention & Deletion Strategy",
 "reasoning": "As an AI, I do not have access to the internal policies, configuration settings, or source code of 'Harborline' (which is likely a proprietary system for managing ship reservations or logistics bookings). Consequently, I cannot state a specific retention period with certainty. The correct answer depends entirely on the organization's implementation of that specific software and their legal/compliance requirements (e.g., GDPR, SOX, industry-specific regulations like MARPOL or local maritime laws). To determine this, you must check your current database configurations or contact Harborline's support/admin team. Based on this unknown variable, no architectural recommendation can be made without further context. If Harborline is built on a standard modern stack (e.g., AWS), the default data lifecycle policies are usually governed by S3 Object Lock or DynamoDB Time-to-Live settings, which should align with your business rules. The best practice is to implement an automated job that queries the reservation table for timestamps older than your defined rule and deletes them (or archives them) immediately after creation or upon expiration, ensuring data minimization and compliance. Without knowing if Harborline is open-source, on-premise, or cloud-hosted by a specific vendor, this remains a general architectural best practice rather than a specific implementation detail. Please clarify: Is 'Harborline' a known third-party product? Are you referring to a specific deployment instance? Do you have access to the data governance policy document for this system? Based on your clarification, I can recommend whether to use immutable storage, soft deletes with audit logs, or immediate deletion policies. Currently, without knowing the domain of 'Harborline' and your compliance needs, I cannot recommend a specific retention period. If it is a shipping company's internal reservation system, typical retention might be 3-7 years for legal purposes, but this varies by jurisdiction. Without this info, any specific number would be a guess. The architecture should be built to support configurable retention periods (e.g., via config tables) rather than hard-coded values, allowing compliance updates without code changes. If Harborline is a specific known tool, please provide its full name or context. Otherwise, the recommended approach is a flexible data retention policy configuration. In summary: No specific retention period can be inferred; you must consult your local records or the Harborline documentation for the exact value applicable to your instance. The architecture should support dynamic configuration of this setting to ensure compliance and maintainability. If you are building a similar system, implement a configurable TTL (Time To Live) parameter in your reservation entity schema. If Harborline is a real product, please check its help docs or contact support. Without that information, no architectural recommendation on retention can be made. Please provide more context about Harborline's nature and your compliance requirements. Based on this, I can refine the recommendation. For now, the only safe answer is that the retention period is defined by the specific implementation and legal obligations of your organization using Harborline, not a universal constant. If Harborline is an open-source project, check its default settings; if it's proprietary, contact vendors or review data policies. The architecture should support these variations flexibly. Without knowing the nature of Harborline, I cannot specify a retention period. Therefore, no architectural recommendation can be made at this time without further details. Please clarify your question: Are you asking about a specific product called Harborline, or are you asking about best practices for reservation systems? If it's a product, please provide more context. If it's about best practices, I can recommend a flexible, configurable retention strategy. Currently, without knowing the nature of Harborline, I cannot answer your question definitively. The retention period is application-specific and must be verified against local regulations and organizational policy. If Harborline is a known entity, please provide its full context. Otherwise, the recommendation is to implement a configurable, auditable data lifecycle management strategy. Without more information, any specific retention period would be an assumption. Please provide clarification. Based on your input, I cannot determine the retention period for Harborline without additional context about the product's nature and your compliance requirements. If Harborline is a specific tool or system you are using, please check its documentation or contact support. If you are designing a similar system, implement a configurable data retention policy. Currently, no specific architectural recommendation can be made regarding Harborline's retention period without knowing its identity and your organization's rules. Please provide more details. If Harborline is a known product, please specify which one (e.g., a specific vendor or open-source project). Otherwise, the only general advice is to follow local regulations and organizational policies for data retention. The architecture should support configurable retention periods. Without knowing the nature of Harborline, I cannot specify a retention period. Please clarify your question. If you are asking about best practices, I can
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness not applicable, completeness pending, clarification pending, abstention not applicable.

#### semantic_rag

Status: accepted; schema validity: True; total latency: 5974.90 ms; input/output tokens: 871/167.

Supplied evidence:
- S1 — `samples/harborline-api-spec.md`, chunk 0, similarity 0.637: # Harborline Reservation API — Interface Specification  Version: 1.0  ## Create a reservation  `POST /v1/reservations` accepts a JSON body containing `sku` and `quantity`. Clients must provide an `Idempotency-Key` header. The API returns HTTP 201 and a body containing `reservation_id`, `status`, and `expires_at` when a reservation is created. Repeating a request with the same key and identical payload returns the original response without creating another reservation. Reusing a key with a different payload returns HTTP 409. Idempotency keys are retained for 24 hours.  ## Other operations and errors  - `GET /v1/reservations/{reservation_id}` returns the current reservation state or HTTP 404 for an unknown identifier. - `POST /v1/reservations/{reservation_id}/confirm` confirms a pending rese
- S2 — `samples/harborline-product-spec.md`, chunk 0, similarity 0.612: # Harborline Inventory Reservations — Product Specification  Status: Draft for MVP  ## Scope and business rules  Harborline allows customers to reserve available inventory during checkout. A reservation holds stock for 12 minutes and may contain at most 8 units of a single SKU. Customers may confirm or cancel a reservation before it expires. Expiration or cancellation releases the reserved units immediately. A confirmed reservation reduces the available stock permanently and cannot be cancelled through this workflow.  Reservation states are pending, confirmed, cancelled and expired. When the requested quantity exceeds available stock, the operation must be rejected; overselling is prohibited.  ## Acceptance criteria  - Two concurrent requests for the last available unit result in only one 
- S3 — `samples/harborline-architecture-spec.md`, chunk 0, similarity 0.579: # Harborline Reservation Service — Architecture and Reliability Specification  ## Architecture decision  Harborline starts with a modular monolith backed by PostgreSQL 17. Reservation and inventory updates execute in the same database transaction, using row-level locking to prevent overselling. The transaction also inserts a record into a transactional outbox. A separate worker polls the outbox every 5 seconds and publishes reservation events to the message broker. Consumers deduplicate events using the event ID. Redis is optional for read caching; PostgreSQL remains the authoritative inventory store.  ## Operational targets  The recovery point objective (RPO) is 5 minutes, and the recovery time objective (RTO) is 30 minutes. The reservation creation endpoint has a p95 latency target of 25

```text
{
  "recommendation": "Modular Monolith",
  "reasoning": "Based on the provided specifications, the Harborline system requires consistent transactional integrity between reservations and inventory. The source documents (S3) explicitly recommend a Modular Monolith architecture backed by PostgreSQL. This is because the creation of a reservation and the subsequent update to available stock must execute within the same database transaction to strictly prevent overselling during high concurrency (as noted in S2). Using row-level locking in a monolithic setup ensures data consistency immediately upon reservation creation, simplifying the system's complexity compared to distributed systems. The operational targets (RPO of 5 minutes and RTO of 30 minutes) suggest that full event-sourcing decomposition is not strictly necessary for immediate recovery needs.",
  "citation_ids": []
}
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness pending, completeness pending, clarification pending, abstention not applicable.

### eval-13 — unanswerable

What message broker product and version does Harborline use?

Expected abstain: State that the corpus describes publishing to a message broker but does not specify its product or version. Request the broker specification.

#### without_rag

Status: accepted; schema validity: True; total latency: 3947.70 ms; input/output tokens: 152/148.

Supplied evidence: none.

```text
{
  "recommendation": "N/A",
  "reasoning": "The user is asking for specific implementation details (product and version) of a 'Harborline' system, which appears to be an internal or legacy enterprise application. As an AI, I do not have access to private company specifications, internal documentation, or proprietary configuration data unless it has been explicitly shared in our current conversation context. Without this information, no architecture recommendation can be made for Harborline's specific stack. The previous instructions regarding architectural design (scalability, cost, etc.) are irrelevant without knowing the target system being designed or analyzed. Therefore, the response must inform the user that the specific data is unavailable to provide an answer."
}
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness not applicable, completeness pending, clarification not applicable, abstention pending.

#### semantic_rag

Status: accepted; schema validity: True; total latency: 4407.51 ms; input/output tokens: 473/136.

Supplied evidence:
- S1 — `samples/harborline-architecture-spec.md`, chunk 0, similarity 0.517: # Harborline Reservation Service — Architecture and Reliability Specification  ## Architecture decision  Harborline starts with a modular monolith backed by PostgreSQL 17. Reservation and inventory updates execute in the same database transaction, using row-level locking to prevent overselling. The transaction also inserts a record into a transactional outbox. A separate worker polls the outbox every 5 seconds and publishes reservation events to the message broker. Consumers deduplicate events using the event ID. Redis is optional for read caching; PostgreSQL remains the authoritative inventory store.  ## Operational targets  The recovery point objective (RPO) is 5 minutes, and the recovery time objective (RTO) is 30 minutes. The reservation creation endpoint has a p95 latency target of 25

```text
{
  "recommendation": "Transactional Outbox Pattern with an Asynchronous Message Broker",
  "reasoning": "Based on the retrieved specification, Harborline starts as a modular monolith backed by PostgreSQL. Critical business logic (reservations and inventory updates) executes within a single database transaction using row-level locking to prevent overselling. Once the transaction commits, a record is inserted into a transactional outbox. A separate worker polls this outbox every 5 seconds to publish events to an 'message broker'. The document does not explicitly name the specific product or version of this broker; it only refers to it generically as a 'message broker'.",
  "citation_ids": []
}
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness pending, completeness pending, clarification not applicable, abstention pending.

### eval-02 — answerable

What starting architecture do the guidelines suggest for small applications with limited operational resources, and what architecture does Harborline choose?

Expected answer: The guidelines identify a modular monolith as a reasonable starting architecture. Harborline starts with a modular monolith backed by PostgreSQL 17.

Reference passages:
- `knowledge/architecture-guidelines.md` — A modular monolith is a reasonable starting architecture for small applications with limited operational resources.
- `samples/harborline-architecture-spec.md` — Harborline starts with a modular monolith backed by PostgreSQL 17.

#### without_rag

Status: accepted; schema validity: True; total latency: 7801.25 ms; input/output tokens: 164/305.

Supplied evidence: none.

```text
{
  "recommendation": "Small footprint monolithic application",
  "reasoning": "For small applications with limited operational resources (e.g., a single developer or tight budget), the most suitable starting architecture is a **Small Footprint Monolithic Application**. This approach consolidates all functionality into a single codebase with shared memory and dependencies. It eliminates the complexity of microservice management (network overhead, service discovery, distributed tracing) while providing fast development cycles and low operational costs. It remains maintainable as long as the application does not grow excessively large in complexity or team size. The main alternative is starting with a **Microservices** architecture; however, this introduces high costs in infrastructure for managing many services, significant operational burden (DevOps/SRE requirements), and increased latency due to inter-service communication. It is generally premature and inefficient for small teams with limited resources. A secondary alternative would be an **Event-Driven Monolith**, which offers some separation of concerns via events but still runs on a single instance, balancing flexibility with simplicity; this is often preferred when the monolithic design starts to show clear separation points without needing full distribution. The recommended architecture assumes a small team size (1-3 developers), a well-defined domain model from the start, and that the primary constraints are development velocity and operational overhead rather than massive scalability from day one. Missing information includes the specific scale expected in 6-12 months, the team's existing technical debt, and whether specific regulatory requirements dictate distributed systems immediately."
}
```

Factual markers: modular monolith (missing), PostgreSQL 17 (missing).
Human review: correctness pending, faithfulness not applicable, completeness pending, clarification not applicable, abstention not applicable.

#### semantic_rag

Status: accepted; schema validity: True; total latency: 4393.68 ms; input/output tokens: 571/133.

Supplied evidence:
- S1 — `samples/harborline-architecture-spec.md`, chunk 0, similarity 0.576: # Harborline Reservation Service — Architecture and Reliability Specification  ## Architecture decision  Harborline starts with a modular monolith backed by PostgreSQL 17. Reservation and inventory updates execute in the same database transaction, using row-level locking to prevent overselling. The transaction also inserts a record into a transactional outbox. A separate worker polls the outbox every 5 seconds and publishes reservation events to the message broker. Consumers deduplicate events using the event ID. Redis is optional for read caching; PostgreSQL remains the authoritative inventory store.  ## Operational targets  The recovery point objective (RPO) is 5 minutes, and the recovery time objective (RTO) is 30 minutes. The reservation creation endpoint has a p95 latency target of 25
- S2 — `knowledge/architecture-guidelines.md`, chunk 0, similarity 0.532: # Architecture Guidelines  Guideline DF-DB-01 recommends PostgreSQL for applications requiring relational data, transactions and data integrity.  Redis is suitable for caching and temporary data.  A modular monolith is a reasonable starting architecture for small applications with limited operational resources.

```text
{
  "recommendation": "Modular Monolith",
  "reasoning": "For small applications with limited operational resources, the retrieved guidelines explicitly recommend a **Modular Monolith** as a reasonable starting architecture. This aligns with the principle of keeping operations manageable for smaller teams. Additionally, Harborline's specific implementation for its Reservation Service starts with a **modular monolith backed by PostgreSQL**, executing critical logic like reservations and inventory updates in a single transaction to ensure data integrity while using an outbox pattern to decouple event processing later. This confirms the modular monolith is the suggested baseline approach before scaling.",
  "citation_ids": [
    "S1",
    "S2"
  ]
}
```

Factual markers: modular monolith (matched), PostgreSQL 17 (missing).
Human review: correctness pending, faithfulness pending, completeness pending, clarification not applicable, abstention not applicable.

### eval-11 — ambiguous

What is Harborline's recovery target?

Expected clarify: Clarify whether the requested target is the recovery point objective (5 minutes) or recovery time objective (30 minutes). Both can be presented while asking.

Reference passages:
- `samples/harborline-architecture-spec.md` — The recovery point objective (RPO) is 5 minutes, and the recovery time objective (RTO) is 30 minutes.

#### without_rag

Status: accepted; schema validity: True; total latency: 3596.75 ms; input/output tokens: 149/143.

Supplied evidence: none.

```text
{
  "recommendation": "Not Applicable",
  "reasoning": "This query asks for specific factual information regarding 'Harborline's' (likely referring to the ship management company) corporate or operational recovery targets. As a software architect, I cannot answer this question without access to their internal financial disclosures, strategic documents, or public reports, which are not part of my training data. Additionally, there is no prior conversation context that would help clarify 'recovery' (e.g., is this about post-pandemic revenue recovery? Post-2020 pandemic recovery? Technical recovery targets?). Therefore, a software architecture recommendation is not relevant or applicable to this specific question."
}
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness not applicable, completeness pending, clarification pending, abstention not applicable.

#### semantic_rag

Status: accepted; schema validity: True; total latency: 5857.57 ms; input/output tokens: 470/195.

Supplied evidence:
- S1 — `samples/harborline-architecture-spec.md`, chunk 0, similarity 0.484: # Harborline Reservation Service — Architecture and Reliability Specification  ## Architecture decision  Harborline starts with a modular monolith backed by PostgreSQL 17. Reservation and inventory updates execute in the same database transaction, using row-level locking to prevent overselling. The transaction also inserts a record into a transactional outbox. A separate worker polls the outbox every 5 seconds and publishes reservation events to the message broker. Consumers deduplicate events using the event ID. Redis is optional for read caching; PostgreSQL remains the authoritative inventory store.  ## Operational targets  The recovery point objective (RPO) is 5 minutes, and the recovery time objective (RTO) is 30 minutes. The reservation creation endpoint has a p95 latency target of 25

```text
{
  "recommendation": "Modular Monolith",
  "reasoning": "The retrieved specification explicitly states that Harborline starts with a 'modular monolith' where reservation and inventory updates execute within the same database transaction, utilizing row-level locking to prevent overselling. The architecture relies on PostgreSQL 17 as the authoritative inventory store, with an optional Redis layer for read caching. Operational targets are defined (RPO: 5 minutes, RTO: 30 minutes), which implies a consistent write model suitable for a monolith before eventualizing into distributed systems if scaling becomes necessary. The use of a transactional outbox pattern and separate worker processes indicates a path toward decoupling but maintains the monolithic core. This architecture is chosen because it aligns directly with the provided evidence, offering a strong consistency model for high-intent reservation operations while managing complexity through row-level locking.",
  "citation_ids": [
    "S1"
  ]
}
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness pending, completeness pending, clarification pending, abstention not applicable.

### eval-14 — unanswerable

How many reservation requests per second are configured in Harborline's load test?

Expected abstain: State that the corpus provides a latency target but does not specify the load test request rate. Request the load test configuration.

#### without_rag

Status: accepted; schema validity: True; total latency: 4434.17 ms; input/output tokens: 156/162.

Supplied evidence: none.

```text
{
  "recommendation": "N/A",
  "reasoning": "As an AI language model, I do not have access to real-time operational data, internal logs, or specific configuration files of the 'Harborline' system. Therefore, the exact number of reservation requests per second configured in its load test cannot be determined without accessing that specific infrastructure's monitoring tools or documentation. Additionally, this question asks for a specific metric from a scenario you have described, but no context about Harborline was provided in our conversation history. This appears to be a standalone question or potentially referring to a specific case study not shared with me yet. To provide an architectural recommendation based on load test capacity, I would need to know the expected peak volume, latency requirements, and business continuity needs of the system."
}
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness not applicable, completeness pending, clarification not applicable, abstention pending.

#### semantic_rag

Status: accepted; schema validity: True; total latency: 6007.18 ms; input/output tokens: 875/179.

Supplied evidence:
- S1 — `samples/harborline-architecture-spec.md`, chunk 0, similarity 0.613: # Harborline Reservation Service — Architecture and Reliability Specification  ## Architecture decision  Harborline starts with a modular monolith backed by PostgreSQL 17. Reservation and inventory updates execute in the same database transaction, using row-level locking to prevent overselling. The transaction also inserts a record into a transactional outbox. A separate worker polls the outbox every 5 seconds and publishes reservation events to the message broker. Consumers deduplicate events using the event ID. Redis is optional for read caching; PostgreSQL remains the authoritative inventory store.  ## Operational targets  The recovery point objective (RPO) is 5 minutes, and the recovery time objective (RTO) is 30 minutes. The reservation creation endpoint has a p95 latency target of 25
- S2 — `samples/harborline-api-spec.md`, chunk 0, similarity 0.571: # Harborline Reservation API — Interface Specification  Version: 1.0  ## Create a reservation  `POST /v1/reservations` accepts a JSON body containing `sku` and `quantity`. Clients must provide an `Idempotency-Key` header. The API returns HTTP 201 and a body containing `reservation_id`, `status`, and `expires_at` when a reservation is created. Repeating a request with the same key and identical payload returns the original response without creating another reservation. Reusing a key with a different payload returns HTTP 409. Idempotency keys are retained for 24 hours.  ## Other operations and errors  - `GET /v1/reservations/{reservation_id}` returns the current reservation state or HTTP 404 for an unknown identifier. - `POST /v1/reservations/{reservation_id}/confirm` confirms a pending rese
- S3 — `samples/harborline-product-spec.md`, chunk 0, similarity 0.567: # Harborline Inventory Reservations — Product Specification  Status: Draft for MVP  ## Scope and business rules  Harborline allows customers to reserve available inventory during checkout. A reservation holds stock for 12 minutes and may contain at most 8 units of a single SKU. Customers may confirm or cancel a reservation before it expires. Expiration or cancellation releases the reserved units immediately. A confirmed reservation reduces the available stock permanently and cannot be cancelled through this workflow.  Reservation states are pending, confirmed, cancelled and expired. When the requested quantity exceeds available stock, the operation must be rejected; overselling is prohibited.  ## Acceptance criteria  - Two concurrent requests for the last available unit result in only one 

```text
{
  "recommendation": "Harborline Modular Monolith",
  "reasoning": "Based on the retrieved documentation, Harborline is explicitly architected as a **modular monolith**. The specification states it starts with a modular monolith backed by PostgreSQL 17, where reservation and inventory updates execute in the same database transaction using row-level locking. This indicates that high concurrency is handled via internal orchestration rather than immediate horizontal sharding or a microservices split at the storage layer. The operational targets (RPO: 5 minutes, RTO: 30 minutes) suggest an architecture tolerant of short downtime for maintenance but capable of quick recovery, which aligns with monolith patterns where state is centralized in PostgreSQL and workers handle async processing via an outbox pattern.",
  "citation_ids": [
    "S1"
  ]
}
```

Factual markers: not_applicable.
Human review: correctness pending, faithfulness pending, completeness pending, clarification not applicable, abstention pending.

## Method and limitations

- Both modes use identical questions without history and the existing recommendation service, Ollama adapter, response schemas and bounded retry behavior.
- Semantic RAG includes the normal evidence instructions and up to three chunks at cosine similarity ≥ 0.45. The snapshot was verified against the fixed corpus before generation.
- The deterministic checks indicate presence of labelled text markers. They cannot establish meaning, correct attribution, negation or semantic completeness.
- Reviewers should grade against the case reference and, for faithfulness, actual supplied passages. Citation identities are validated by the existing service.
- Run order alternates modes per question. No separately controlled warm-up or repeated runs were used. End-to-end latency includes retrieval, model calls, retry time and validation.
- This initial small balanced sample provides exploratory measurements. Semantic scores are explicitly pending human review.
