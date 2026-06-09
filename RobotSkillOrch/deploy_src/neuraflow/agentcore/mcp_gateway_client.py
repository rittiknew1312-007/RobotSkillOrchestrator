"""
MCP Gateway Client for AgentCore deployment.

Communicates with FastMCP servers over HTTP/SSE (Server-Sent Events).
Used by ExecutionAgent to dispatch skills to production MCP servers.
"""

import logging
import httpx
import json
from typing import Dict, Any, List, Optional
import asyncio

logger = logging.getLogger(__name__)


class MCPGatewayClient:
    """
    HTTP client for calling FastMCP servers via SSE transport.

    For AgentCore deployment, each skill is a separate MCP server
    running on its own port (8001-8007).

    Usage:
        client = MCPGatewayClient(base_url="http://localhost")
        result = await client.call_tool("navigate", {
            "robot_id": "MAV-01",
            "target_location": "B3"
        })
    """

    def __init__(
        self,
        base_url: str = "http://localhost",
        port_mapping: Optional[Dict[str, int]] = None,
        timeout: float = 60.0
    ):
        """
        Initialize MCP Gateway client.

        Args:
            base_url: Base URL for MCP servers (e.g., "http://localhost")
            port_mapping: Map tool names to ports (defaults to standard mapping)
            timeout: Default timeout for HTTP requests in seconds
        """
        self.base_url = base_url
        self.timeout = timeout

        # Default port mapping for MCP servers
        self.port_mapping = port_mapping or {
            "navigate": 8001,
            "pick": 8002,
            "place": 8003,
            "inspect": 8004,
            "load_machine": 8005,
            "unload_machine": 8006,
            # AWS tools server
            "store_execution_trace": 8007,
            "get_robot_state": 8007,
            "update_robot_state": 8007
        }

        self._client = httpx.AsyncClient(timeout=timeout)
        logger.info(f"MCPGatewayClient initialized with base_url={base_url}")

    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    def _get_server_url(self, tool_name: str) -> str:
        """
        Get server URL for a specific tool.

        Args:
            tool_name: Name of the tool to call

        Returns:
            Full server URL

        Raises:
            ValueError: If tool not found in mapping
        """
        port = self.port_mapping.get(tool_name)
        if port is None:
            raise ValueError(f"Tool '{tool_name}' not found in port mapping")

        return f"{self.base_url}:{port}"

    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Call an MCP tool via HTTP/SSE.

        Args:
            tool_name: Name of the tool to call
            arguments: Tool parameters
            timeout: Optional timeout override

        Returns:
            Tool execution result

        Raises:
            ValueError: If tool not found
            httpx.HTTPError: If HTTP request fails
        """
        request_timeout = timeout or self.timeout

        try:
            server_url = self._get_server_url(tool_name)
        except ValueError as e:
            logger.error(f"Invalid MCP tool '{tool_name}': {e}")
            return {
                "success": False,
                "error": str(e),
                "tool_name": tool_name
            }

        logger.info(f"Calling MCP tool '{tool_name}' at {server_url}")
        logger.debug(f"Arguments: {arguments}")

        try:
            # FastMCP SSE endpoint format: POST /sse with JSON-RPC payload
            endpoint = f"{server_url}/sse"

            # Construct JSON-RPC 2.0 request for tool call
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments
                }
            }

            response = await self._client.post(
                endpoint,
                json=payload,
                timeout=request_timeout
            )
            response.raise_for_status()

            # Parse JSON-RPC response
            result_data = response.json()

            if "error" in result_data:
                error_msg = result_data["error"].get("message", "Unknown error")
                logger.error(f"MCP tool '{tool_name}' failed: {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "tool_name": tool_name
                }

            # Extract result from JSON-RPC response
            if "result" in result_data:
                tool_result = result_data["result"]

                # Handle content array format (standard MCP response)
                if isinstance(tool_result, dict) and "content" in tool_result:
                    content = tool_result["content"]
                    if content and isinstance(content, list):
                        # Parse JSON from first content item
                        result_json = json.loads(content[0]["text"])
                        logger.info(f"MCP tool '{tool_name}' succeeded")
                        return result_json

                # Direct result format (FastMCP simplified response)
                logger.info(f"MCP tool '{tool_name}' succeeded")
                return tool_result

            # Unexpected format
            return {
                "success": False,
                "error": "Invalid MCP response format",
                "tool_name": tool_name
            }

        except httpx.TimeoutException:
            logger.error(f"MCP tool '{tool_name}' timed out after {request_timeout}s")
            return {
                "success": False,
                "error": f"Tool execution timed out after {request_timeout}s",
                "tool_name": tool_name
            }

        except httpx.HTTPError as e:
            logger.error(f"HTTP error calling MCP tool '{tool_name}': {e}")
            return {
                "success": False,
                "error": f"HTTP error: {str(e)}",
                "tool_name": tool_name
            }

        except Exception as e:
            logger.error(f"Error calling MCP tool '{tool_name}': {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool_name": tool_name
            }

    async def list_available_tools(self) -> List[str]:
        """
        Get list of available tools.

        Returns:
            List of tool names
        """
        return list(self.port_mapping.keys())

    async def batch_call_tools(
        self,
        tool_calls: List[Dict[str, Any]],
        max_concurrent: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Call multiple tools concurrently.

        Args:
            tool_calls: List of {tool_name, arguments} dicts
            max_concurrent: Maximum concurrent executions

        Returns:
            List of results in same order as tool_calls
        """
        logger.info(f"Batch calling {len(tool_calls)} MCP tools")

        semaphore = asyncio.Semaphore(max_concurrent)

        async def call_with_semaphore(tool_call):
            async with semaphore:
                return await self.call_tool(
                    tool_call["tool_name"],
                    tool_call["arguments"]
                )

        results = await asyncio.gather(
            *[call_with_semaphore(tc) for tc in tool_calls],
            return_exceptions=True
        )

        # Convert exceptions to error results
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append({
                    "success": False,
                    "error": str(result),
                    "tool_name": tool_calls[i]["tool_name"]
                })
            else:
                final_results.append(result)

        return final_results

    async def health_check(self, tool_name: str) -> bool:
        """
        Check if a specific MCP server is healthy.

        Args:
            tool_name: Tool to check

        Returns:
            True if server is reachable
        """
        try:
            server_url = self._get_server_url(tool_name)
            response = await self._client.get(f"{server_url}/health", timeout=5.0)
            return response.status_code == 200
        except Exception as e:
            logger.warning(f"Health check failed for '{tool_name}': {e}")
            return False

    async def health_check_all(self) -> Dict[str, bool]:
        """
        Check health of all MCP servers.

        Returns:
            Dict mapping tool names to health status
        """
        tasks = {
            tool_name: self.health_check(tool_name)
            for tool_name in self.port_mapping.keys()
        }

        results = await asyncio.gather(*tasks.values(), return_exceptions=True)

        health_status = {}
        for tool_name, result in zip(tasks.keys(), results):
            health_status[tool_name] = result if isinstance(result, bool) else False

        return health_status


