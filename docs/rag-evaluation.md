# DecisionForge — Phase 5 RAG evaluation

**Status:** Evaluation framework, local experiments and offline verification complete. The [proposed retrieval ADR](adr/002-retrieval-strategy.md) records the recommended configuration. Human semantic review and evaluation on independent questions remain pending.

## Summary

The local corpus contains four documents and 15 questions. Across the 12 labelled questions, semantic and hybrid retrieval both achieved document recall@3 of 1.000 and MRR@3 of 0.917. The existing keyword query achieved recall@3 of 0.167. A subsequent 13-setting sweep found that semantic retrieval preserved the hybrid baseline's document metrics and reference-passage coverage with a median retrieval time of 11.66 ms compared with 22.31 ms for hybrid.

The six-question generation comparison retained one invalid no-RAG response and six schema-valid semantic RAG responses. All five structured citation IDs in the RAG responses resolved, with all six reference passages supplied but only four covered by cited excerpts. These measurements leave answer correctness, actual claim support, hallucination and abstention quality for human review.

The preferred setting compatible with the current application is semantic retrieval, fixed 800-character chunks, 100-character overlap, top-K 3 and threshold 0.45. A separate offline candidate at top-K 5 increased exact reference-passage coverage from 14/17 to 16/17 and mean context from 1,773.3 to 1,970.9 characters. The current API and citation schema cap evidence at three chunks.

## 1. Evidence and provenance

The following artifacts are the measured source of the consolidated results. The raw JSON files retain actual per-case rankings, responses, evidence, timings, configurations and failure records.

| Step | Readable report | Raw results | Recorded run (UTC) |
|---|---|---|---|
| 5.3 Retrieval | [Retrieval comparison](../backend/evaluation/results/retrieval-comparison.md) | [JSON](../backend/evaluation/results/retrieval-comparison.json) | 2027-01-02 06:44:13 |
| 5.4 Generation | [Answer comparison](../backend/evaluation/results/answer-comparison.md) | [JSON](../backend/evaluation/results/answer-comparison.json) | 2027-01-02 07:50:02 |
| 5.5 Citation evaluation | [Citation evaluation](../backend/evaluation/results/citation-evaluation.md) | [JSON](../backend/evaluation/results/citation-evaluation.json) | Offline analysis of 5.4 |
| 5.6 Configuration | [Configuration comparison](../backend/evaluation/results/configuration-comparison.md) | [JSON](../backend/evaluation/results/configuration-comparison.json) | 2027-01-02 09:23:33 |

All four records use [dataset.json](../backend/evaluation/dataset.json) with SHA-256 `7678b27048face22210df2af981db63d0fbec2b4a5adb8ffd871058e5aeb9ff8`. The artifact hashes below identify the exact inputs consolidated here.

| Raw artifact | SHA-256 |
|---|---|
| retrieval-comparison.json | `6cb4fb3e6b9c1efa08ea736be495076ce2b802f0bb107c584bf11f14daa5c8e5` |
| answer-comparison.json | `6fa3fe69962eda9349a4602d85e41f0f8bfa4ba65978689f63a66fb376e004cc` |
| citation-evaluation.json | `c89e760c1d1954dcb43fbf0b407d46839ce1a5f94c8ff0751a09984ab003d319` |
| configuration-comparison.json | `0cce1d4a37ba6236e314bae764abca04f5cc117e419d86b464b819db6d8a25ed` |

The answer and configuration runs reference the same retrieval snapshot by its SHA-256, and the citation analysis references the saved answer report by its SHA-256.

### Corpus and labels (5.1)

