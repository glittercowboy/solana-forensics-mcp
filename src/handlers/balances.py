"""Balance operations: SOL and token account queries."""

from ..http_client import _rpc_call


async def get_sol_balance(params: dict) -> dict:
    rpc_params = [params["address"]]
    if params.get("commitment"):
        rpc_params.append({"commitment": params["commitment"]})
    result = await _rpc_call("getBalance", rpc_params)
    # Convert lamports to SOL for readability
    if isinstance(result, dict) and "value" in result:
        lamports = result["value"]
        result["sol"] = lamports / 1_000_000_000
        result["lamports"] = lamports
    return result


async def get_token_accounts(params: dict) -> dict:
    rpc_params = {
        "owner": params["owner"],
        "limit": params.get("limit", 100),
    }
    if params.get("mint"):
        rpc_params["mint"] = params["mint"]
    if params.get("show_zero_balance"):
        rpc_params["options"] = {"showZeroBalance": True}
    return await _rpc_call("getTokenAccounts", rpc_params)
