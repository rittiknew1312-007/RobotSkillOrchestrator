"""
MCP Server for unload_machine skill.
"""

from fastmcp import FastMCP
from .simulator_helper import get_simulator
import logging

logger = logging.getLogger(__name__)

mcp = FastMCP("unload-machine-skill")


@mcp.tool()
async def unload_machine(
    robot_id: str,
    machine_id: str,
    destination: str = "output_bin"
) -> dict:
    """
    Unload a finished workpiece from a CNC machine or manufacturing equipment.

    Args:
        robot_id: ID of robot performing the unload (e.g., "MAiRA-01")
        machine_id: ID of machine to unload from (e.g., "CNC-Cell-3")
        destination: Where to place unloaded workpiece (e.g., "output_bin", "pallet-2")

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - machine_id: str
            - workpiece_unloaded: bool
            - destination: str
            - duration_seconds: float
    """
    logger.info(f"Tool called: unload_machine({robot_id}, {machine_id})")

    simulator = get_simulator(robot_id)
    result = await simulator.unload_machine(
        robot_id=robot_id,
        machine_id=machine_id,
        destination=destination
    )

    return {
        "success": result["success"],
        "robot_id": robot_id,
        "machine_id": machine_id,
        "workpiece_unloaded": result.get("unloaded", False),
        "destination": destination,
        "duration_seconds": result.get("duration", 0.0)
    }


if __name__ == "__main__":
    mcp.run(transport="sse", port=8006)
