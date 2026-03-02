"""Program account analysis."""

from ..http_client import _rpc_call


async def get_program_accounts(params: dict) -> dict:
    """Get accounts owned by a program. Requires filters to prevent timeout."""
    program_id = params["program_id"]
    filters = params.get("filters")

    if not filters:
        raise ValueError(
            "Filters are required for getProgramAccounts to prevent timeout. "
            "Provide at least one filter: "
            '{"dataSize": N} or {"memcmp": {"offset": N, "bytes": "..."}}'
        )

    rpc_params = [
        program_id,
        {
            "encoding": params.get("encoding", "jsonParsed"),
            "filters": filters,
        },
    ]
    return await _rpc_call("getProgramAccounts", rpc_params)
