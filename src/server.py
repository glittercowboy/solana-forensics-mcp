"""
Solana Forensics MCP Server - On-chain investigation and analysis

Uses on-demand discovery pattern with meta-tools:
- solana_forensics_discover: Browse available operations
- solana_forensics_get_schema: Get parameter details for an operation
- solana_forensics_execute: Execute an operation
- solana_forensics_continue: Continue paginated results

Powered by Helius API for blockchain data access.
"""

import json
from pathlib import Path
from typing import Any
from mcp.server.fastmcp import FastMCP

from .handlers import balances, accounts, assets, transactions, fees, webhooks, tokens, trading, programs, wallets, forensics

# Load operations
OPERATIONS_PATH = Path(__file__).parent / "operations.json"
with open(OPERATIONS_PATH) as f:
    OPERATIONS = json.load(f)

# Initialize MCP server
mcp = FastMCP("solana-forensics-mcp")

# Pagination state
_pagination_state: dict[str, Any] = {}

# Handler registry
HANDLER_MAP = {
    "balances": balances,
    "accounts": accounts,
    "assets": assets,
    "transactions": transactions,
    "fees": fees,
    "webhooks": webhooks,
    "tokens": tokens,
    "trading": trading,
    "programs": programs,
    "wallets": wallets,
    "forensics": forensics,
}


def _get_operation(operation_id: str) -> tuple[str, str, dict] | None:
    """Parse operation_id (category.action) and return (category, action, operation_def)."""
    parts = operation_id.split(".")
    if len(parts) != 2:
        return None
    category, action = parts
    if category not in OPERATIONS:
        return None
    cat_data = OPERATIONS[category]
    if action not in cat_data.get("operations", {}):
        return None
    return category, action, cat_data["operations"][action]


@mcp.tool()
def solana_forensics_discover() -> str:
    """
    Browse all available Solana forensics operations organized by category.

    Returns a tree of operations with descriptions. Use this to explore
    what operations are available before executing them.
    """
    result = []
    for category, cat_data in OPERATIONS.items():
        result.append(f"\n## {category}")
        result.append(f"_{cat_data['description']}_")
        for op_name, op_data in cat_data.get("operations", {}).items():
            result.append(f"  - **{category}.{op_name}**: {op_data['description']}")
    return "\n".join(result)


@mcp.tool()
def solana_forensics_get_schema(operation: str) -> str:
    """
    Get detailed parameter schema for a specific operation.

    Args:
        operation: Operation identifier in format 'category.action'
                   (e.g., 'forensics.trace_sol_funding', 'forensics.detect_wash_trading')

    Returns parameter requirements, types, and descriptions.
    """
    parsed = _get_operation(operation)
    if not parsed:
        available = []
        for cat, cat_data in OPERATIONS.items():
            for op in cat_data.get("operations", {}).keys():
                available.append(f"{cat}.{op}")
        return f"Unknown operation: {operation}\n\nAvailable operations:\n" + "\n".join(available)

    category, action, op_def = parsed
    lines = [
        f"## {operation}",
        f"_{op_def['description']}_",
        "",
        "### Parameters"
    ]

    params = op_def.get("params", {})
    if not params:
        lines.append("_No parameters required_")
    else:
        for name, spec in params.items():
            req = "**required**" if spec.get("required") else "optional"
            default = f", default: {spec['default']}" if "default" in spec else ""
            lines.append(f"- `{name}` ({spec['type']}, {req}{default}): {spec['description']}")

    return "\n".join(lines)


@mcp.tool()
async def solana_forensics_execute(operation: str, params: dict | None = None) -> str:
    """
    Execute a Solana forensics operation with the specified parameters.

    Use solana_forensics_get_schema first to understand required parameters.

    Args:
        operation: Operation identifier (e.g., 'forensics.trace_sol_funding')
        params: Operation parameters as defined in the schema

    Returns the operation result. Large results are automatically paginated -
    use solana_forensics_continue to get next pages.
    """
    parsed = _get_operation(operation)
    if not parsed:
        return f"Unknown operation: {operation}. Use solana_forensics_discover to see available operations."

    category, action, op_def = parsed
    params = params or {}

    # Validate required params
    for name, spec in op_def.get("params", {}).items():
        if spec.get("required") and name not in params:
            return f"Missing required parameter: {name}"

    try:
        result = await _execute_operation(category, action, params)

        # Handle pagination
        if isinstance(result, dict):
            cursor = result.get("cursor")
            if cursor:
                session_id = f"{operation}:{hash(json.dumps(params, sort_keys=True))}"
                _pagination_state[session_id] = {
                    "operation": operation,
                    "params": params,
                    "cursor": cursor
                }
                result["_pagination"] = {
                    "has_more": True,
                    "session_id": session_id,
                    "message": "More results available. Use solana_forensics_continue() to fetch next page."
                }

        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return f"Error executing {operation}: {str(e)}"


@mcp.tool()
async def solana_forensics_continue(session_id: str | None = None) -> str:
    """
    Continue retrieving paginated results from a previous operation.

    Args:
        session_id: Session ID from the paginated response. If not provided,
                    uses the last paginated operation.
    """
    if not _pagination_state:
        return "No pagination session available. Execute an operation first."

    if session_id is None:
        session_id = list(_pagination_state.keys())[-1]

    if session_id not in _pagination_state:
        return f"Unknown session: {session_id}"

    state = _pagination_state[session_id]
    params = state["params"].copy()
    params["cursor"] = state["cursor"]

    parsed = _get_operation(state["operation"])
    if not parsed:
        return f"Invalid operation in session: {state['operation']}"

    category, action, _ = parsed

    try:
        result = await _execute_operation(category, action, params)

        # Update pagination state
        if isinstance(result, dict):
            cursor = result.get("cursor")
            if cursor:
                _pagination_state[session_id]["cursor"] = cursor
                result["_pagination"] = {
                    "has_more": True,
                    "session_id": session_id,
                    "message": "More results available. Use solana_forensics_continue() to fetch next page."
                }
            else:
                del _pagination_state[session_id]
                result["_pagination"] = {"has_more": False}

        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return f"Error continuing pagination: {str(e)}"


async def _execute_operation(category: str, action: str, params: dict) -> Any:
    """Execute the actual API call based on category and action."""
    module = HANDLER_MAP.get(category)
    if not module:
        raise ValueError(f"Unknown category: {category}")
    handler_fn = getattr(module, action, None)
    if not handler_fn:
        raise ValueError(f"Unknown action: {category}.{action}")
    return await handler_fn(params)


def main():
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