| Source relative to `docs/` | Baseline chunks | SHA-256 |
|---|---:|---|
| [knowledge/architecture-guidelines.md](knowledge/architecture-guidelines.md) | 1 | `09f304b51faff52b59ffc1407bae0fb0130d676c50798f7aa21c0074509b639b` |
| [samples/harborline-product-spec.md](samples/harborline-product-spec.md) | 2 | `d4c359a35b0c7d9a709c692d8ca573d3f0b376af405637ad0ba351d487fb2e2c` |
| [samples/harborline-api-spec.md](samples/harborline-api-spec.md) | 2 | `18788ec8f417756b054f32a171d994c36f9fead60f2a6c7cae168da02f218c02` |
| [samples/harborline-architecture-spec.md](samples/harborline-architecture-spec.md) | 2 | `a1019645c432084adb61a5db92e488628f822484e92cab8510438351bd992107` |

The dataset contains 9 answerable, 3 ambiguous and 3 unanswerable cases, with 15 question/document relevance associations and 17 labelled reference passages. Answerable cases have manually grounded reference facts, ambiguous cases identify distinctions for clarification, and unanswerable cases ask for information absent from this corpus. Labels are corpus-relative document paths and supporting text, so they remain stable when chunks are re-indexed.

All 15 cases are shared between the retrieval comparison and tuning/evaluation in the configuration sweep. The answer and citation studies use six of these same questions, two per category. There is no held-out evaluation set.

### Environment

| Component | Recorded configuration |
|---|---|
| Offline verification runtime | Python 3.14.8, pytest 9.2.0 at Step 5.7 revision `0522aad` plus documentation changes |
| Database | Local PostgreSQL 17.12, pgvector 1.0.0, dedicated evaluation Docker Compose project on `127.0.0.1:5434` |
| Baseline schema | `evaluation_631da5e1473e4192a98d78f18c3aab6f`, 4 documents, 7 chunks |
| Embedding model | `ollama:embeddinggemma:300m:768:retrieval-v1`, normalized 768-dimensional vectors |
| Embedding digest | `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1` |
| Generation model | Local Ollama `qwen3.5:4b`, thinking disabled, 1,000 output-token cap, 120-second timeout |
| Generation digest | `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13` |
| Baseline chunking | Fixed 800 characters, 100-character overlap, embedding batches of 16 |
| Baseline evidence policy | Top-K 3 chunks, hybrid candidate K 10 per branch, minimum cosine similarity 0.45, 800-character excerpt cap |

The application source defaults to semantic retrieval when RAG is enabled; the local development configuration used hybrid at threshold 0.45 for the Step 5.6 baseline. The answer comparison explicitly used semantic RAG. The provider/index isolation and existing application request limits remained in place.

Recorded historical calls total 60 Ollama embedding calls (24 document batches and 36 query calls) and 12 local Ollama generation calls. There were zero Gemini calls in Phase 5. The Phase 5.7 verification itself reads saved files and uses mocked tests.

## 2. Evaluation methodology and metric definitions (5.2)

The document-level metric cutoff is fixed at K=3, including when the configuration sweep changes the selected evidence chunk budget. Ranked chunks are mapped to corpus-relative paths and deduplicated by first occurrence before applying the cutoff. H is the count of distinct relevant documents among these top K documents, and R is the count of all distinct labelled documents for the case.

| Metric | Definition |
|---|---|
| Precision@K | H / K, including fewer than K results |
| Recall@K | H / R |
| Hit rate@K | Mean per-case indicator for at least one relevant document |
| MRR@K | Mean reciprocal rank of the first relevant document, with zero for a miss |
| Exact reference-passage coverage | Complete labelled passages found in an individual same-source excerpt / total labelled passages, with whitespace normalization |
| Citation ID validity | Valid distinct requested IDs / distinct requested IDs in the case's supplied evidence |
| Labelled citation precision | Distinct validly cited labelled documents / distinct validly cited documents |
| Labelled citation coverage | Distinct labelled cited documents / all distinct labelled documents |
| Citation metadata consistency | Accepted citations match metadata resolved by the existing request-scoped resolver |
| Context size | Sum of selected evidence excerpt characters after the 800-character cap, including repeated overlap |
| Empty evidence | Successful retrieval cases supplying zero eligible chunks |

