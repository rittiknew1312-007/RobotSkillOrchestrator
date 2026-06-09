"""
MCP Server for robot pick skill.
"""

from neuraflow.agentcore.mcp_server_base import MCPServerBase
from neuraflow.mcp.tools import pick_tool
from neuraflow.simulator.robot_simulator import RobotSimulator
import os
import logging

logger = logging.getLogger(__name__)


class PickMCPServer(MCPServerBase):
    """MCP Server for pick skill"""

    def __init__(self):
        super().__init__(tool_definition=pick_tool)
        self.simulator = RobotSimulator(mode=os.getenv("ROBOT_SIMULATOR_MODE", "REALISTIC"))
        logger.info("PickMCPServer initialized")

    async def execute(self, arguments: dict) -> dict:
        """Execute pick operation"""
        robot_id = arguments["robot_id"]
        object_type = arguments["object_type"]

        logger.info(f"Executing pick: {robot_id} picking {object_type}")

        result = await self.simulator.pick(
            robot_id=robot_id,
            object_type=object_type,
            object_color=arguments.get("object_color"),
            pick_strategy=arguments.get("pick_strategy", "auto"),
            force_limit_n=arguments.get("force_limit_n", 20)
        )

        return {
            "success": result["success"],
            "robot_id": robot_id,
            "object_picked": object_type,
            "grasp_quality": result.get("grasp_quality", 0.0),
            "duration_seconds": result.get("duration", 0.0)
        }


if __name__ == "__main__":
    server = PickMCPServer()
    server.run(port=8002)