# ============================================================================
# Convenience Functions
# ============================================================================

async def navigate_robot(
    client: MCPGatewayClient,
    robot_id: str,
    target_location: str,
    **kwargs
) -> Dict[str, Any]:
    """Navigate a robot via MCP gateway."""
    return await client.call_tool("navigate", {
        "robot_id": robot_id,
        "target_location": target_location,
        **kwargs
    })


async def pick_object(
    client: MCPGatewayClient,
    robot_id: str,
    object_type: str,
    **kwargs
) -> Dict[str, Any]:
    """Pick an object via MCP gateway."""
    return await client.call_tool("pick", {
        "robot_id": robot_id,
        "object_type": object_type,
        **kwargs
    })


async def place_object(
    client: MCPGatewayClient,
    robot_id: str,
    target_location: str,
    **kwargs
) -> Dict[str, Any]:
    """Place an object via MCP gateway."""
    return await client.call_tool("place", {
        "robot_id": robot_id,
        "target_location": target_location,
        **kwargs
    })


async def store_trace(
    client: MCPGatewayClient,
    execution_id: str,
    trace_data: Dict[str, Any]
) -> Dict[str, Any]:
    """Store execution trace to S3 via MCP gateway."""
    return await client.call_tool("store_execution_trace", {
        "execution_id": execution_id,
        "trace_data": trace_data
    })