Document retrieval metrics use macro averages of matched successful cases with relevance labels. Labelled empty retrievals score zero, while cases without labels have undefined relevance metrics and are reported separately. Citation and exact reference-passage aggregate fractions use summed per-case numerators and denominators. Citation identity includes inspectable rejected attempts; document and passage citation measures use accepted, labelled RAG responses. A full reference passage's presence is a measurable grounding opportunity. Whether the answer claims it correctly or whether a cited excerpt supports the answer requires semantic review.

Retrieval timings exclude the shared query embedding. The Step 5.3 hybrid time sums its two measured searches and fusion; the Step 5.6 runner measures the complete retrieval policy per setting. These timings may include local database connection setup, and comparisons are interpreted within each run. Generation medians in Step 5.4 include the retrieval for semantic RAG, model calls and validation; the paired accepted subset is used for token and latency comparisons.

## 3. Retrieval baseline (5.3)

The comparison reused one query embedding across semantic, keyword and hybrid rankings for each of 15 questions. Each search branch returned up to 10 chunks, and RRF combined those two branches. In the unfiltered comparison each strategy could supply up to 10 ranked chunks before document deduplication and metric K=3. In the eligible comparison semantic took the first three chunks and applied threshold 0.45; hybrid applied the threshold during RRF and selected three. The keyword eligible view used the analogous cutoff for comparison.

All 15 questions completed both views. The four-source baseline required four document embedding batches and 15 query embeddings. Median query embedding time was 19.198 ms.

| Strategy | View | Precision@3 | Recall@3 | Hit rate@3 | MRR@3 | Median retrieval ms |
|---|---|---:|---:|---:|---:|---:|
| Semantic | Unfiltered | 0.417 | 1.000 | 1.000 | 0.917 | 16.562 |
| Semantic | Eligible | 0.417 | 1.000 | 1.000 | 0.917 | 16.563 |
| Keyword | Unfiltered | 0.056 | 0.167 | 0.167 | 0.167 | 15.707 |
| Keyword | Eligible | 0.056 | 0.167 | 0.167 | 0.167 | 15.707 |
| Hybrid | Unfiltered | 0.417 | 1.000 | 1.000 | 0.917 | 32.335 |
| Hybrid | Eligible | 0.417 | 1.000 | 1.000 | 0.917 | 32.321 |

All relevance metrics in the table cover the 12 labelled questions. Keyword selection is PostgreSQL full-text rank with cosine-distance tie-breaking. Its unfiltered view applies no cosine eligibility cutoff.

- The keyword branch returned no chunks for 13/15 questions. The full natural-language question is passed to `websearch_to_tsquery('english', ...)`; a read-only SQL check for eval-01 observed conjunctions between many query terms. This restricts the available matches for these questions.
- Semantic and hybrid produced identical ordered top-document lists on all 15 questions in both views. The extra hybrid search branch increased measured retrieval time without improving these document metrics.
- Applying the eligibility threshold preserved measured labelled recall. Semantic and hybrid still supplied evidence for all three unanswerable cases. Keyword produced no evidence for them, but also missed ten labelled questions.

## 4. Generated answers (5.4)

The six-question balanced subset comprised eval-01 and eval-02 (answerable), eval-10 and eval-11 (ambiguous), and eval-13 and eval-14 (unanswerable). Both runs used the same question without history and the production recommendation service with the same generation model; semantic RAG added the existing evidence instructions, retrieved excerpts and RAG response schema. The mode order alternated by question. The verified baseline snapshot was opened read-only.

All 12 Ollama model calls completed, with 6 query embedding calls for RAG and no re-indexing.

| Measure | Without RAG | Semantic RAG |
|---|---:|---:|
| Schema-valid and accepted responses | 5/6 | 6/6 |
| Factual markers matched on paired answerable cases | 1/3 | 2/3 |
| Median end-to-end latency (ms) | 4,434.17 | 5,009.88 |
| Median input tokens | 156 | 473 |
| Median output tokens | 162 | 136 |

