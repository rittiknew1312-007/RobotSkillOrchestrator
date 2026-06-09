"""
Base class for robot skill MCP servers deployed to AgentCore Runtime.
"""

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


class MCPServerBase:
    """
    Base class for all robot skill MCP servers.

    Provides common functionality for MCP tool registration
    and execution via AgentCore Runtime.
    """

    def __init__(self, tool_definition: Dict):
        """
        Initialize MCP server with tool definition.

        Args:
            tool_definition: MCP tool definition dict with name, description, input_schema
        """
        self.app = BedrockAgentCoreApp()
        self.tool_definition = tool_definition
        self.tool_name = tool_definition.get("name", "unknown")

        # Register the MCP tool
        self._register_mcp_tool()

        logger.info(f"MCP Server initialized for tool: {self.tool_name}")

    def _register_mcp_tool(self):
        """Register tool with AgentCore using @mcp_tool decorator"""

        @self.app.mcp_tool(definition=self.tool_definition)
        async def execute_tool(**kwargs):
            """Tool execution handler"""
            return await self.execute(kwargs)

    async def execute(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the tool with given arguments.

        Must be implemented by subclasses.

        Args:
            arguments: Tool arguments matching input_schema

        Returns:
            Dict matching output_schema with tool results
        """
        raise NotImplementedError("Subclass must implement execute()")

    def run(self, host: str = "0.0.0.0", port: int = 8080):
        """
        Start MCP server (for local testing).

        In production, AgentCore Runtime manages the lifecycle.
        """
        logger.info(f"Starting MCP server for {self.tool_name} on {host}:{port}")
        self.app.run(host=host, port=port)
