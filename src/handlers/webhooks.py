"""Webhook management for real-time events."""

from ..http_client import _api_call


async def create_webhook(params: dict) -> dict:
    data = {
        "webhookURL": params["webhook_url"],
        "transactionTypes": params["transaction_types"],
        "accountAddresses": params["account_addresses"],
        "webhookType": params.get("webhook_type", "enhanced"),
    }
    return await _api_call("POST", "/v0/webhooks", data)


async def list_webhooks(params: dict) -> dict:
    return await _api_call("GET", "/v0/webhooks")


async def delete_webhook(params: dict) -> dict:
    return await _api_call("DELETE", f"/v0/webhooks/{params['webhook_id']}")
