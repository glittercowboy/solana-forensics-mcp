"""Account information operations."""

from ..http_client import _rpc_call


async def get_account_info(params: dict) -> dict:
    rpc_params = [
        params["address"],
        {
            "encoding": params.get("encoding", "jsonParsed"),
            "commitment": params.get("commitment", "finalized"),
        },
    ]
    return await _rpc_call("getAccountInfo", rpc_params)


async def get_multiple_accounts(params: dict) -> dict:
    """Get account info for multiple addresses (max 100)."""
    addresses = params["addresses"]
    if len(addresses) > 100:
        raise ValueError("Maximum 100 addresses per request")
    rpc_params = [
        addresses,
        {"encoding": params.get("encoding", "jsonParsed")},
    ]
    return await _rpc_call("getMultipleAccounts", rpc_params)