Latency/token medians cover the five questions both modes accepted. Marker counts cover the two paired accepted answerable cases. The no-RAG response to eval-10 reached the 1,000-token cap and returned incomplete JSON. It failed structured validation and was retained in the raw report; no invalid-output retry was performed. The semantic RAG response to eval-02 omitted the PostgreSQL 17 marker even though that version appeared in the supplied evidence.

The deterministic marker checks detect specific expected wording. Human correctness, faithfulness, completeness, clarification and abstention reviews are recorded as pending or not applicable, with null scores. The extra RAG instructions and different response schema are part of the production-path comparison. This experiment compares semantic RAG with no RAG and does not measure a generated-answer difference between semantic and hybrid retrieval.

## 5. Citation and claim evaluation (5.5)

Offline analysis of the same six saved pairs used request-local source IDs, the existing citation resolver and corpus-relative labels.

| Measure | Semantic RAG |
|---|---:|
| Requested citation ID validity | 5/5 (1.000) |
| Accepted citation metadata match | 6/6 |
| Labelled document citation precision | 4/4 (1.000) |
| Labelled document citation coverage | 4/6 (0.667) |
| Supplied labelled document coverage | 6/6 (1.000) |
| Supplied exact reference-passage coverage | 6/6 (1.000) |
| Cited exact reference-passage coverage | 4/6 (0.667) |

Labelled citation precision and coverage use the four labelled accepted RAG responses. The two unanswerable cases have no relevance labels and are reported separately. No-RAG has no supplied evidence or citation requirement. The six metadata matches include two empty RAG citation lists, whose ID validity and precision ratios are undefined.

| Observable cue | Without RAG | Semantic RAG |
|---|---:|---:|
| Abstention wording, parsed unanswerable responses | 2/2 | 1/2 |
| Clarification wording, parsed ambiguous responses | 1/1 | 0/2 |

The invalid no-RAG eval-10 response is unavailable for parsed-text cues. These are lexical measurements whose adequacy remains pending. The semantic RAG response to eval-10 supplied both labelled documents but listed no structured citation IDs, despite naming S3 and S2 in prose. Eval-14 cited S1 on an unanswerable question and lacked an observed abstention cue. A citation in an unanswerable response can still accompany a statement about the available context.

Regression tests cover fabricated citation IDs, missing or empty citation fields, irrelevant and insufficient evidence, ambiguous questions and document-based instruction injection. The latter tests that document text stays within the untrusted evidence payload and that an unknown citation ID is rejected for controlled model output. Real model resistance to document injection remains unverified.

Claim support rates, claim-level citation coverage, unsupported claim counts, and the adequacy of abstention and clarification are null/pending in the saved evaluation. The review worksheet retains the response, supplied excerpts and sentence-sized review candidates for a subsequent human assessment. There is no measured hallucination rate.

## 6. Controlled configuration sweep (5.6)

The baseline is the current local hybrid configuration (fixed 800/100, top-K 3, candidate K 10, threshold 0.45). Thirteen settings use one-factor comparisons to their listed control. Paragraph chunking requires zero overlap, so its control is fixed 800/0. The semantic strategy control uses the same chunking, top-K and threshold as the hybrid baseline; candidate K is inapplicable to semantic retrieval.

All 195 comparisons completed (13 settings × 15 questions). The original schema was reused and five distinct changed chunk configurations were indexed once in dedicated schemas. The sweep used 20 document embedding batches and 15 shared query embeddings. Search order rotated by question; the median shared query embedding time was 23.622 ms.

