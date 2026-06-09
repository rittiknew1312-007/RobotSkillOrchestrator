"""
MCP (Model Context Protocol) Integration for Robot Skills

This module provides MCP server and client implementations for
tool calling and skill execution following Anthropic's MCP standard.
"""

from .server import RobotSkillsMCPServer
from .client import MCPSkillClient
from .tools import (
    navigate_tool,
    pick_tool,
    place_tool,
    inspect_tool,
    load_machine_tool,
    unload_machine_tool
)

__all__ = [
    "RobotSkillsMCPServer",
    "MCPSkillClient",
    "navigate_tool",
    "pick_tool",
    "place_tool",
    "inspect_tool",
    "load_machine_tool",
    "unload_machine_tool"
]
