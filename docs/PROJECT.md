# DecisionForge — project specification

## Purpose

DecisionForge is an AI architecture and decision intelligence platform. It helps engineers understand system requirements, retrieve technical evidence, compare design options and eventually produce an explainable Architecture Decision Record (ADR). It is also a practical learning project covering applied LLM engineering, RAG, evaluation, agents, model adaptation, deployment and scaling.

The learning objective is to understand why components are introduced, how they interact, what alternatives exist, and how to evaluate design decisions. The system evolves through one repository in small, testable steps. The target user is an engineer exploring architecture choices, not a consumer of fully automated or guaranteed-correct decisions.

## User journey

1. A user describes an application, constraints and priorities.
2. The assistant gives a structured architecture recommendation and explains trade-offs; follow-up questions reuse recent context.
3. If RAG is enabled, the system retrieves passages from an indexed technical corpus and returns verifiable source references for model-selected citations.
4. In local development, an authorised operator can upload and list documents. The hosted demo uses a curated, separately indexed corpus and restricts access.
5. Planned: the user specifies alternatives and criteria, receives evidence-backed scores and an ADR, and reviews or approves the result. Optional agents research and challenge assumptions, not replace deterministic calculations or human judgement.

## Requirements and acceptance

| Area | Current scope (Phases 1–4) | Target scope |
|---|---|---|
| Recommendation | Validated REST input/output; provider abstraction; recent conversation context | Clarification, structured options, trade-offs and ADR |
| Knowledge | PDF/Markdown/TXT extraction, chunking, embedding, database, semantic/hybrid search | Evaluated corpus, retrieval/citation quality, calibrated relevance and safe abstention |
| Evidence | Retrieved source IDs enriched by backend | Explicit support checks, uncertainty and evaluation |
| Decision logic | LLM recommendation | Deterministic weighted criteria, visible assumptions, missing values and sensitivity analysis |
| Agents | Not implemented | Optional bounded workflows, tools, human review, multi-agent comparison, MCP |
| Operations | Local and hosted configuration, basic tests, quota limits and logs | Background jobs, reproducible CI/CD, monitoring, controlled scaling and security |
| Evaluation | Model benchmarking | RAG dataset, retrieval/generation metrics, comparison reports, regression checks |

### Non-functional requirements

- Simple modular architecture, minimal dependencies, understandable code and SOLID where useful.
- Predictable API contracts, safe validation, bounded requests and retries, meaningful errors.
- No undocumented claims about correctness, fairness, latency, cost, traffic capacity or scalability.
- Local development must be inexpensive; hosted inference is limited by configured free-tier budgets. No automatic live provider calls during tests.
- Preserve traceability from chunks to source filename/page/position. Source existence is not proof of support.
- Keep secrets server-side; treat documents as untrusted. The current shared curated demo is not a multi-tenant production service.
- Measure quality and performance before introducing infrastructure or complex agents. Use held-out cases for final evaluation where feasible.
- Prefer reproducibility: versioned dataset/corpus, config, model identity, test and benchmark output, and ADRs.

## Scope boundaries

The platform does not yet provide production-scale multi-user data isolation, autonomous deployment, guaranteed truthful answers, or automatic model training. The learning experiments in later phases do not need to become default production dependencies. Harborline is a sample domain used for evaluating the assistant, not a separate application to build.

## Source of truth

- [Architecture](ARCHITECTURE.md): as-built components and planned boundaries.
- [Roadmap](ROADMAP.md): ordered phase and step specifications.
- [Progress](PROGRESS.md): implementation/verification records.
- [Concepts](CONCEPTS.md): cumulative learning inventory.
- [Model-selection ADR](adr/001-model-selection.md) and [benchmark report](model-selection.md): existing evidence.
- [Agent instructions](../AGENTS.md): implementation rules.
