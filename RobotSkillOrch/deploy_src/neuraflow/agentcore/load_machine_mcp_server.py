"""
MCP Server for load_machine skill.
"""

from fastmcp import FastMCP
from .simulator_helper import get_simulator
import logging

logger = logging.getLogger(__name__)

mcp = FastMCP("load-machine-skill")


@mcp.tool()
async def load_machine(
    robot_id: str,
    machine_id: str,
    workpiece_id: str,
    fixture_type: str = "chuck"
) -> dict:
    """
    Load a workpiece into a CNC machine or manufacturing equipment.

    Args:
        robot_id: ID of robot performing the load (e.g., "MAiRA-01")
        machine_id: ID of machine to load (e.g., "CNC-Cell-3", "Lathe-02")
        workpiece_id: ID of workpiece being loaded
        fixture_type: Fixture type - "chuck", "vise", or "clamp"

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - machine_id: str
            - workpiece_loaded: str
            - machine_ready: bool
            - duration_seconds: float
    """
    logger.info(f"Tool called: load_machine({robot_id}, {machine_id})")

    simulator = get_simulator(robot_id)
    result = await simulator.load_machine(
        robot_id=robot_id,
        machine_id=machine_id,
        workpiece_id=workpiece_id,
        fixture_type=fixture_type
    )

    return {
        "success": result["success"],
        "robot_id": robot_id,
        "machine_id": machine_id,
        "workpiece_loaded": workpiece_id,
        "machine_ready": result.get("machine_ready", False),
        "duration_seconds": result.get("duration", 0.0)
    }


if __name__ == "__main__":
    mcp.run(transport="sse", port=8005)