| Setting (change relative to control) | Prec@3 | Recall@3 | Hit@3 | MRR@3 | Exact passages | Median retrieval ms | Mean context chars | Empty / 15 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hybrid baseline | 0.417 | 1.000 | 1.000 | 0.917 | 14/17 | 22.31 | 1,773.3 | 0 |
| Chunk size 400 | 0.361 | 0.875 | 0.917 | 0.819 | 10/17 | 23.95 | 921.6 | 1 |
| Chunk size 1200 | 0.417 | 1.000 | 1.000 | 1.000 | 13/17 | 22.98 | 1,801.6 | 0 |
| Overlap 0 | 0.417 | 1.000 | 1.000 | 0.917 | 14/17 | 24.03 | 1,766.6 | 0 |
| Overlap 200 | 0.389 | 0.958 | 1.000 | 0.917 | 14/17 | 23.15 | 1,758.3 | 0 |
| Paragraph (control overlap 0) | 0.389 | 0.917 | 0.917 | 0.833 | 14/17 | 23.30 | 1,392.5 | 1 |
| Top-K 2 | 0.389 | 0.958 | 1.000 | 0.917 | 12/17 | 23.06 | 1,321.6 | 0 |
| Top-K 5 | 0.417 | 1.000 | 1.000 | 0.917 | 16/17 | 22.78 | 1,970.9 | 0 |
| Candidate K 3 | 0.417 | 1.000 | 1.000 | 0.917 | 14/17 | 23.30 | 1,773.3 | 0 |
| Candidate K 5 | 0.417 | 1.000 | 1.000 | 0.917 | 14/17 | 23.21 | 1,773.3 | 0 |
| Threshold 0.35 | 0.417 | 1.000 | 1.000 | 0.917 | 14/17 | 23.06 | 2,199.9 | 0 |
| Threshold 0.60 | 0.250 | 0.625 | 0.667 | 0.667 | 7/17 | 24.23 | 607.5 | 5 |
| Semantic | 0.417 | 1.000 | 1.000 | 0.917 | 14/17 | 11.66 | 1,773.3 | 0 |

### Trade-offs

- **Retrieval strategy:** semantic matched hybrid on measured document metrics, reference coverage, mean context and evidence presence. Its median retrieval time was around 48% lower in this sweep.
- **Chunking:** 400-character chunks reduced context but lost four passages compared with baseline. The 1200-character chunks improved MRR to 1.000 while exact coverage fell to 13/17 under the existing excerpt cap. Overlap 0 matched baseline quality with negligible context reduction, and overlap 200 slightly reduced document recall. Paragraph chunking reduced context relative to fixed zero overlap but had lower recall and one empty-evidence case.
- **Evidence budget:** top-K 2 reduced context and lost two passages. Top-K 5 recovered reference passages in eval-04 and eval-12, while eval-09 remained incomplete, with an 11.1% increase in mean context. Document-level K stays fixed at 3, explaining the unchanged document metrics.
- **Candidate budget:** K 3 and K 5 produced the same measured quality and context as K 10, with no measured median latency improvement in the seven-chunk fixture.
- **Threshold:** 0.35 supplied more characters without improving labelled recall or passage coverage. At 0.60, two of three unanswerable cases had no evidence, but three labelled questions also lost all evidence and aggregate recall fell to 0.625. The threshold requires model and corpus-specific calibration.

The selection rule requires preserving baseline document metrics and exact reference coverage without increasing labelled empty-evidence cases or unanswerable evidence cases. Among qualifying configurations, it prioritizes reference coverage, document recall/MRR/precision, fewer unanswerable cases with evidence, lower context size, fewer search branches and a smaller hybrid candidate budget. Top-K 5 is the preferred offline candidate under this rule. Restricting to the existing application contract and indexed chunk settings selects semantic retrieval.

The source corpus totals 3,525 characters; a full-corpus prompt would include that source text, and no-RAG has zero supplied evidence characters. These provide context-size reference points for the measured excerpt counts. Long-context generation was not run. The only measured generation comparison remains Step 5.4.

## 7. Limitations and open review

