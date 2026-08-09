"""Synthetic CRM connector — client/campaign history.

Swap point: implement CRMConnector protocol with a class backed by a real
CRM API client (e.g. Salesforce, Dynamics) maintaining the same interface.
Intentionally the thinnest connector in this MVP; a production version would
also feed past campaign performance back into the planning loop.
"""

from typing import Protocol


class CRMConnector(Protocol):
    """Protocol for CRM connector implementations.

    Any connector should implement get_client_history() to enable type-checking
    against this interface and easy swapping between implementations.
    """

    def get_client_history(self, client_name: str) -> dict: ...


_KNOWN_CLIENTS = {
    "Northwind Retail": [
        {
            "name": "Northwind Summer Push",
            "year": 2025,
            "channels": ["Roadside", "Mall"],
            "budget_gbp": 42000.0,
        },
        {
            "name": "Northwind Winter Launch",
            "year": 2024,
            "channels": ["Rail"],
            "budget_gbp": 28000.0,
        },
    ],
    "Aurora Airlines": [
        {
            "name": "Aurora Route Expansion",
            "year": 2025,
            "channels": ["Airport", "Rail"],
            "budget_gbp": 65000.0,
        },
    ],
}


class SyntheticCRMConnector:
    def get_client_history(self, client_name: str) -> dict:
        campaigns = _KNOWN_CLIENTS.get(client_name, [])
        return {
            "client_name": client_name,
            "past_campaigns": campaigns,
            "is_returning_client": len(campaigns) > 0,
        }
