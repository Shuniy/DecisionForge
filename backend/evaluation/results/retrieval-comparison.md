# Phase 5.3 — Local retrieval comparison

Run at 2027-01-02T06:44:13.015061+00:00. [Full per-case records](retrieval-comparison.json)

- Model: `ollama:embeddinggemma:300m:768:retrieval-v1`
- Ollama model digest: `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`
- PostgreSQL: 17.12 (Debian 17.12-1.pgdg13+1), isolated schema `evaluation_631da5e1473e4192a98d78f18c3aab6f`
- Dataset SHA-256: `7678b27048face22210df2af981db63d0fbec2b4a5adb8ffd871058e5aeb9ff8`
- Chunks: fixed, 800 characters, 100 overlap
- Each search branch: up to 10 candidate chunks. Document metrics at K=3.
- Eligible view: up to 3 chunks, cosine similarity ≥ 0.45.
- Model loaded before indexing: False; before queries: True.
- Indexing: 1425.91 ms. Document embedding batches: 4; query embedding attempts: 15.
- Median query embedding: 19.198 ms.

## Corpus

| Source | Chunks | SHA-256 |
|---|---:|---|
| knowledge/architecture-guidelines.md | 1 | `09f304b51faff52b59ffc1407bae0fb0130d676c50798f7aa21c0074509b639b` |
| samples/harborline-product-spec.md | 2 | `d4c359a35b0c7d9a709c692d8ca573d3f0b376af405637ad0ba351d487fb2e2c` |
| samples/harborline-api-spec.md | 2 | `18788ec8f417756b054f32a171d994c36f9fead60f2a6c7cae168da02f218c02` |
| samples/harborline-architecture-spec.md | 2 | `a1019645c432084adb61a5db92e488628f822484e92cab8510438351bd992107` |

## Document-level metrics

Matched cases: 15 of 15. Metrics average labelled cases only. Latency includes all matched cases.

| Strategy | View | Scored | Precision@3 | Recall@3 | Hit rate@3 | MRR@3 | Median retrieval ms | Failures |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| semantic | unfiltered | 12 | 0.417 | 1.000 | 1.000 | 0.917 | 16.562 | 0 |
| semantic | eligible | 12 | 0.417 | 1.000 | 1.000 | 0.917 | 16.563 | 0 |
| keyword | unfiltered | 12 | 0.056 | 0.167 | 0.167 | 0.167 | 15.707 | 0 |
| keyword | eligible | 12 | 0.056 | 0.167 | 0.167 | 0.167 | 15.707 | 0 |
| hybrid | unfiltered | 12 | 0.417 | 1.000 | 1.000 | 0.917 | 32.335 | 0 |
| hybrid | eligible | 12 | 0.417 | 1.000 | 1.000 | 0.917 | 32.321 | 0 |

## Observations

- The keyword branch returned no chunks for 13 of 15 matched questions. The existing full-text query passes each natural-language question unchanged to PostgreSQL's websearch_to_tsquery. Its multi-term matching can reduce coverage for long questions.
- Semantic and hybrid returned identical ordered top-document lists for 15 of 15 matched cases in the unfiltered view.
- Semantic and hybrid returned identical ordered top-document lists for 15 of 15 matched cases in the eligible view.
- The corpus contains 4 documents and 7 chunks. At document K=3, high recall is attainable on this small corpus.

## Retrieval gaps and ambiguous/unanswerable cases

Unanswerable cases have no relevance labels. Retrieval presence is tracked separately from the metric averages. Off-label results refer to the dataset labels.

| Strategy | View | Incomplete recall | Unanswerable with results | Ambiguous off-label | Ambiguous missing relevance |
|---|---|---|---|---|---|
| semantic | unfiltered | — | eval-13, eval-14, eval-15 | eval-10, eval-11, eval-12 | — |
| semantic | eligible | — | eval-13, eval-14, eval-15 | eval-10, eval-12 | — |
| keyword | unfiltered | eval-01, eval-02, eval-03, eval-04, eval-05, eval-06, eval-07, eval-08, eval-10, eval-12 | — | — | eval-10, eval-12 |
| keyword | eligible | eval-01, eval-02, eval-03, eval-04, eval-05, eval-06, eval-07, eval-08, eval-10, eval-12 | — | — | eval-10, eval-12 |
| hybrid | unfiltered | — | eval-13, eval-14, eval-15 | eval-10, eval-11, eval-12 | — |
| hybrid | eligible | — | eval-13, eval-14, eval-15 | eval-10, eval-12 | — |

## Failures

All cases completed both views of all three strategies.

## Method and limitations

- The unfiltered semantic and keyword lists retain their first 10 candidate chunks; hybrid fuses those lists with the existing RRF implementation and retains up to 10. All three document rankings collapse duplicate paths before metric K.
- Semantic eligibility takes the first three chunks and applies the threshold. Hybrid eligibility applies the threshold during RRF and then takes three chunks. The keyword eligible view applies the analogous top-three threshold for comparison.
- Keyword candidates are ordered by PostgreSQL full-text rank with cosine-distance tie-breaking. Cosine scores are recorded for every returned chunk, including keyword results. The unfiltered keyword view applies no cosine eligibility cutoff.
- Query embeddings are shared. Retrieval elapsed time excludes embedding and report construction. Hybrid time is the sum of the two measured searches and its measured fusion; eligible times also reflect their filtering or fusion.
- Searches ran sequentially in dataset order, semantic then keyword, after indexing. Database caches were not flushed or controlled; there was no separate warm-up. Latency is exploratory and depends on the local machine and order.
- This small corpus has document labels. A retrieved relevant document can still contain the wrong chunk. Off-label or unanswerable retrieval does not establish answer correctness or hallucination.
- No LLM generation was used.
