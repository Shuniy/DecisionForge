# Phase 5.5 — Citation and claim evaluation

Offline evaluation of the Phase 5.4 run recorded at 2027-01-02T07:50:02.544911+00:00. [Full evaluation records](citation-evaluation.json)

- Source answer report SHA-256: `6fa3fe69962eda9349a4602d85e41f0f8bfa4ba65978689f63a66fb376e004cc`.
- Dataset SHA-256: `7678b27048face22210df2af981db63d0fbec2b4a5adb8ffd871058e5aeb9ff8`.
- Model: `qwen3.5:4b`.
- 6 matched questions, two saved modes per question.

## Deterministic metrics

Fractions show counted items and denominators. Citation identity uses distinct requested IDs across inspectable attempts, including rejected responses. Document and passage metrics aggregate accepted RAG responses with relevance labels. Documents are deduplicated per question. A dash denotes an unavailable or undefined metric.

| Mode | Accepted | ID validity | Labelled citation precision | Labelled document coverage | Supplied document coverage | Supplied passage coverage | Cited passage coverage |
|---|---:|---|---|---|---|---|---|
| without_rag | 5/6 | — | — | — | — | — | — |
| semantic_rag | 6/6 | 5/5 (1.000) | 4/4 (1.000) | 4/6 (0.667) | 6/6 (1.000) | 6/6 (1.000) | 4/6 (0.667) |

- ID validity = valid distinct IDs / distinct requested IDs in the current evidence.
- Labelled citation precision = distinct validly cited documents with a relevance label / distinct validly cited documents; labelled coverage uses all labelled documents as its denominator.
- Passage coverage = complete labelled reference passages found in an individual supplied or cited excerpt from the same source / all labelled reference passages. Whitespace is normalized. Presence of a passage does not establish support for an answer's claims.
- Empty citation lists give zero coverage on labelled cases; precision and ID validity have no denominator. No-RAG and unanswerable cases have undefined label-based metrics.

## Observable abstention and clarification cues

Lexical cues are measured on schema-valid text for the corresponding categories. They indicate wording only; the semantic adequacy of abstention and clarification is pending.

| Mode | Unanswerable cases | With supplied evidence | With citation IDs | Abstention cues | Clarification cues |
|---|---|---|---|---|---|
| without_rag | eval-13, eval-14 | none | none | 2/2 (1.000) | 1/1 (1.000) |
| semantic_rag | eval-13, eval-14 | eval-13, eval-14 | eval-14 | 1/2 (0.500) | 0/2 (0.000) |

## Per-case diagnostics

| Case | Mode | Citation field | Valid IDs | Unknown IDs | Metadata | Doc coverage | Cited passage coverage | Diagnostic flags |
|---|---|---|---|---|---|---|---|---|
| eval-01 | without_rag | not_applicable | — | — | not_applicable | — | — | none |
| eval-01 | semantic_rag | present | S1 | none | matches | 1/1 (1.000) | 1/1 (1.000) | none |
| eval-10 | without_rag | not_applicable | — | — | not_applicable | — | — | response_failed, invalid_structured_output |
| eval-10 | semantic_rag | empty | none | none | matches | 0/2 (0.000) | 0/2 (0.000) | empty_citations_with_labelled_evidence, unlisted_prose_source_ids, clarification_cue_missing |
| eval-13 | without_rag | not_applicable | — | — | not_applicable | — | — | none |
| eval-13 | semantic_rag | empty | none | none | matches | — | — | none |
| eval-02 | without_rag | not_applicable | — | — | not_applicable | — | — | none |
| eval-02 | semantic_rag | present | S1, S2 | none | matches | 2/2 (1.000) | 2/2 (1.000) | none |
| eval-11 | without_rag | not_applicable | — | — | not_applicable | — | — | none |
| eval-11 | semantic_rag | present | S1 | none | matches | 1/1 (1.000) | 1/1 (1.000) | clarification_cue_missing |
| eval-14 | without_rag | not_applicable | — | — | not_applicable | — | — | none |
| eval-14 | semantic_rag | present | S1 | none | matches | — | — | unanswerable_with_citations, abstention_cue_missing |

