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

## Validate locally

From `backend/`, with the existing Python environment active:

```sh
python -c "from evaluation.dataset import load_dataset; print(len(load_dataset().cases))"
LLM_PROVIDER=mock RAG_ENABLED=false python -m pytest -v tests/test_evaluation_dataset.py
```

The dataset contains no model-generated labels. Validation reads local JSON and Markdown files only. Retrieval, generation and grading results have yet to be measured.
