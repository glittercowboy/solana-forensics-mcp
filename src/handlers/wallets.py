"""Wallet forensics: token holdings and SOL transfer analysis."""

import httpx
from ..http_client import _rpc_call, API_KEY


async def get_wallet_token_holdings(params: dict) -> dict:
    """Get all token holdings for a wallet using getTokenAccountsByOwner."""
    rpc_params = [
        params["owner"],
        {"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"},
        {"encoding": "jsonParsed"},
    ]
    return await _rpc_call("getTokenAccountsByOwner", rpc_params)


async def get_wallet_sol_transfers(params: dict) -> dict:
    """Get SOL transfers for a wallet by fetching signatures and parsing transactions."""
    address = params["address"]
    limit = params.get("limit", 20)

    # Step 1: Get signatures
    sig_options = {"limit": limit}
    if params.get("before"):
        sig_options["before"] = params["before"]
    sigs_result = await _rpc_call("getSignaturesForAddress", [address, sig_options])

    if not sigs_result:
        return {"transfers": [], "count": 0}

    # Step 2: Parse transactions via Helius enhanced API
    signatures = [s["signature"] for s in sigs_result]
    async with httpx.AsyncClient(timeout=30.0) as client:
        url = f"https://api.helius.xyz/v0/transactions?api-key={API_KEY}"
        response = await client.post(url, json={"transactions": signatures})
        response.raise_for_status()
        parsed_txs = response.json()

    # Step 3: Extract native SOL transfers
    transfers = []
    for tx in parsed_txs:
        native = tx.get("nativeTransfers", [])
        for t in native:
            transfers.append({
                "signature": tx.get("signature"),
                "timestamp": tx.get("timestamp"),
                "from": t.get("fromUserAccount"),
                "to": t.get("toUserAccount"),
                "lamports": t.get("amount", 0),
                "sol": t.get("amount", 0) / 1_000_000_000,
            })

    return {"transfers": transfers, "count": len(transfers)}
