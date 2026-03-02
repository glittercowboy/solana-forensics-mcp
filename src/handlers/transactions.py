"""Transaction history and parsing operations."""

import httpx
from ..http_client import API_KEY, _enhanced_tx_get


async def get_parsed_transactions(params: dict) -> dict:
    async with httpx.AsyncClient(timeout=30.0) as client:
        url = f"https://api.helius.xyz/v0/transactions?api-key={API_KEY}"
        response = await client.post(url, json={"transactions": params["signatures"]})
        response.raise_for_status()
        return response.json()


async def get_transaction_history(params: dict) -> dict:
    """Get parsed transaction history for an address with 401 fallback."""
    query_params = {"limit": params.get("limit", 50)}
    if params.get("before"):
        query_params["before"] = params["before"]
    if params.get("type"):
        query_params["type"] = params["type"]
    return await _enhanced_tx_get(params["address"], query_params)
