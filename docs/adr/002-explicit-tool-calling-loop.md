# ADR-002: Explicit Tool-Calling Loop Over an Agent Framework

## Status
Accepted

## Context
Off-the-shelf agent frameworks (LangChain agents, CrewAI, AutoGen) can
stand up a tool-calling loop quickly, but their orchestration internals are
largely opaque — hard to inspect, hard to explain to a non-technical
reviewer, and hard to reason about for a role explicitly evaluating
hands-on agent *engineering*, not framework integration.

## Decision
Write the loop by hand in `agent/loop.py`: a plain while-loop that calls
`LLMProvider.chat()`, executes whichever tool(s) it requests via a typed
dispatch table (`agent/tools.py`), and repeats until the LLM returns final
text or a `max_tool_calls` guard is hit. Tool selection is genuinely
LLM-chosen (or, for the mock provider, chosen by an equivalent explicit
policy) — not a hardcoded pipeline with the LLM only filling parameters.

## Consequences
- Every step of the "reasoning" is a plain Python object (`AgentEvent`)
  that can be logged, streamed over SSE, and replayed — nothing is hidden
  inside a framework's internal state machine.
- Two explicit behavioral rules (budget-overrun replanning, honest give-up
  on hitting the loop guard) live directly in `agent/prompts.py` and are
  independently unit tested (`tests/agent/test_loop.py`,
  `tests/agent/test_mock_provider.py`) rather than relying on a framework's
  built-in retry/planning behavior.
- Trade-off: more code to write and maintain than importing a framework —
  accepted deliberately, since inspectability was the point.
