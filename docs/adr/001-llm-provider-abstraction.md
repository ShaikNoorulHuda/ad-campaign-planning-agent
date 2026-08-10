# ADR-001: LLM Provider Abstraction

## Status
Accepted

## Context
The target role is Azure-first (Azure OpenAI, Microsoft 365 Copilot), but a
Copilot engineer needs to demonstrate the design isn't locked to one
vendor's SDK — and this project also needed to run with zero API keys for
a fast local demo.

## Decision
Define `agent.providers.base.LLMProvider` as an abstract interface
(`chat(messages, tools, system) -> ProviderResponse`) with three
implementations: `MockProvider` (deterministic policy engine, default,
zero keys), `AnthropicProvider`, and `AzureOpenAIProvider`. A single
factory (`agent.providers.factory.build_provider`) switches on
`settings.llm_provider`. `agent/loop.py` — the orchestration core — imports
only the interface, never a concrete provider.

## Consequences
- Swapping providers is a `.env` change, not a code change.
- Each adapter is the *only* file importing its vendor SDK, keeping the
  blast radius of an SDK upgrade or vendor swap to one file.
- The mock provider must independently reimplement the tool-selection
  policy (see ADR-002) rather than just replaying a transcript, so it
  exercises the same code path a real LLM would — slightly more upfront
  work, but it makes the zero-key demo a real proof, not a fake one.
