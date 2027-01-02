# Phase 5.6 — Retrieval configuration experiments

Run at 2027-01-02T09:23:33.156382+00:00. [Full records](configuration-comparison.json)

- Current local RAG configuration: hybrid, threshold 0.45; existing chunk and candidate budgets.
- Embedding model: `ollama:embeddinggemma:300m:768:retrieval-v1` (`85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`).
- Dataset SHA-256: `7678b27048face22210df2af981db63d0fbec2b4a5adb8ffd871058e5aeb9ff8`.
- Baseline snapshot SHA-256: `6cb4fb3e6b9c1efa08ea736be495076ce2b802f0bb107c584bf11f14daa5c8e5`.
- 15 tuning cases and 15 evaluation cases; all cases overlap, no held-out set.
- Document metric K=3, independent of the evidence chunk budget.
- 20 document embedding batches, 15 shared query embedding attempts.
- Median query embedding time: 23.622 ms.

## Configuration and isolated corpus

| Name | Control | Retrieval | Chunk strategy | Size | Overlap | Top-K | Candidate K | Threshold |
|---|---|---|---|---:|---:|---:|---:|---:|
| baseline | — | hybrid | fixed | 800 | 100 | 3 | 10 | 0.45 |
| chunk_400 | baseline | hybrid | fixed | 400 | 100 | 3 | 10 | 0.45 |
| chunk_1200 | baseline | hybrid | fixed | 1200 | 100 | 3 | 10 | 0.45 |
| overlap_0 | baseline | hybrid | fixed | 800 | 0 | 3 | 10 | 0.45 |
| overlap_200 | baseline | hybrid | fixed | 800 | 200 | 3 | 10 | 0.45 |
| paragraph | overlap_0 | hybrid | paragraph | 800 | 0 | 3 | 10 | 0.45 |
| top_k_2 | baseline | hybrid | fixed | 800 | 100 | 2 | 10 | 0.45 |
| top_k_5 | baseline | hybrid | fixed | 800 | 100 | 5 | 10 | 0.45 |
| candidate_k_3 | baseline | hybrid | fixed | 800 | 100 | 3 | 3 | 0.45 |
| candidate_k_5 | baseline | hybrid | fixed | 800 | 100 | 3 | 5 | 0.45 |
| threshold_035 | baseline | hybrid | fixed | 800 | 100 | 3 | 10 | 0.35 |
| threshold_060 | baseline | hybrid | fixed | 800 | 100 | 3 | 10 | 0.60 |
| semantic | baseline | semantic | fixed | 800 | 100 | 3 | — | 0.45 |

Each variant differs in one parameter from its listed control. Paragraph chunks use the fixed zero-overlap experiment as the control. Candidate K applies only to hybrid retrieval.

| Chunk configuration | Schema | Documents | Chunks | New embedding batches |
|---|---|---:|---:|---:|
| fixed 800/100 | `evaluation_631da5e1473e4192a98d78f18c3aab6f` | 4 | 7 | 0 |
| fixed 400/100 | `evaluation_62eae95c20064ce48557b65ca9e49ba0` | 4 | 13 | 4 |
| fixed 1200/100 | `evaluation_a1107062e65940f0ac2e93e02410565e` | 4 | 4 | 4 |
| fixed 800/0 | `evaluation_98fd202a01d64da19845b1266f065988` | 4 | 7 | 4 |
| fixed 800/200 | `evaluation_86889ce19ee7406db83cc9561c39fb65` | 4 | 7 | 4 |
| paragraph 800/0 | `evaluation_fe681d3d505f4793a58ffba20eb51778` | 4 | 7 | 4 |

## Matched measurements

15 of 15 cases completed all settings. Document metrics include 12 matched labelled cases; 3 cases have no relevance labels. Exact reference coverage counts full labelled passages contained in a selected excerpt. Context and latency use all matched cases.