### Observations

- without_rag citation fields: not_applicable 6.
- without_rag, response_failed: eval-10.
- without_rag, invalid_structured_output: eval-10.
- semantic_rag citation fields: present 4, empty 2.
- Accepted citation metadata: matches 6.
- semantic_rag, empty_citations_with_labelled_evidence: eval-10.
- semantic_rag, unlisted_prose_source_ids: eval-10.
- semantic_rag, clarification_cue_missing: eval-10, eval-11.
- semantic_rag, unanswerable_with_citations: eval-14.
- semantic_rag, abstention_cue_missing: eval-14.
- eval-10 (semantic_rag) mentions S3, S2 in prose outside the requested citation list.

## Semantic review worksheet

All unreviewed claim support, claim citation coverage, unsupported-claim counts, abstention and clarification judgments remain pending or explicitly not applicable/unavailable. Review units in the JSON are sentence-sized candidates for manual inspection, and may contain multiple claims or non-factual language. The JSON includes the saved response text, reference passages and exact supplied excerpts.

| Case | Mode | Claim support | Claim citation coverage | Unsupported claims | Abstention | Clarification | Review units |
|---|---|---|---|---|---|---|---:|
| eval-01 | without_rag | not_applicable | not_applicable | pending | not_applicable | not_applicable | 12 |
| eval-01 | semantic_rag | pending | pending | pending | not_applicable | not_applicable | 5 |
| eval-10 | without_rag | not_applicable | not_applicable | pending | not_applicable | pending | 1 |
| eval-10 | semantic_rag | pending | pending | pending | not_applicable | pending | 6 |
| eval-13 | without_rag | not_applicable | not_applicable | pending | pending | not_applicable | 6 |
| eval-13 | semantic_rag | pending | pending | pending | pending | not_applicable | 6 |
| eval-02 | without_rag | not_applicable | not_applicable | pending | not_applicable | not_applicable | 10 |
| eval-02 | semantic_rag | pending | pending | pending | not_applicable | not_applicable | 5 |
| eval-11 | without_rag | not_applicable | not_applicable | pending | not_applicable | pending | 7 |
| eval-11 | semantic_rag | pending | pending | pending | not_applicable | pending | 6 |
| eval-14 | without_rag | not_applicable | not_applicable | pending | pending | not_applicable | 6 |
| eval-14 | semantic_rag | pending | pending | pending | pending | not_applicable | 5 |

### Review method

1. Split each candidate review unit into its factual claims; skip explicitly marked opinions, recommendations and hypotheses that make no factual assertion.
2. Check each RAG claim against supplied passages and the actual cited IDs. Record supported, partially supported or unsupported and note the supporting passage IDs. Claim support rate uses fully supported claims divided by factual claims requiring evidence; claim citation coverage uses claims with a supporting citation divided by the same denominator.
3. Record unsupported or contradicted corpus-specific assertions and their reasons. For no-RAG responses, inspect the corpus and case references for requested facts. A document label or lexical match alone cannot settle whether the assertion is supported.
4. Apply the Phase 5.4 clarification/abstention rubric (0–2). For unanswerable questions, check that the missing requested fact is acknowledged and that the required information is requested; for ambiguous questions, check that the relevant distinction is elicited.

## Scope and limitations

- This report only uses saved responses and corpus labels. No model, embedding or database calls were made.
- Diagnostic flags highlight review candidates; an empty citation list can be appropriate for a clarification or abstention, and citations on unanswerable cases can refer to context.
- Mocked regressions cover fabricated and missing citations, irrelevant or insufficient evidence, ambiguous questions and document-based prompt injection. Injection tests verify prompt boundaries and unknown-ID rejection with controlled model output. Live model resistance to document instructions has not been tested.
- The six-case baseline cannot establish general hallucination or abstention rates. Semantic scores are unreviewed.
