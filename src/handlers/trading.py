"""DEX/swap analysis: token trades and wallet swap history."""

from ..http_client import _enhanced_tx_get


async def get_token_trades(params: dict) -> dict:
    """Get swap/trade transactions for a specific token mint."""
    mint = params["mint"]
    limit = params.get("limit", 50)

    txs = await _enhanced_tx_get(mint, {"limit": limit, "type": "SWAP"})

    trades = []
    for tx in txs:
        swap_info = tx.get("events", {}).get("swap", {})
        if not swap_info:
            token_transfers = tx.get("tokenTransfers", [])
            native_transfers = tx.get("nativeTransfers", [])
            trades.append({
                "signature": tx.get("signature"),
                "timestamp": tx.get("timestamp"),
                "type": tx.get("type"),
                "source": tx.get("source"),
                "fee_payer": tx.get("feePayer"),
                "token_transfers": token_transfers[:5],
                "native_transfers": native_transfers[:3],
            })
        else:
            trades.append({
                "signature": tx.get("signature"),
                "timestamp": tx.get("timestamp"),
                "type": tx.get("type"),
                "source": tx.get("source"),
                "fee_payer": tx.get("feePayer"),
                "swap": swap_info,
            })

    return {"trades": trades, "count": len(trades), "mint": mint}


async def get_wallet_swaps(params: dict) -> dict:
    """Get swap transactions for a specific wallet."""
    address = params["address"]
    limit = params.get("limit", 50)

    txs = await _enhanced_tx_get(address, {"limit": limit, "type": "SWAP"})

    swaps = []
    for tx in txs:
        swaps.append({
            "signature": tx.get("signature"),
            "timestamp": tx.get("timestamp"),
            "source": tx.get("source"),
            "fee_payer": tx.get("feePayer"),
            "token_transfers": tx.get("tokenTransfers", []),
            "native_transfers": tx.get("nativeTransfers", []),
        })

    return {"swaps": swaps, "count": len(swaps), "address": address}
