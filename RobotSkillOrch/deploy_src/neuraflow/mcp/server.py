"""
MCP Server for Robot Skills

Implements Model Context Protocol server that exposes robot skills as tools
for LLM function calling. Compatible with Claude, GPT-4, and other MCP clients.
"""

import asyncio
import logging
import os
from typing import Dict, Any, Optional, List
from datetime import datetime
import json

from .tools import ALL_TOOLS, get_tool_by_name
from ..simulator.robot_simulator import SimulationMode, create_default_fleet
from ..db.repositories import SkillRepository, RobotRepository

logger = logging.getLogger(__name__)


class RobotSkillsMCPServer:
    """
    MCP server exposing robot skills as callable tools.

    Follows MCP specification:
    - Tools list with schemas
    - Tool execution with validation
    - Async execution support
    - Error handling with MCP error codes
    """

    def __init__(
        self,
        robot_repo: Optional[RobotRepository] = None,
        skill_repo: Optional[SkillRepository] = None,
        use_simulator: bool = True
    ):
        """
        Initialize MCP server.

        Args:
            robot_repo: Repository for robot data access
            skill_repo: Repository for skill definitions
            use_simulator: If True, use RobotSimulator; if False, connect to real robots
        """
        self.robot_repo = robot_repo
        self.skill_repo = skill_repo
        self.use_simulator = use_simulator

        # Initialize robot simulator (or real robot controller)
        if use_simulator:
            mode_name = os.getenv("ROBOT_SIMULATOR_MODE", SimulationMode.REALISTIC.name)
            self.robot_controller = create_default_fleet(SimulationMode[mode_name])
            logger.info("MCP Server initialized with RobotSimulator")
        else:
            # In production, this would connect to actual robot controllers
            self.robot_controller = None
            logger.info("MCP Server initialized for real robot control")

        # Tool execution history
        self.execution_history: List[Dict[str, Any]] = []

    # ========================================================================
    # MCP Protocol Methods
    # ========================================================================

    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        List all available tools (MCP method).

        Returns:
            List of tool definitions with name, description, input_schema
        """
        logger.debug(f"MCP: list_tools called, returning {len(ALL_TOOLS)} tools")

        return [
            {
                "name": tool["name"],
                "description": tool["description"],
                "inputSchema": tool["input_schema"]
            }
            for tool in ALL_TOOLS
        ]

    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a tool (MCP method).

        Args:
            tool_name: Name of the tool to execute
            arguments: Tool parameters matching input_schema

        Returns:
            Tool execution result following MCP format:
            {
                "content": [{"type": "text", "text": "result"}],
                "isError": false
            }
        """
        logger.info(f"MCP: call_tool '{tool_name}' with args: {arguments}")

        start_time = datetime.utcnow()

        try:
            if (
                tool_name == "unload_machine"
                and "target_location" not in arguments
                and "destination" in arguments
            ):
                arguments = {**arguments, "target_location": arguments["destination"]}

            # Validate tool exists
            tool_def = get_tool_by_name(tool_name)
            if not tool_def:
                return self._error_response(f"Unknown tool: {tool_name}")

            # Validate required arguments
            required = tool_def["input_schema"].get("required", [])
            missing = [r for r in required if r not in arguments]
            if missing:
                return self._error_response(f"Missing required arguments: {', '.join(missing)}")

            # Execute tool
            result = await self._execute_tool_impl(tool_name, arguments)

            # Record execution
            execution_record = {
                "tool_name": tool_name,
                "arguments": arguments,
                "result": result,
                "start_time": start_time.isoformat(),
                "end_time": datetime.utcnow().isoformat(),
                "duration_seconds": (datetime.utcnow() - start_time).total_seconds(),
                "success": result.get("success", False)
            }
            self.execution_history.append(execution_record)

            # Format MCP response
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(result, indent=2)
                    }
                ],
                "isError": not result.get("success", False)
            }

        except Exception as e:
            logger.error(f"Tool execution error: {e}", exc_info=True)
            return self._error_response(str(e))

    # ========================================================================
    # Tool Implementations
    # ========================================================================

    async def _execute_tool_impl(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Internal tool execution dispatcher.

        Routes to appropriate handler based on tool_name.
        """
        # Map tool names to handler methods
        handlers = {
            "navigate": self._handle_navigate,
            "pick": self._handle_pick,
            "place": self._handle_place,
            "inspect": self._handle_inspect,
            "load_machine": self._handle_load_machine,
            "unload_machine": self._handle_unload_machine
        }

        handler = handlers.get(tool_name)
        if not handler:
            return {"success": False, "error": f"No handler for tool: {tool_name}"}

        return await handler(arguments)

    async def _handle_navigate(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle navigate tool."""
        robot_id = args["robot_id"]
        target = args["target_location"]

        logger.info(f"Navigating {robot_id} to {target}")

        if self.use_simulator:
            # Use simulator
            result = await self.robot_controller.execute_on_robot(
                robot_id=robot_id,
                skill_id="skill/navigate",
                inputs={"target": target, **args},
                estimated_duration=1
            )
            output = result.get("output", {})

            return {
                "success": result.get("success", False),
                "robot_id": robot_id,
                "target_location": target,
                "destination_reached": result.get("success", False),
                "path_taken": output.get("path_taken", [target]),
                "distance_meters": output.get("distance_traveled", 0),
                "duration_seconds": output.get("duration_seconds", result.get("duration", 0)),
                "final_position": output.get("position", {"location": target}),
                "obstacles_avoided": output.get("obstacles", [])
            }
        else:
            # Real robot integration would go here
            return {
                "success": False,
                "error": "Real robot integration not yet implemented"
            }

    async def _handle_pick(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle pick tool."""
        robot_id = args["robot_id"]
        object_type = args["object_type"]

        logger.info(f"Picking {object_type} with {robot_id}")

        if self.use_simulator:
            result = await self.robot_controller.execute_on_robot(
                robot_id=robot_id,
                skill_id="skill/pick_object",
                inputs={"object": object_type, **args},
                estimated_duration=1
            )
            output = result.get("output", {})

            return {
                "success": result.get("success", False),
                "robot_id": robot_id,
                "object_type": object_type,
                "object_detected": True,
                "object_grasped": result.get("success", False),
                "grasp_quality": output.get("grasp_confidence", result.get("confidence", 0.0)),
                "grasp_confidence": output.get("grasp_confidence", result.get("confidence", 0.0)),
                "force_applied_n": output.get("grasp_force_percent", 0),
                "duration_seconds": result.get("duration", 0)
            }
        else:
            return {"success": False, "error": "Real robot not implemented"}

    async def _handle_place(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle place tool."""
        robot_id = args["robot_id"]
        target = args["target_location"]

        logger.info(f"Placing object at {target} with {robot_id}")

        if self.use_simulator:
            result = await self.robot_controller.execute_on_robot(
                robot_id=robot_id,
                skill_id="skill/place_object",
                inputs={"target": target, **args},
                estimated_duration=1
            )
            output = result.get("output", {})

            return {
                "success": result.get("success", False),
                "robot_id": robot_id,
                "target_location": target,
                "placement_verified": result.get("verified", True),
                "placement_accuracy_cm": output.get("placement_accuracy_mm", 0) / 10,
                "orientation": args.get("placement_orientation", "auto"),
                "duration_seconds": result.get("duration", 0)
            }
        else:
            return {"success": False, "error": "Real robot not implemented"}

    async def _handle_inspect(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle inspect tool."""
        robot_id = args["robot_id"]
        object_id = args["object_id"]
        inspection_type = args["inspection_type"]

        logger.info(f"Inspecting {object_id} for {inspection_type} with {robot_id}")

        if self.use_simulator:
            # Simulate inspection
            import random
            confidence = random.uniform(0.75, 0.98)
            passed = confidence >= args.get("confidence_threshold", 0.85)

            return {
                "success": True,
                "robot_id": robot_id,
                "object_id": object_id,
                "inspection_type": inspection_type,
                "inspection_result": "pass" if passed else "fail",
                "quality_score": confidence,
                "inspection_passed": passed,
                "confidence": confidence,
                "defects_found": [] if passed else ["label_faded"],
                "images_captured": args.get("capture_images", True),
                "duration_seconds": random.uniform(5, 15)
            }
        else:
            return {"success": False, "error": "Real robot not implemented"}

    async def _handle_load_machine(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle load_machine tool."""
        robot_id = args["robot_id"]
        machine_id = args["machine_id"]
        workpiece_id = args["workpiece_id"]

        logger.info(f"Loading {workpiece_id} into {machine_id} with {robot_id}")

        if self.use_simulator:
            result = await self.robot_controller.execute_on_robot(
                robot_id=robot_id,
                skill_id="skill/load_machine",
                inputs={"machine": machine_id, "workpiece": workpiece_id, **args},
                estimated_duration=1
            )

            return {
                "success": result.get("success", False),
                "robot_id": robot_id,
                "machine_id": machine_id,
                "workpiece_id": workpiece_id,
                "machine_ready": True,
                "door_opened": True,
                "load_verified": args.get("verify_load", True),
                "door_closed": True,
                "duration_seconds": result.get("duration", 0)
            }
        else:
            return {"success": False, "error": "Real robot not implemented"}

    async def _handle_unload_machine(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Handle unload_machine tool."""
        robot_id = args["robot_id"]
        machine_id = args["machine_id"]
        target = args.get("target_location", args.get("destination", "output_bin"))

        logger.info(f"Unloading from {machine_id} to {target} with {robot_id}")

        if self.use_simulator:
            result = await self.robot_controller.execute_on_robot(
                robot_id=robot_id,
                skill_id="skill/unload_machine",
                inputs={"machine": machine_id, "target": target, **args},
                estimated_duration=1
            )

            return {
                "success": result.get("success", False),
                "robot_id": robot_id,
                "machine_id": machine_id,
                "target_location": target,
                "workpiece_unloaded": result.get("success", False),
                "cycle_complete": True,
                "temperature_ok": True,
                "unload_verified": args.get("verify_unload", True),
                "duration_seconds": result.get("duration", 0)
            }
        else:
            return {"success": False, "error": "Real robot not implemented"}

    # ========================================================================
    # Utility Methods
    # ========================================================================

    def _error_response(self, error_message: str) -> Dict[str, Any]:
        """Format MCP error response."""
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps({"error": error_message}, indent=2)
                }
            ],
            "isError": True
        }

    def get_execution_history(self) -> List[Dict[str, Any]]:
        """Get tool execution history."""
        return self.execution_history

    def get_statistics(self) -> Dict[str, Any]:
        """Get execution statistics."""
        if not self.execution_history:
            return {
                "total_executions": 0,
                "successful": 0,
                "failed": 0,
                "success_rate": 0.0
            }

        total = len(self.execution_history)
        successful = sum(1 for ex in self.execution_history if ex["success"])

        return {
            "total_executions": total,
            "successful": successful,
            "failed": total - successful,
            "success_rate": (successful / total * 100) if total > 0 else 0.0,
            "average_duration": sum(ex["duration_seconds"] for ex in self.execution_history) / total
        }


# ============================================================================
# Server Factory
# ============================================================================

def create_mcp_server(
    robot_repo: Optional[RobotRepository] = None,
    skill_repo: Optional[SkillRepository] = None,
    use_simulator: bool = True
) -> RobotSkillsMCPServer:
    """
    Factory function to create MCP server instance.

    Args:
        robot_repo: Repository for robot data
        skill_repo: Repository for skill data
        use_simulator: Use simulator (True) or real robots (False)

    Returns:
        Configured MCP server instance
    """
    server = RobotSkillsMCPServer(
        robot_repo=robot_repo,
        skill_repo=skill_repo,
        use_simulator=use_simulator
    )

    logger.info(f"Created MCP server with {len(ALL_TOOLS)} tools")
    return server