- The four-file corpus is small and synthetic. All 15 questions are used for tuning and evaluation, and the six generation questions overlap them. There is no independent test set, confidence interval or evidence for generalizing the chosen settings.
- Document-level labels do not establish relevant chunk retrieval; exact reference-passage containment may miss passages split by chunk boundaries or expressed differently. Even full passage containment does not establish that a response's claims are supported.
- The fixed 800-character excerpt cap can truncate larger chunks; the character budget is a context proxy. Only Step 5.4 reports measured model token usage.
- Single local runs, different execution orders, model load states, local machine conditions and uncontrolled PostgreSQL cache state limit timing comparisons. No throughput or hosted latency inference follows from these values.
- Three unanswerable cases have no relevance labels. Evidence presence, empty evidence and lexical cues are retrieval and text indicators, with semantic adequacy pending.
- Phase 5.4 used one generation model and local embedding model only. Hosted Gemini vectors and provider behavior were not evaluated; identical vector dimensions do not establish model compatibility.
- Human review of correctness, completeness, faithfulness, claim support, unsupported claims and clarification/abstention remains pending. The saved invalid response and missing citation/marker detections remain part of the record. Tests exercise deterministic boundaries and mock injection behavior; they do not establish live resistance or factual guarantees.

## 8. Reproduction and verification

### A. Verify the saved results without model or database calls

Run from `backend/` using the existing project virtual environment. The following invokes the same aggregation and rendering functions used to create the source reports, and asserts matching results without writing the original artifacts.

```sh
.venv/bin/python - <<'PY'
import json
from hashlib import sha256
from pathlib import Path
from evaluation.dataset import DATASET_PATH, CORPUS_ROOT, load_dataset
from evaluation.comparison import summarize_comparison
from evaluation.answer_comparison import summarize_answers
from evaluation.evaluate_citations import evaluate_saved_answers, render_report as render_citations
from evaluation.configuration import Configuration, configurations, summarize_configurations, recommend_configuration
from evaluation.compare_retrieval import render_report as render_retrieval
from evaluation.compare_answers import render_report as render_answers
from evaluation.sweep_configuration import render_report as render_sweep

base = Path("evaluation/results")
names = ("retrieval-comparison", "answer-comparison", "citation-evaluation", "configuration-comparison")
paths = [base / f"{name}.json" for name in names]
raw = [path.read_bytes() for path in paths]
retrieval, answers, citations, sweep = reports = [json.loads(item) for item in raw]
dataset = load_dataset()
normalize = lambda value: json.loads(json.dumps(value))
assert all(report["dataset_sha256"] == sha256(DATASET_PATH.read_bytes()).hexdigest() for report in reports)
assert answers["corpus_snapshot_sha256"] == sweep["baseline_snapshot_sha256"] == sha256(raw[0]).hexdigest()
assert citations["source_report_sha256"] == sha256(raw[1]).hexdigest()
for corpus in [retrieval["corpus"], answers["corpus"]] + [index["corpus"] for index in sweep["indexes"]]:
    assert [entry["source"] for entry in corpus] == dataset.corpus
    assert all(entry["sha256"] == sha256((CORPUS_ROOT / entry["source"]).read_bytes()).hexdigest() for entry in corpus)
    assert all(entry["embedding_model"] == retrieval["configuration"]["embedding_model_id"] for entry in corpus)
assert retrieval["configuration"]["embedding_model_digest"] == answers["configuration"]["embedding_model_digest"] == sweep["embedding_model_digest"]
assert len(retrieval["cases"]) == 15 and len(answers["cases"]) == len(citations["cases"]) == 6
assert len(sweep["cases"]) == 15 and all(len(case["configurations"]) == 13 for case in sweep["cases"])
assert normalize(summarize_comparison(dataset.cases, retrieval["cases"])) == retrieval["summary"]
assert summarize_answers(answers["cases"]) == answers["summary"]
assert evaluate_saved_answers(paths[1]) == citations
configs = [Configuration(**{key: value for key, value in item.items() if key != "schema"}) for item in sweep["configurations"]]
assert configs == configurations()
assert normalize(summarize_configurations(dataset.cases, configs, sweep["cases"])) == sweep["summary"]
assert recommend_configuration(configs, sweep["summary"]) == sweep["recommendation"]
for path, report, render in zip(paths, reports, (render_retrieval, render_answers, render_citations, render_sweep)):
    assert path.with_suffix(".md").read_text() == render(report, path.name)
for case in answers["cases"]:
    for mode in case["modes"].values():
        assert all(score["score"] is None for score in mode["human_review"]["scores"].values())
for mode in citations["summary"].values():
    assert all(score is None for score in mode["semantic_scores"].values())
assert sweep["tuning_case_ids"] == sweep["evaluation_case_ids"] and not sweep["held_out_case_ids"]
assert sweep["recommendation"]["name"] == "top_k_5" and sweep["recommendation"]["current_contract_candidate"] == "semantic"
print("Verified saved results and pending review fields.")
PY
```

