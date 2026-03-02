"""Priority fee estimation operations."""

from ..http_client import _rpc_call


async def get_priority_fee(params: dict) -> dict:
    rpc_params = {}
    if params.get("account_keys"):
        rpc_params["accountKeys"] = params["account_keys"]
    if params.get("priority_level"):
        rpc_params["priorityLevel"] = params["priority_level"]
    if params.get("include_all_levels"):
        rpc_params["includeAllPriorityFeeLevels"] = True
    return await _rpc_call("getPriorityFeeEstimate", [rpc_params])
