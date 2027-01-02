# ADR-002 — Retrieval strategy and evidence configuration

## Status

Proposed

## Context

DecisionForge uses exact pgvector cosine similarity for semantic retrieval and PostgreSQL full-text search with Reciprocal Rank Fusion (RRF) for hybrid retrieval. Local configuration during Phase 5.6 selected hybrid, while the application source defaults to semantic retrieval. The application passes at most three evidence excerpts to the model, with an 800-character limit per excerpt and citation IDs S1–S3.

Phase 5 evaluated a fixed four-document corpus with the 768-dimensional Ollama `embeddinggemma:300m` model. The retrieval baseline and 13-setting sweep used all 15 questions, 12 of which have document relevance labels. All 195 configuration/question comparisons completed. The tuning and evaluation sets overlap completely.

The design criteria are preserving measured document and reference-passage coverage, controlling context size and retrieval latency, fitting the existing response contract, and avoiding unnecessary complexity. A document match or a valid citation ID does not guarantee claim support.

## Proposed decision

Recommend the following production-compatible configuration for further local evaluation and approval. It uses the existing implementation and configuration options.

| Setting | Proposal |
|---|---|
| Retrieval strategy | Exact semantic cosine search (`RAG_RETRIEVAL_STRATEGY=semantic`) |
| Chunking | Fixed 800-character chunks, 100-character overlap |
| Evidence top-K | 3 chunks |
| Minimum cosine similarity | 0.45 (`RAG_MIN_SIMILARITY=0.45`), provisional for the measured local embedding model |
| Evidence excerpt limit | 800 characters |
| Candidate K | 10 per branch when the existing hybrid strategy is selected; unused in semantic mode |
| Citation contract | Existing request-scoped S1–S3 validation and enriched source metadata |
| Model identity | Retain the environment's existing provider-specific embedding identity and compatible corpus |

The proposal retains semantic and hybrid implementations as interchangeable retrieval choices. The existing source default is already semantic. Local and hosted overrides, provider/model settings, index data, API contracts and deployment configuration remain as currently configured until an explicit decision to apply this proposal is made.

### Experimental alternative

For further offline evaluation, retain hybrid retrieval at fixed 800/100 chunking, candidate K 10 and threshold 0.45, with top-K increased to 5. It recovered two additional complete reference passages in the measured sweep. Before implementing a higher evidence budget, the three-chunk cap, source ID schema, prompt constraints, token budget, API/frontend handling and associated regression tests would require a coordinated review.

## Alternatives and measured evidence

The [consolidated Phase 5 report](../rag-evaluation.md) and its linked raw records provide the full methodology and results. The following selected configuration measurements use document K=3 from the same Step 5.6 run.

| Configuration | Precision@3 | Recall@3 | MRR@3 | Exact passages | Median retrieval ms | Mean context chars |
|---|---:|---:|---:|---:|---:|---:|
| Current local hybrid, top-K 3 | 0.417 | 1.000 | 0.917 | 14/17 | 22.31 | 1,773.3 |
| Proposed semantic, top-K 3 | 0.417 | 1.000 | 0.917 | 14/17 | 11.66 | 1,773.3 |
| Experimental hybrid, top-K 5 | 0.417 | 1.000 | 0.917 | 16/17 | 22.78 | 1,970.9 |
| Hybrid threshold 0.60 | 0.250 | 0.625 | 0.667 | 7/17 | 24.23 | 607.5 |

1. **Retain hybrid as the regular strategy.** Its lexical branch may help exact terminology in other corpora. In Step 5.3, the current full-question keyword branch returned no chunks for 13/15 questions and the hybrid top-document order matched semantic on all 15 cases. Step 5.6 observed a median retrieval time of 22.31 ms for hybrid compared with 11.66 ms for semantic, with matching measured document metrics, passage coverage and mean context.
2. **Keyword-only retrieval.** Step 5.3 measured recall@3 of 0.167 and MRR@3 of 0.167, compared with 1.000 and 0.917 for semantic. The current full-text query limits coverage of these multi-term natural-language questions.
3. **Change chunking or candidate budgets.** A 400-character chunk reduced mean context but lowered recall to 0.875 and exact coverage to 10/17. A 1200-character chunk raised MRR to 1.000 but exact coverage fell to 13/17 under the existing excerpt cap. Zero overlap gave comparable metrics with negligible context reduction; candidate K 3 and 5 matched the baseline quality and context without measured median latency improvement.
4. **Change the threshold or top-K.** Lowering the threshold to 0.35 supplied more context with no additional reference coverage. Raising it to 0.60 reduced unanswerable cases with evidence from three to one, alongside lower labelled recall and three labelled empty-evidence cases. Top-K 5 recovered the two passages at 11.1% greater mean context, outside the current contract.

The selection rule in the sweep preserves baseline document and exact passage metrics and guards against increased labelled empty evidence or unanswerable evidence. It then prioritizes passage coverage and retrieval quality, context size and branch count. This selects top-K 5 for offline follow-up and semantic retrieval within current application budgets.

## Consequences

- Semantic retrieval uses one search branch and matched the local hybrid baseline on the measured retrieval quality and context indicators. Retaining hybrid as an option allows reevaluation if keyword coverage improves or corpus needs change.
- Keeping the existing chunks and provider-specific index identity avoids re-indexing solely for this strategy selection. Document labels and citation metadata remain consistent with the existing contracts.
- All three unanswerable questions still received evidence under both the baseline and proposed semantic retrieval. Threshold 0.45 is an exploratory local setting requiring calibration on different embeddings or corpora.
- The six-question semantic RAG generation baseline produced 6/6 accepted responses and matched 2/3 factual markers on paired answerable cases. Citation identity was 5/5 and cited reference coverage 4/6 on labelled cases. These results do not quantify claim support, hallucination or abstention correctness; human review scores remain pending.
- The 48% lower median retrieval latency is specific to one small local matched sweep with uncontrolled caches. It does not establish hosted latency or capacity.

## Acceptance and follow-up

The status remains Proposed until reviewed and accepted. The Phase 5 implementation is complete, with the following evaluation gaps relevant to adopting this proposal:

- Review saved generated answers for correctness, claim support, completeness, clarification and abstention with the existing rubric. Retain the invalid no-RAG response on eval-10 and the missing citation/marker examples as regression evidence.
- Use independently labelled, held-out questions and a broader corpus to check relevance and reference coverage, false retrievals and empty-evidence behavior. The current 15-case tuning/evaluation overlap precludes independent validation.
- Repeat matched measurements on the relevant target environment to assess latency, context budget and hybrid contribution. Hosted Gemini embeddings are a separate model space and require their own verification before applying a threshold or strategy recommendation.
- If accepted for local use, the existing strategy flag can select semantic and retain hybrid as a reversible configuration option. Acceptance, rollout and any change to the hosted demo are separate decisions.

## References

- [Phase 5 evaluation report](../rag-evaluation.md)
- [Retrieval comparison](../../backend/evaluation/results/retrieval-comparison.md)
- [Configuration comparison](../../backend/evaluation/results/configuration-comparison.md)
- [Answer comparison](../../backend/evaluation/results/answer-comparison.md) and [citation evaluation](../../backend/evaluation/results/citation-evaluation.md)
- [ADR-001 — LLM provider and model selection](001-model-selection.md)
