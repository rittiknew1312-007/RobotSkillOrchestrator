"""
MCP Server for robot navigation skill.

Implements proper MCP protocol with @tool decorator and HTTP transport.
Deployed to AWS Bedrock AgentCore Runtime.
"""

from fastmcp import FastMCP
from .simulator_helper import get_simulator
import logging

logger = logging.getLogger(__name__)

# Create FastMCP server
mcp = FastMCP("navigate-skill")


@mcp.tool()
async def navigate(
    robot_id: str,
    target_location: str,
    path_strategy: str = "safest",
    avoid_aisles: list[str] = None
) -> dict:
    """
    Navigate a mobile robot to a warehouse location.

    Args:
        robot_id: ID of robot to navigate (e.g., "MAV-01", "MAiRA-02")
        target_location: Target warehouse location (e.g., "B3", "shelf-A2")
        path_strategy: Path planning strategy - "safest", "fastest", or "energy_efficient"
        avoid_aisles: List of aisles to avoid (e.g., ["A2", "B5"])

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - target_location: str
            - distance_meters: float
            - duration_seconds: float
            - path_taken: list
            - battery_used_percent: float
    """
    logger.info(f"Tool called: navigate({robot_id} -> {target_location})")

    if avoid_aisles is None:
        avoid_aisles = []

    # Execute via simulator or real robot
    simulator = get_simulator(robot_id)
    result = await simulator.navigate(
        robot_id=robot_id,
        target_location=target_location,
        path_strategy=path_strategy,
        avoid_aisles=avoid_aisles
    )

    return {
        "success": result["success"],
        "robot_id": robot_id,
        "target_location": target_location,
        "distance_meters": result.get("distance", 0.0),
        "duration_seconds": result.get("duration", 0.0),
        "path_taken": result.get("path", []),
        "battery_used_percent": result.get("battery_used", 0.0)
    }


# For AgentCore deployment, this would be served via HTTP transport
# AgentCore Runtime will call: mcp.run(transport="sse")
if __name__ == "__main__":
    # Run with HTTP/SSE transport for production
    mcp.run(transport="sse", port=8001)
