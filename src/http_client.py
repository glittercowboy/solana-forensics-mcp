"""HTTP client utilities for Helius API and RPC calls."""

import os
import httpx

API_KEY = os.environ.get("HELIUS_API_KEY")
if not API_KEY:
    raise ValueError("HELIUS_API_KEY environment variable is required")

RPC_URL = f"https://mainnet.helius-rpc.com/?api-key={API_KEY}"
API_URL = "https://api-mainnet.helius-rpc.com"


async def _rpc_call(method: str, params: list | dict) -> dict:
    """Make JSON-RPC call to Helius."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            RPC_URL,
            json={
                "jsonrpc": "2.0",
                "id": "1",
                "method": method,
                "params": params,
            },
        )
        response.raise_for_status()
        data = response.json()
        if "error" in data:
            raise Exception(f"RPC error: {data['error']}")
        return data.get("result", data)


async def _enhanced_tx_get(address: str, query_params: dict | None = None) -> list:
    """Fetch enhanced transactions for an address with 401 fallback across URL patterns."""
    query_params = query_params or {}
    urls = [
        f"https://api.helius.xyz/v0/addresses/{address}/transactions?api-key={API_KEY}",
        f"https://api-mainnet.helius-rpc.com/v0/addresses/{address}/transactions?api-key={API_KEY}",
    ]
    async with httpx.AsyncClient(timeout=30.0) as client:
        for url in urls:
            response = await client.get(url, params=query_params)
            if response.status_code != 401:
                response.raise_for_status()
                return response.json()

    # Both 401 — fall back to signatures + parse
    sig_options = {"limit": query_params.get("limit", 50)}
    sigs = await _rpc_call("getSignaturesForAddress", [address, sig_options])
    if not sigs:
        return []
    signatures = [s["signature"] for s in sigs]
    async with httpx.AsyncClient(timeout=30.0) as client:
        url = f"https://api.helius.xyz/v0/transactions?api-key={API_KEY}"
        response = await client.post(url, json={"transactions": signatures})
        response.raise_for_status()
        return response.json()


async def _api_call(method: str, endpoint: str, data: dict | None = None) -> dict:
    """Make REST API call to Helius."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        url = f"{API_URL}{endpoint}?api-key={API_KEY}"
        if method == "GET":
            response = await client.get(url)
        elif method == "POST":
            response = await client.post(url, json=data)
        elif method == "DELETE":
            response = await client.delete(url)
        else:
            raise ValueError(f"Unsupported method: {method}")
        response.raise_for_status()
        return response.json()
