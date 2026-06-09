"""
MCP Server for robot pick skill.
"""

from fastmcp import FastMCP
from .simulator_helper import get_simulator
import logging

logger = logging.getLogger(__name__)

mcp = FastMCP("pick-skill")


@mcp.tool()
async def pick(
    robot_id: str,
    object_type: str,
    object_color: str = None,
    pick_strategy: str = "auto",
    force_limit_n: float = 20.0
) -> dict:
    """
    Pick an object using robot gripper or suction.

    Args:
        robot_id: ID of robot to use (e.g., "MAV-01", "MAiRA-02")
        object_type: Type of object to pick (e.g., "actuator", "housing", "fastener")
        object_color: Optional color filter (e.g., "red", "blue")
        pick_strategy: Picking method - "grasp", "suction", or "auto"
        force_limit_n: Maximum gripping force in Newtons (1-50)

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - object_picked: str
            - grasp_quality: float (0-1)
            - duration_seconds: float
    """
    logger.info(f"Tool called: pick({robot_id}, {object_type})")

    simulator = get_simulator(robot_id)
    result = await simulator.pick(
        robot_id=robot_id,
        object_type=object_type,
        object_color=object_color,
        pick_strategy=pick_strategy,
        force_limit_n=force_limit_n
    )

    return {
        "success": result["success"],
        "robot_id": robot_id,
        "object_picked": object_type,
        "grasp_quality": result.get("grasp_quality", 0.0),
        "duration_seconds": result.get("duration", 0.0)
    }


if __name__ == "__main__":
    mcp.run(transport="sse", port=8002)
