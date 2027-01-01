# ADR-001: LLM Provider and Model Selection

## Status
Accepted

## Context
DecisionForge requires LLM inference for local development
and cloud deployment while minimising operating costs.

## Alternatives
1. Local inference using Ollama.
2. Hosted inference using Gemini.
3. Self-hosted inference on cloud infrastructure.

## Decision
- Use Ollama for local development.
- Use Gemini for cloud deployment.
- Maintain a provider-independent application architecture.

The local model is selected based on benchmark results
and manual response quality assessment.

## Rationale
- Existing local hardware supports development.
- Gemini avoids dedicated model-hosting infrastructure.
- Provider abstraction reduces switching costs.

## Evidence
See model-selection.md and the benchmark results.

## Consequences
- Local and hosted models may produce different outputs.
- Hosted inference depends on external API availability.
- API quotas constrain cloud generation capacity.
- Model selection must be revisited as requirements change.