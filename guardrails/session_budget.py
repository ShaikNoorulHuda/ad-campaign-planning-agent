"""Per-session request/tool-call budget enforcement.

In-memory, single-process — correct for this local single-user demo, but a
production deployment (or even this demo exposed behind a public tunnel)
would move this to a shared store (e.g. Redis) so limits hold across
multiple API processes/restarts. Noted here rather than silently assumed.
"""

from collections import defaultdict


class SessionBudgetExceeded(Exception):
    pass


class SessionBudgetTracker:
    def __init__(self, max_requests_per_session: int, max_tool_calls_per_session: int):
        self._max_requests = max_requests_per_session
        self._max_tool_calls = max_tool_calls_per_session
        self._requests: dict[str, int] = defaultdict(int)
        self._tool_calls: dict[str, int] = defaultdict(int)

    def check_and_increment_request(self, session_id: str) -> None:
        if self._requests[session_id] >= self._max_requests:
            raise SessionBudgetExceeded(f"session {session_id} exceeded max_requests_per_session")
        self._requests[session_id] += 1

    def check_and_increment_tool_call(self, session_id: str) -> None:
        if self._tool_calls[session_id] >= self._max_tool_calls:
            raise SessionBudgetExceeded(f"session {session_id} exceeded max_tool_calls_per_session")
        self._tool_calls[session_id] += 1