The Phase 5.7 verification passed the equivalent offline checks, including dataset/corpus/model identity, all four recomputed summaries, Markdown regeneration and pending semantic fields.

```sh
env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v tests/test_evaluation_dataset.py tests/test_evaluation_metrics.py tests/test_retrieval_comparison.py tests/test_answer_comparison.py tests/test_citation_evaluation.py tests/test_configuration_sweep.py
env -u TEST_DATABASE_URL LLM_PROVIDER=mock RAG_ENABLED=false .venv/bin/python -m pytest -v
```

Actual results at revision `0522aad` plus Step 5.7 documentation changes: 131 evaluation tests passed; full backend suite 206 passed, 1 skipped (`test_save_document`, opt-in database unset).

### B. Re-run real local experiments (optional)

Use the existing dependencies, installed local models with the digests listed above, and the standalone evaluation database. If the virtual environment does not exist, install the existing backend development requirements first. These commands run the original experiments again, with fresh timing and model output. The Step 5.7 verification used Section A only.

If needed, from `backend/` create the project environment using the existing requirements:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

From `backend/evaluation/`, create the ignored password file once and start the dedicated evaluation database:

```sh
test -e .env || (umask 077; ../.venv/bin/python -c 'import secrets; print("EVALUATION_POSTGRES_PASSWORD=" + secrets.token_urlsafe(24))' > .env)
docker compose --env-file .env -f compose.yaml up -d --wait
```

With Ollama running locally and both models installed (`ollama list`), run from `backend/`. Pick a new output directory for each rerun to retain the original measured reports and earlier reruns.

```sh
.venv/bin/python -m evaluation.compare_retrieval --output evaluation/results/reproduction/retrieval-comparison.json
.venv/bin/python -m evaluation.compare_answers --limit 6 --model qwen3.5:4b --corpus-report evaluation/results/reproduction/retrieval-comparison.json --output evaluation/results/reproduction/answer-comparison.json
.venv/bin/python -m evaluation.evaluate_citations --input evaluation/results/reproduction/answer-comparison.json --output evaluation/results/reproduction/citation-evaluation.json
.venv/bin/python -m evaluation.sweep_configuration --corpus-report evaluation/results/reproduction/retrieval-comparison.json --output evaluation/results/reproduction/configuration-comparison.json
```

Run the commands individually and inspect their status. The recorded generation command returned exit 1 because of a single invalid response and still saved both reports; the offline citation evaluator can use such a saved report. Retrieval/configuration runners create new isolated evaluation schemas as needed. The baseline snapshot for answer and configuration runs must exist in the local evaluation database. No production or hosted dataset is needed.

## 9. Decision and phase completion

The evidence supports proposing the existing semantic strategy and default evidence/chunk budgets for the next production-compatible configuration evaluation. Top-K 5 is an exploratory alternative for passage coverage, requiring deliberate contract changes before use in the application. The [proposed ADR-002](adr/002-retrieval-strategy.md) documents both options and further acceptance criteria.

Phase 5 implementation and recorded measurements are complete through Step 5.7. Semantic claim review, an independent held-out evaluation and hosted validation remain open evidence gaps. No runtime default, local override, hosted configuration or deployment was changed. This consolidation made zero new model, embedding or database calls.
