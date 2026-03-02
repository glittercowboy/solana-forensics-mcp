"""Token supply, holders, and signature queries."""

from ..http_client import _rpc_call


async def get_token_largest_accounts(params: dict) -> dict:
    """Get top 20 largest token holders for a mint."""
    rpc_params = [params["mint"]]
    if params.get("commitment"):
        rpc_params.append({"commitment": params["commitment"]})
    return await _rpc_call("getTokenLargestAccounts", rpc_params)


async def get_token_supply(params: dict) -> dict:
    """Get total supply and decimals for a token mint."""
    rpc_params = [params["mint"]]
    if params.get("commitment"):
        rpc_params.append({"commitment": params["commitment"]})
    return await _rpc_call("getTokenSupply", rpc_params)


async def get_signatures_for_address(params: dict) -> dict:
    """Get transaction signatures for an address."""
    options = {}
    if params.get("limit"):
        options["limit"] = params["limit"]
    if params.get("before"):
        options["before"] = params["before"]
    if params.get("until"):
        options["until"] = params["until"]
    if params.get("commitment"):
        options["commitment"] = params["commitment"]
    rpc_params = [params["address"]]
    if options:
        rpc_params.append(options)
    return await _rpc_call("getSignaturesForAddress", rpc_params)
