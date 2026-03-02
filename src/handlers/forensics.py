"""Forensic analysis: holder distribution, token creation, bundle detection, funding traces, wash trading."""

import asyncio

import httpx

from ..http_client import API_KEY, _rpc_call, _enhanced_tx_get


async def analyze_holder_distribution(params: dict) -> dict:
    """Analyze token holder concentration using Gini coefficient and tier breakdown."""
    mint = params["mint"]

    # Fetch largest accounts and supply in parallel
    largest_task = _rpc_call("getTokenLargestAccounts", [mint])
    supply_task = _rpc_call("getTokenSupply", [mint])
    largest_result, supply_result = await asyncio.gather(largest_task, supply_task)

    accounts = largest_result.get("value", [])
    supply_info = supply_result.get("value", {})
    total_supply = float(supply_info.get("uiAmount", 0))

    if not accounts or total_supply == 0:
        return {"error": "No holder data or zero supply", "mint": mint}

    # Parse balances
    balances = []
    for acc in accounts:
        ui_amount = acc.get("uiAmount") or 0
        balances.append({"address": acc.get("address"), "balance": ui_amount})

    balances.sort(key=lambda x: x["balance"], reverse=True)

    # Top-10 concentration
    top_10_total = sum(b["balance"] for b in balances[:10])
    top_10_pct = (top_10_total / total_supply * 100) if total_supply > 0 else 0

    # Gini coefficient: G = (2 * sum(rank_i * balance_i)) / (N * total) - (N+1)/N
    sorted_balances = sorted([b["balance"] for b in balances])
    n = len(sorted_balances)
    if n > 0 and total_supply > 0:
        weighted_sum = sum((i + 1) * bal for i, bal in enumerate(sorted_balances))
        gini = (2 * weighted_sum) / (n * sum(sorted_balances)) - (n + 1) / n
        gini = max(0, min(1, gini))  # Clamp to [0, 1]
    else:
        gini = 0

    # Holder tiers
    tiers = {"whale (>5%)": 0, "large (1-5%)": 0, "medium (0.1-1%)": 0, "small (<0.1%)": 0}
    for b in balances:
        pct = (b["balance"] / total_supply * 100) if total_supply > 0 else 0
        if pct > 5:
            tiers["whale (>5%)"] += 1
        elif pct > 1:
            tiers["large (1-5%)"] += 1
        elif pct > 0.1:
            tiers["medium (0.1-1%)"] += 1
        else:
            tiers["small (<0.1%)"] += 1

    return {
        "mint": mint,
        "total_supply": total_supply,
        "decimals": supply_info.get("decimals"),
        "top_holders": balances[:10],
        "top_10_concentration_pct": round(top_10_pct, 2),
        "gini_coefficient": round(gini, 4),
        "holder_tiers": tiers,
        "accounts_analyzed": len(balances),
    }


async def get_token_creation_info(params: dict) -> dict:
    """Find the creation transaction for a token mint."""
    mint = params["mint"]

    # Walk backwards to find the oldest signature for this mint
    all_sigs = []
    before = None
    for _ in range(10):  # Max 10 pages
        options = {"limit": 1000}
        if before:
            options["before"] = before
        result = await _rpc_call("getSignaturesForAddress", [mint, options])
        if not result:
            break
        all_sigs.extend(result)
        before = result[-1]["signature"]
        if len(result) < 1000:
            break

    if not all_sigs:
        return {"error": "No signatures found for mint", "mint": mint}

    # The oldest signature is the creation tx
    oldest = all_sigs[-1]
    return {
        "mint": mint,
        "creation_signature": oldest["signature"],
        "creation_slot": oldest.get("slot"),
        "creation_block_time": oldest.get("blockTime"),
        "total_transactions": len(all_sigs),
    }


async def detect_bundle_activity(params: dict) -> dict:
    """Detect potential bundle/MEV activity by finding multiple transactions in the same slot."""
    address = params["address"]
    limit = params.get("limit", 200)
    min_txs_per_slot = params.get("min_txs_per_slot", 3)

    # Fetch signatures
    options = {"limit": min(limit, 1000)}
    sigs = await _rpc_call("getSignaturesForAddress", [address, options])

    if not sigs:
        return {"bundles": [], "count": 0, "address": address}

    # Group by slot
    slot_groups: dict[int, list] = {}
    for sig in sigs:
        slot = sig.get("slot")
        if slot is not None:
            slot_groups.setdefault(slot, []).append({
                "signature": sig["signature"],
                "block_time": sig.get("blockTime"),
            })

    # Flag slots with N+ transactions
    bundles = []
    for slot, txs in sorted(slot_groups.items(), key=lambda x: -len(x[1])):
        if len(txs) >= min_txs_per_slot:
            bundles.append({
                "slot": slot,
                "transaction_count": len(txs),
                "transactions": txs[:10],  # Cap output
            })

    return {
        "address": address,
        "signatures_analyzed": len(sigs),
        "bundles_detected": len(bundles),
        "bundles": bundles[:20],  # Cap output
        "min_txs_per_slot": min_txs_per_slot,
    }


