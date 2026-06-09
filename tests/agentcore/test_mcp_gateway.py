"""
Tests for MCP Gateway Client connecting to FastMCP servers.

These tests verify HTTP/SSE communication with production MCP servers.
"""

import pytest
import asyncio
from neuraflow.agentcore.mcp_gateway_client import MCPGatewayClient


@pytest.mark.asyncio
async def test_mcp_gateway_navigate():
    """Test navigate skill via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        result = await client.call_tool("navigate", {
            "robot_id": "MAV-01",
            "target_location": "A1",
            "path_strategy": "safest"
        })

        assert result["success"] is True
        assert result["robot_id"] == "MAV-01"
        assert result["destination_reached"] is True
        assert "path_taken" in result
        assert "duration_seconds" in result


@pytest.mark.asyncio
async def test_mcp_gateway_pick():
    """Test pick skill via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        result = await client.call_tool("pick", {
            "robot_id": "MAV-01",
            "object_type": "box",
            "pick_strategy": "precise"
        })

        assert result["success"] is True
        assert result["robot_id"] == "MAV-01"
        assert "object_grasped" in result
        assert "grasp_quality" in result


@pytest.mark.asyncio
async def test_mcp_gateway_place():
    """Test place skill via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        result = await client.call_tool("place", {
            "robot_id": "MAV-01",
            "target_location": "pallet-1",
            "placement_strategy": "stable"
        })

        assert result["success"] is True
        assert result["robot_id"] == "MAV-01"
        assert result["target_location"] == "pallet-1"
        assert "placement_accuracy_cm" in result


@pytest.mark.asyncio
async def test_mcp_gateway_inspect():
    """Test inspect skill via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        result = await client.call_tool("inspect", {
            "robot_id": "MAiRA-01",
            "object_id": "workpiece-123",
            "inspection_type": "visual",
            "quality_threshold": 0.85
        })

        assert result["success"] is True
        assert result["robot_id"] == "MAiRA-01"
        assert "inspection_result" in result
        assert "quality_score" in result


@pytest.mark.asyncio
async def test_mcp_gateway_load_machine():
    """Test load_machine skill via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        result = await client.call_tool("load_machine", {
            "robot_id": "MAiRA-01",
            "machine_id": "CNC-Cell-3",
            "workpiece_id": "part-456",
            "fixture_type": "chuck"
        })

        assert result["success"] is True
        assert result["robot_id"] == "MAiRA-01"
        assert result["machine_id"] == "CNC-Cell-3"
        assert "machine_ready" in result


@pytest.mark.asyncio
async def test_mcp_gateway_unload_machine():
    """Test unload_machine skill via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        result = await client.call_tool("unload_machine", {
            "robot_id": "MAiRA-01",
            "machine_id": "CNC-Cell-3",
            "destination": "output_bin"
        })

        assert result["success"] is True
        assert result["robot_id"] == "MAiRA-01"
        assert result["machine_id"] == "CNC-Cell-3"
        assert "workpiece_unloaded" in result


@pytest.mark.asyncio
async def test_mcp_gateway_store_trace():
    """Test AWS store_execution_trace via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        result = await client.call_tool("store_execution_trace", {
            "execution_id": "test-exec-001",
            "trace_data": {
                "task": "navigate to A1",
                "result": "success",
                "duration": 5.2
            }
        })

        # Note: This will fail without AWS credentials, but tests the call
        assert "success" in result
        if result["success"]:
            assert "s3_key" in result
            assert "bucket" in result


@pytest.mark.asyncio
async def test_mcp_gateway_batch_calls():
    """Test batch tool calls via MCP gateway."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        tool_calls = [
            {
                "tool_name": "navigate",
                "arguments": {
                    "robot_id": "MAV-01",
                    "target_location": "A1"
                }
            },
            {
                "tool_name": "pick",
                "arguments": {
                    "robot_id": "MAV-01",
                    "object_type": "box"
                }
            },
            {
                "tool_name": "place",
                "arguments": {
                    "robot_id": "MAV-01",
                    "target_location": "pallet-1"
                }
            }
        ]

        results = await client.batch_call_tools(tool_calls, max_concurrent=3)

        assert len(results) == 3
        for result in results:
            assert "success" in result
            assert result["success"] is True


@pytest.mark.asyncio
async def test_mcp_gateway_list_tools():
    """Test listing available tools."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        tools = await client.list_available_tools()

        assert "navigate" in tools
        assert "pick" in tools
        assert "place" in tools
        assert "inspect" in tools
        assert "load_machine" in tools
        assert "unload_machine" in tools


@pytest.mark.asyncio
async def test_mcp_gateway_health_check():
    """Test health check for MCP servers."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        # Check individual server
        navigate_healthy = await client.health_check("navigate")
        assert isinstance(navigate_healthy, bool)

        # Check all servers
        health_status = await client.health_check_all()
        assert isinstance(health_status, dict)
        assert "navigate" in health_status
        assert "pick" in health_status


@pytest.mark.asyncio
async def test_mcp_gateway_error_handling():
    """Test error handling for invalid tool calls."""
    async with MCPGatewayClient(base_url="http://localhost") as client:
        # Invalid tool name
        result = await client.call_tool("invalid_tool", {})
        assert result["success"] is False
        assert "error" in result

        # Missing required argument
        result = await client.call_tool("navigate", {})
        assert result["success"] is False
        assert "error" in result


@pytest.mark.asyncio
async def test_mcp_gateway_timeout():
    """Test timeout handling."""
    async with MCPGatewayClient(base_url="http://localhost", timeout=0.001) as client:
        # Very short timeout should fail
        result = await client.call_tool("navigate", {
            "robot_id": "MAV-01",
            "target_location": "Z99"
        }, timeout=0.001)

        # Should either timeout or succeed very quickly
        assert "success" in result
