# RAG evaluation dataset

Phase 5.1 provides a manually labelled dataset for offline evaluation. It is independent of the recommendation application and uses the existing Pydantic dependency.

## Corpus

The `corpus` manifest in [dataset.json](dataset.json) lists exactly four files, relative to the repository's `docs/` directory.

- `knowledge/architecture-guidelines.md`
- `samples/harborline-product-spec.md`
- `samples/harborline-api-spec.md`
- `samples/harborline-architecture-spec.md`

Use the files from the same repository revision as the dataset. These specifications describe a sample application. Their presence in the repository does not establish that they are indexed in any database. Later experiments will need to prepare an isolated local corpus from this manifest.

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

## Validate locally

From `backend/`, with the existing Python environment active:

```sh
python -c "from evaluation.dataset import load_dataset; print(len(load_dataset().cases))"
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_evaluation_dataset.py
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_evaluation_metrics.py
```

The dataset contains no model-generated labels. Validation reads local JSON and Markdown files only. Metric tests use predetermined rankings. Actual retrieval, generation and grading results have yet to be measured.
