"""
MCP Server for robot place skill.
"""

from fastmcp import FastMCP
from .simulator_helper import get_simulator
import logging

logger = logging.getLogger(__name__)

mcp = FastMCP("place-skill")


@mcp.tool()
async def place(
    robot_id: str,
    target_location: str,
    placement_strategy: str = "stable",
    orientation_degrees: float = 0.0
) -> dict:
    """
    Place a held object at target location.

    Args:
        robot_id: ID of robot holding object (e.g., "MAV-01")
        target_location: Target placement location (e.g., "pallet-1", "bin-A3")
        placement_strategy: Strategy - "stable", "precise", or "fast"
        orientation_degrees: Object orientation (0-360 degrees)

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - target_location: str
            - placement_accuracy_cm: float
            - duration_seconds: float
    """
    logger.info(f"Tool called: place({robot_id}, {target_location})")

    simulator = get_simulator(robot_id)
    result = await simulator.place(
        robot_id=robot_id,
        target_location=target_location,
        placement_strategy=placement_strategy,
        orientation_degrees=orientation_degrees
    )

    return {
        "success": result["success"],
        "robot_id": robot_id,
        "target_location": target_location,
        "placement_accuracy_cm": result.get("accuracy", 0.0),
        "duration_seconds": result.get("duration", 0.0)
    }


if __name__ == "__main__":
    mcp.run(transport="sse", port=8003)
