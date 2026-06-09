"""
MCP Client for Agent-to-Server Communication

Provides a simple interface for agents to call MCP tools.
Handles connection management, request formatting, and error handling.
"""

import logging
from typing import Dict, Any, List, Optional
import asyncio

from .server import RobotSkillsMCPServer

logger = logging.getLogger(__name__)


class MCPSkillClient:
    """
    Client for calling MCP robot skills from agents.

    Usage:
        client = MCPSkillClient(mcp_server)
        result = await client.call_tool("navigate", {
            "robot_id": "MAV-01",
            "target_location": "B3"
        })
    """

    def __init__(self, mcp_server: RobotSkillsMCPServer):
        """
        Initialize MCP client.

        Args:
            mcp_server: MCP server instance to communicate with
        """
        self.server = mcp_server
        self._tools_cache: Optional[List[Dict[str, Any]]] = None

    async def list_available_tools(self) -> List[Dict[str, Any]]:
        """
        Get list of all available tools from MCP server.

        Returns:
            List of tool definitions with name, description, schema
        """
        if self._tools_cache is None:
            self._tools_cache = await self.server.list_tools()
            logger.info(f"Cached {len(self._tools_cache)} tools from MCP server")

        return self._tools_cache

    async def get_tool_schema(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """
        Get schema for a specific tool.

        Args:
            tool_name: Name of the tool

        Returns:
            Tool definition or None if not found
        """
        tools = await self.list_available_tools()
        for tool in tools:
            if tool["name"] == tool_name:
                return tool
        return None

    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Call an MCP tool with the given arguments.

        Args:
            tool_name: Name of the tool to call
            arguments: Tool parameters matching the schema
            timeout: Optional timeout in seconds

        Returns:
            Tool execution result

        Raises:
            TimeoutError: If execution exceeds timeout
            ValueError: If tool not found or invalid arguments
        """
        logger.info(f"Calling MCP tool '{tool_name}' with args: {arguments}")

        try:
            # Call server with optional timeout
            if timeout:
                response = await asyncio.wait_for(
                    self.server.call_tool(tool_name, arguments),
                    timeout=timeout
                )
            else:
                response = await self.server.call_tool(tool_name, arguments)

            # Extract result from MCP response
            if response.get("isError"):
                content = response.get("content", [])
                error_text = content[0].get("text", "Unknown error") if content else "Unknown error"
                logger.error(f"MCP tool '{tool_name}' failed: {error_text}")
                return {
                    "success": False,
                    "error": error_text,
                    "tool_name": tool_name
                }

            # Parse successful response
            content = response.get("content", [])
            if content and content[0].get("type") == "text":
                import json
                result = json.loads(content[0]["text"])
                logger.info(f"MCP tool '{tool_name}' succeeded")
                return result
            else:
                return {
                    "success": False,
                    "error": "Invalid MCP response format",
                    "tool_name": tool_name
                }

        except asyncio.TimeoutError:
            logger.error(f"MCP tool '{tool_name}' timed out after {timeout}s")
            return {
                "success": False,
                "error": f"Tool execution timed out after {timeout}s",
                "tool_name": tool_name
            }
        except Exception as e:
            logger.error(f"MCP tool '{tool_name}' error: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool_name": tool_name
            }

    async def batch_call_tools(
        self,
        tool_calls: List[Dict[str, Any]],
        max_concurrent: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Call multiple tools concurrently (for parallel execution).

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

    def get_server_statistics(self) -> Dict[str, Any]:
        """Get execution statistics from MCP server."""
        return self.server.get_statistics()

    def get_execution_history(self) -> List[Dict[str, Any]]:
        """Get tool execution history from MCP server."""
        return self.server.get_execution_history()


# ============================================================================
# Convenience Functions
# ============================================================================

async def navigate_robot(
    client: MCPSkillClient,
    robot_id: str,
    target_location: str,
    **kwargs
) -> Dict[str, Any]:
    """
    Convenience function to navigate a robot.

    Args:
        client: MCP client instance
        robot_id: Robot ID
        target_location: Target location
        **kwargs: Additional parameters (path_strategy, avoid_aisles, etc.)

    Returns:
        Navigation result
    """
    return await client.call_tool("navigate", {
        "robot_id": robot_id,
        "target_location": target_location,
        **kwargs
    })


async def pick_object(
    client: MCPSkillClient,
    robot_id: str,
    object_type: str,
    **kwargs
) -> Dict[str, Any]:
    """
    Convenience function to pick an object.

    Args:
        client: MCP client instance
        robot_id: Robot ID
        object_type: Type of object to pick
        **kwargs: Additional parameters (object_color, pick_strategy, etc.)

    Returns:
        Pick result
    """
    return await client.call_tool("pick", {
        "robot_id": robot_id,
        "object_type": object_type,
        **kwargs
    })


async def inspect_object(
    client: MCPSkillClient,
    robot_id: str,
    object_id: str,
    inspection_type: str,
    **kwargs
) -> Dict[str, Any]:
    """
    Convenience function to inspect an object.

    Args:
        client: MCP client instance
        robot_id: Robot ID
        object_id: Object identifier
        inspection_type: Type of inspection
        **kwargs: Additional parameters

    Returns:
        Inspection result
    """
    return await client.call_tool("inspect", {
        "robot_id": robot_id,
        "object_id": object_id,
        "inspection_type": inspection_type,
        **kwargs
    })
