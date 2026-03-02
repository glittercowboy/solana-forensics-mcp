"""NFT and digital asset operations (DAS API)."""

from ..http_client import _rpc_call


async def get_asset(params: dict) -> dict:
    return await _rpc_call("getAsset", {"id": params["id"]})


async def get_assets_by_owner(params: dict) -> dict:
    rpc_params = {
        "ownerAddress": params["owner_address"],
        "page": params.get("page", 1),
        "limit": params.get("limit", 100),
        "displayOptions": {
            "showFungible": params.get("show_fungible", True),
            "showNativeBalance": params.get("show_native_balance", True),
        },
    }
    return await _rpc_call("getAssetsByOwner", rpc_params)


async def search_assets(params: dict) -> dict:
    rpc_params = {"limit": params.get("limit", 100)}
    if params.get("owner_address"):
        rpc_params["ownerAddress"] = params["owner_address"]
    if params.get("creator_address"):
        rpc_params["creatorAddress"] = params["creator_address"]
    if params.get("collection"):
        rpc_params["grouping"] = [["collection", params["collection"]]]
    if params.get("compressed") is not None:
        rpc_params["compressed"] = params["compressed"]
    if params.get("burnt") is not None:
        rpc_params["burnt"] = params["burnt"]
    return await _rpc_call("searchAssets", rpc_params)


async def get_asset_proof(params: dict) -> dict:
    return await _rpc_call("getAssetProof", {"id": params["id"]})
