"""
MCP Server for robot inspect skill.
"""

from fastmcp import FastMCP
from .simulator_helper import get_simulator
import logging

logger = logging.getLogger(__name__)

mcp = FastMCP("inspect-skill")


@mcp.tool()
async def inspect(
    robot_id: str,
    object_id: str,
    inspection_type: str = "visual",
    quality_threshold: float = 0.85
) -> dict:
    """
    Perform quality inspection on an object using vision or sensors.

    Args:
        robot_id: ID of robot with inspection capability (e.g., "MAiRA-01", "4NE1-02")
        object_id: ID or description of object to inspect
        inspection_type: Type of inspection - "visual", "dimensional", or "defect_detection"
        quality_threshold: Minimum acceptable quality score (0-1)

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - object_id: str
            - inspection_result: str ("pass" or "fail")
            - quality_score: float (0-1)
            - defects_found: list
            - confidence: float (0-1)
            - duration_seconds: float
    """
    logger.info(f"Tool called: inspect({robot_id}, {object_id})")

    simulator = get_simulator(robot_id)
    result = await simulator.inspect(
        robot_id=robot_id,
        object_id=object_id,
        inspection_type=inspection_type,
        quality_threshold=quality_threshold
    )

    return {
        "success": result["success"],
        "robot_id": robot_id,
        "object_id": object_id,
        "inspection_result": result.get("result", "unknown"),
        "quality_score": result.get("quality_score", 0.0),
        "defects_found": result.get("defects", []),
        "confidence": result.get("confidence", 0.0),
        "duration_seconds": result.get("duration", 0.0)
    }


if __name__ == "__main__":
    mcp.run(transport="sse", port=8004)
