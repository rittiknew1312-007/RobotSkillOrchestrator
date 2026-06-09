"""
MCP Server for robot navigation skill.

Deployed to AWS Bedrock AgentCore Runtime as individual microservice.
"""

from neuraflow.agentcore.mcp_server_base import MCPServerBase
from neuraflow.mcp.tools import navigate_tool
from neuraflow.simulator.robot_simulator import RobotSimulator
import os
import logging

logger = logging.getLogger(__name__)


class NavigateMCPServer(MCPServerBase):
    """MCP Server for navigate skill"""

    def __init__(self):
        super().__init__(tool_definition=navigate_tool)

        # Initialize robot simulator
        simulator_mode = os.getenv("ROBOT_SIMULATOR_MODE", "REALISTIC")
        self.simulator = RobotSimulator(mode=simulator_mode)

        logger.info(f"NavigateMCPServer initialized (simulator mode: {simulator_mode})")

    async def execute(self, arguments: dict) -> dict:
        """
        Execute navigation via simulator or real robot.

        Args:
            arguments: {
                robot_id: str,
                target_location: str,
                path_strategy: str (optional),
                avoid_aisles: list (optional)
            }

        Returns:
            dict with navigation result
        """
        robot_id = arguments["robot_id"]
        target_location = arguments["target_location"]
        path_strategy = arguments.get("path_strategy", "safest")
        avoid_aisles = arguments.get("avoid_aisles", [])

        logger.info(f"Executing navigate: {robot_id} -> {target_location}")

        # Call simulator (or real robot controller in production)
        result = await self.simulator.navigate(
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


if __name__ == "__main__":
    server = NavigateMCPServer()
    server.run(port=8001)