| Configuration | Precision@3 | Recall@3 | MRR@3 | Passage coverage | Median retrieval ms | Mean context chars | Empty evidence | Unanswerable with evidence |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.417 | 1.000 | 0.917 | 14/17 | 22.31 | 1773.3 | 0/15 | 3 |
| chunk_400 | 0.361 | 0.875 | 0.819 | 10/17 | 23.95 | 921.6 | 1/15 | 3 |
| chunk_1200 | 0.417 | 1.000 | 1.000 | 13/17 | 22.98 | 1801.6 | 0/15 | 3 |
| overlap_0 | 0.417 | 1.000 | 0.917 | 14/17 | 24.03 | 1766.6 | 0/15 | 3 |
| overlap_200 | 0.389 | 0.958 | 0.917 | 14/17 | 23.15 | 1758.3 | 0/15 | 3 |
| paragraph | 0.389 | 0.917 | 0.833 | 14/17 | 23.30 | 1392.5 | 1/15 | 3 |
| top_k_2 | 0.389 | 0.958 | 0.917 | 12/17 | 23.06 | 1321.6 | 0/15 | 3 |
| top_k_5 | 0.417 | 1.000 | 0.917 | 16/17 | 22.78 | 1970.9 | 0/15 | 3 |
| candidate_k_3 | 0.417 | 1.000 | 0.917 | 14/17 | 23.30 | 1773.3 | 0/15 | 3 |
| candidate_k_5 | 0.417 | 1.000 | 0.917 | 14/17 | 23.21 | 1773.3 | 0/15 | 3 |
| threshold_035 | 0.417 | 1.000 | 0.917 | 14/17 | 23.06 | 2199.9 | 0/15 | 3 |
| threshold_060 | 0.250 | 0.625 | 0.667 | 7/17 | 24.23 | 607.5 | 5/15 | 1 |
| semantic | 0.417 | 1.000 | 0.917 | 14/17 | 11.66 | 1773.3 | 0/15 | 3 |

### Changes relative to each control

Positive or negative differences below use the measured values from the listed control.

| Configuration | Control | Δ recall@3 | Δ MRR@3 | Δ covered passages | Δ mean context chars | Δ empty cases |
|---|---|---:|---:|---:|---:|---:|
| chunk_400 | baseline | -0.125 | -0.097 | -4 | -851.7 | +1 |
| chunk_1200 | baseline | +0.000 | +0.083 | -1 | +28.3 | +0 |
| overlap_0 | baseline | +0.000 | +0.000 | +0 | -6.7 | +0 |
| overlap_200 | baseline | -0.042 | +0.000 | +0 | -15.0 | +0 |
| paragraph | overlap_0 | -0.083 | -0.083 | +0 | -374.1 | +1 |
| top_k_2 | baseline | -0.042 | +0.000 | -2 | -451.7 | +0 |
| top_k_5 | baseline | +0.000 | +0.000 | +2 | +197.7 | +0 |
| candidate_k_3 | baseline | +0.000 | +0.000 | +0 | +0.0 | +0 |
| candidate_k_5 | baseline | +0.000 | +0.000 | +0 | +0.0 | +0 |
| threshold_035 | baseline | +0.000 | +0.000 | +0 | +426.7 | +0 |
| threshold_060 | baseline | -0.375 | -0.250 | -7 | -1165.8 | +5 |
| semantic | baseline | +0.000 | +0.000 | +0 | +0.0 | +0 |

### Retrieval gaps and failures