async def trace_sol_funding(params: dict) -> dict:
    """Trace SOL funding sources using BFS over transfer history."""
    address = params["address"]
    max_hops = params.get("max_hops", 3)
    max_txs_per_address = params.get("max_txs_per_address", 20)

    visited = set()
    queue = [(address, 0)]  # (address, depth)
    funding_tree = []

    while queue:
        current_addr, depth = queue.pop(0)
        if depth > max_hops or current_addr in visited:
            continue
        visited.add(current_addr)

        # Get signatures for this address
        try:
            sigs = await _rpc_call(
                "getSignaturesForAddress",
                [current_addr, {"limit": max_txs_per_address}],
            )
        except Exception:
            continue

        if not sigs:
            continue

        # Parse transactions to find SOL transfers TO this address
        signatures = [s["signature"] for s in sigs]
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                url = f"https://api.helius.xyz/v0/transactions?api-key={API_KEY}"
                response = await client.post(url, json={"transactions": signatures})
                response.raise_for_status()
                parsed_txs = response.json()
        except Exception:
            continue

        for tx in parsed_txs:
            for transfer in tx.get("nativeTransfers", []):
                to_addr = transfer.get("toUserAccount")
                from_addr = transfer.get("fromUserAccount")
                amount = transfer.get("amount", 0)

                if to_addr == current_addr and from_addr and amount > 0:
                    funding_tree.append({
                        "funded_address": current_addr,
                        "funding_source": from_addr,
                        "lamports": amount,
                        "sol": amount / 1_000_000_000,
                        "depth": depth,
                        "signature": tx.get("signature"),
                        "timestamp": tx.get("timestamp"),
                    })
                    if from_addr not in visited and depth + 1 <= max_hops:
                        queue.append((from_addr, depth + 1))

        # Rate limiting
        await asyncio.sleep(0.1)

    # Deduplicate funding sources
    unique_sources = list({f["funding_source"] for f in funding_tree})

    return {
        "target": address,
        "max_hops": max_hops,
        "funding_transfers": funding_tree,
        "unique_funding_sources": unique_sources,
        "addresses_visited": list(visited),
        "total_transfers_found": len(funding_tree),
    }


async def find_common_funding(params: dict) -> dict:
    """Find common funding sources across multiple wallets."""
    addresses = params["addresses"]
    max_hops = params.get("max_hops", 2)
    max_txs_per_address = params.get("max_txs_per_address", 15)

    if len(addresses) < 2:
        raise ValueError("At least 2 addresses required")
    if len(addresses) > 10:
        raise ValueError("Maximum 10 addresses per request")

    # Run trace for each address
    all_sources: dict[str, set] = {}
    for addr in addresses:
        trace_result = await trace_sol_funding({
            "address": addr,
            "max_hops": max_hops,
            "max_txs_per_address": max_txs_per_address,
        })
        all_sources[addr] = set(trace_result.get("unique_funding_sources", []))

    # Find intersection
    source_sets = list(all_sources.values())
    if source_sets:
        common = source_sets[0]
        for s in source_sets[1:]:
            common = common & s
    else:
        common = set()

    # Remove the input addresses themselves from common sources
    common -= set(addresses)

    return {
        "addresses_analyzed": addresses,
        "common_funding_sources": list(common),
        "common_count": len(common),
        "per_address_sources": {addr: list(sources) for addr, sources in all_sources.items()},
        "max_hops": max_hops,
    }


async def detect_wash_trading(params: dict) -> dict:
    """Detect wash trading by finding cycles in token trade graphs."""
    mint = params["mint"]
    limit = params.get("limit", 50)
    max_cycle_length = params.get("max_cycle_length", 5)

    # Fetch swap transactions for this token
    txs = await _enhanced_tx_get(mint, {"limit": limit, "type": "SWAP"})

    # Build directed graph from token transfers
    # Edge: sender -> receiver for transfers involving this mint
    graph: dict[str, set] = {}
    unique_wallets = set()
    trade_count = 0

    for tx in txs:
        for transfer in tx.get("tokenTransfers", []):
            from_addr = transfer.get("fromUserAccount")
            to_addr = transfer.get("toUserAccount")
            token_mint = transfer.get("mint")
            if from_addr and to_addr and token_mint == mint:
                graph.setdefault(from_addr, set()).add(to_addr)
                unique_wallets.add(from_addr)
                unique_wallets.add(to_addr)
                trade_count += 1

        # Cap at 50 unique wallets
        if len(unique_wallets) >= 50:
            break

    # DFS cycle detection
    cycles = []

    def find_cycles(start: str, current: str, path: list, visited_in_path: set):
        if len(path) > max_cycle_length:
            return
        for neighbor in graph.get(current, set()):
            if neighbor == start and len(path) >= 2:
                cycles.append(list(path) + [neighbor])
            elif neighbor not in visited_in_path and len(cycles) < 20:
                visited_in_path.add(neighbor)
                path.append(neighbor)
                find_cycles(start, neighbor, path, visited_in_path)
                path.pop()
                visited_in_path.discard(neighbor)

    for wallet in list(unique_wallets)[:50]:
        if len(cycles) >= 20:
            break
        find_cycles(wallet, wallet, [wallet], {wallet})

    # Deduplicate cycles (normalize by rotating to smallest address)
    seen_cycles = set()
    unique_cycles = []
    for cycle in cycles:
        normalized = min(cycle[i:] + cycle[:i] for i in range(len(cycle) - 1))
        key = tuple(normalized)
        if key not in seen_cycles:
            seen_cycles.add(key)
            unique_cycles.append(cycle)

    return {
        "mint": mint,
        "transactions_analyzed": len(txs),
        "unique_wallets": len(unique_wallets),
        "trade_edges": trade_count,
        "cycles_detected": len(unique_cycles),
        "cycles": unique_cycles[:10],
        "max_cycle_length": max_cycle_length,
        "wash_trading_risk": "HIGH" if len(unique_cycles) >= 5 else "MEDIUM" if len(unique_cycles) >= 2 else "LOW",
    }
