"""Shared connector error type.

All connectors raise ConnectorError (not bare exceptions) for expected
failure modes — missing data, invalid input — so the agent loop can surface
a clean tool_result error to the LLM instead of crashing the request.
"""


class ConnectorError(Exception):
    pass