- baseline: incomplete document recall none; incomplete reference coverage eval-04, eval-09, eval-12; empty evidence none; errors none.
- chunk_400: incomplete document recall eval-04, eval-11; incomplete reference coverage eval-04, eval-07, eval-08, eval-10, eval-11, eval-12; empty evidence eval-11; errors none.
- chunk_1200: incomplete document recall none; incomplete reference coverage eval-04, eval-07, eval-09, eval-12; empty evidence none; errors none.
- overlap_0: incomplete document recall none; incomplete reference coverage eval-04, eval-09, eval-12; empty evidence none; errors none.
- overlap_200: incomplete document recall eval-04; incomplete reference coverage eval-04, eval-09, eval-12; empty evidence none; errors none.
- paragraph: incomplete document recall eval-11; incomplete reference coverage eval-04, eval-11, eval-12; empty evidence eval-11; errors none.
- top_k_2: incomplete document recall eval-04; incomplete reference coverage eval-04, eval-07, eval-09, eval-12; empty evidence none; errors none.
- top_k_5: incomplete document recall none; incomplete reference coverage eval-09; empty evidence none; errors none.
- candidate_k_3: incomplete document recall none; incomplete reference coverage eval-04, eval-09, eval-12; empty evidence none; errors none.
- candidate_k_5: incomplete document recall none; incomplete reference coverage eval-04, eval-09, eval-12; empty evidence none; errors none.
- threshold_035: incomplete document recall none; incomplete reference coverage eval-04, eval-09, eval-12; empty evidence none; errors none.
- threshold_060: incomplete document recall eval-02, eval-04, eval-07, eval-08, eval-11; incomplete reference coverage eval-02, eval-04, eval-07, eval-08, eval-09, eval-11, eval-12; empty evidence eval-02, eval-08, eval-11, eval-13, eval-15; errors none.
- semantic: incomplete document recall none; incomplete reference coverage eval-04, eval-09, eval-12; empty evidence none; errors none.

## Exploratory recommendation

Recommended setting for further offline evaluation: **top_k_5**.
- hybrid retrieval, fixed 800/100 chunks, top-K 5, candidate K 10, threshold 0.45.
- Recall@3 1.000 → 1.000; MRR@3 0.917 → 0.917; reference coverage 14/17 → 16/17.
- Mean context 1773.3 → 1970.9 characters; median retrieval 22.31 → 22.78 ms.
- Selection rule: Preserve baseline document metrics and exact reference coverage; do not increase labelled empty evidence or unanswerable evidence. Prefer better reference coverage, then recall/MRR/precision, fewer unanswerable evidence cases, lower mean context, one search branch, lower hybrid candidate budget, and finally the baseline.
- Within the existing application chunk and citation budgets, the preferred tested setting is **semantic** (semantic retrieval, threshold 0.45). It measured recall@3 1.000, reference coverage 14/17, and median retrieval 11.66 ms.
- This recommendation is specific to the tested local configurations and overlapping dataset.

## Method, trade-offs and limitations

- Searches use the existing exact pgvector and PostgreSQL full-text implementations, RRF and semantic eligibility. Each configuration performs its own searches with the same cached query vector; measured retrieval time excludes the shared embedding and reporting.
- The baseline index is read-only and reused. Changed chunk settings create a fresh isolated schema once per distinct configuration. Top-K, candidate and threshold changes reuse the same index.
- Context measures the sum of evidence excerpt characters after the existing 800-character per-chunk cap, retaining repeated text across overlapping chunks. The full source files total 3525 characters; no-RAG has no supplied evidence. Characters are a context-size proxy, with no new generation/token measurements.
- Larger chunks can improve document-level retrieval while truncating a relevant passage; smaller chunks and overlap affect the number and completeness of available excerpts. Higher thresholds and smaller budgets can remove labelled evidence, whereas lower thresholds can supply more unlabelled context.
- Unanswerable cases have no document relevance labels. Empty evidence frequency and unanswerable evidence presence are retrieval-level signals; semantic abstention remains unreviewed.
- Configurations ran sequentially with a rotating order per question, after indexing. Database caches were not flushed, no separate warm-up or repeated timing run was used. Latency is exploratory.
- Top-K above three is an offline context experiment. The application still caps evidence and citation IDs at three. No production default was changed.
- All 15 questions are shared between tuning and evaluation. The four-document corpus is too small for a held-out comparison or confidence in generalization.
- No LLM generation or Gemini calls were made. The Step 5.4 answer evaluation remains the separate with/without-RAG generation baseline.
