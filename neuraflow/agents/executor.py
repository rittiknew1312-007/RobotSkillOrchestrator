"""
Execution Agent - Skill Dispatching & Monitoring

Dispatches approved skills to robots via MCP (Model Context Protocol) server.
Monitors execution progress, handles failures with retries, and updates traces.

Uses MCP for tool calling following Anthropic's standard protocol.
"""

import logging
import asyncio
import os
from typing import Dict, Any, List, Optional
from datetime import datetime

from .base import BaseAgent
from .state import OrchestratorState, WorkflowStatus, AgentResult
from ..mcp.client import MCPSkillClient
from ..mcp.server import create_mcp_server


logger = logging.getLogger(__name__)


class ExecutionAgent(BaseAgent):
    """
    Execution agent for skill dispatching and monitoring.

    Responsibilities:
    - Iterate through execution plan steps
    - Dispatch skills to robot simulator (or AgentCore Gateway)
    - Poll for completion status asynchronously
    - Handle execution failures with retries
    - Update execution trace and task status
    """

    def __init__(
        self,
        max_retries: int = 3,
        use_mcp: bool = True,
        use_gateway: bool = False,
        **kwargs
    ):
        kwargs.pop("agent_name", None)
        super().__init__(agent_name="execution", **kwargs)
        self.max_retries = max_retries
        self.use_mcp = use_mcp
        self.use_gateway = use_gateway or os.getenv("USE_MCP_GATEWAY", "false").lower() == "true"

        # Initialize MCP client
        if use_mcp:
            if self.use_gateway:
                # Use HTTP gateway for AgentCore deployment
                from ..agentcore.mcp_gateway_client import MCPGatewayClient

                gateway_url = os.getenv("MCP_GATEWAY_URL", "http://localhost")
                self.mcp_client = MCPGatewayClient(base_url=gateway_url)
                logger.info(f"ExecutionAgent initialized with MCP Gateway at {gateway_url}")
            else:
                # Use local MCP server for testing
                mcp_server = create_mcp_server(
                    robot_repo=kwargs.get("robot_repo"),
                    skill_repo=kwargs.get("skill_repo"),
                    use_simulator=True  # Use simulator for now
                )
                self.mcp_client = MCPSkillClient(mcp_server)
                logger.info("ExecutionAgent initialized with local MCP client")
        else:
            self.mcp_client = None
            logger.info("ExecutionAgent initialized without MCP (legacy mode)")

    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Execute approved execution plan steps.

        Args:
            state: Current workflow state with validated plan

        Returns:
            Updated state with execution results
        """
        logger.info(f"Execution agent executing task: {state['task_id']}")

        updated_state = self.update_state_status(state, WorkflowStatus.EXECUTING)

        try:
            # Validate prerequisites
            if not state.get("execution_plan"):
                raise ValueError("execution_plan not available for execution")

            if not state.get("safety_validation", {}).get("passed", False):
                if not state.get("requires_approval", False):
                    raise ValueError("Safety validation failed and no approval granted")

            # Execute plan steps
            execution_results = await self._execute_plan(state)

            # Update state
            updated_state["execution_results"] = execution_results

            # Determine overall success
            successful_steps = sum(1 for r in execution_results if r["success"])
            total_steps = len(execution_results)
            overall_success = successful_steps == total_steps

            # Add feedback
            feedback_msg = f"Execution complete: {successful_steps}/{total_steps} steps successful"
            updated_state["feedback_messages"] = (
                updated_state["feedback_messages"] + [feedback_msg]
            )

            # Update task status
            try:
                self.task_repo.update_task_status(
                    state["task_id"],
                    status="completed" if overall_success else "failed"
                )
            except Exception as e:
                logger.warning(f"Failed to update task status: {e}")

            # Save trace
            total_duration = sum(
                (r.get("duration_seconds", 0) for r in execution_results),
                0.0
            )

            await self.save_trace(
                updated_state["task_id"],
                {
                    "agent": "execution",
                    "action": "execute_plan",
                    "steps_executed": total_steps,
                    "steps_successful": successful_steps,
                    "results": execution_results,
                    "total_duration": total_duration,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Set next agent
            updated_state["next_agent"] = "feedback"
            updated_state["workflow_complete"] = overall_success

            return updated_state

        except Exception as e:
            logger.error(f"Execution agent error: {e}")
            return await self.handle_error(updated_state, e)

    async def _execute_plan(
        self,
        state: OrchestratorState
    ) -> List[AgentResult]:
        """
        Execute all plan steps.

        Returns:
            List of execution results for each step
        """
        results = []
        execution_plan = state.get("execution_plan", [])
        skill_matches = state.get("skill_matches", {})

        for step_index, step in enumerate(execution_plan):
            step_id = step.get("step_id", f"step_{step_index}")
            action = step.get("action", "unknown")

            logger.info(f"Executing step {step_id}: {action}")

            try:
                # Get matching skill for this step
                matched_skills = skill_matches.get(step_id, [])
                if not matched_skills:
                    result = self.create_agent_result(
                        success=False,
                        data={"step_id": step_id, "action": action},
                        error=f"No matching skills found for step {step_id}",
                        confidence=0.0
                    )
                    results.append(result)
                    continue

                skill_id = matched_skills[0]  # Use first matching skill

                # Execute skill
                step_result = await self._execute_skill(
                    skill_id=skill_id,
                    step=step,
                    retry_count=0
                )

                results.append(step_result)

                # Update progress
                progress = (step_index + 1) / len(execution_plan)
                if state.get("execution_progress") is None:
                    state["execution_progress"] = {}
                state["execution_progress"][step_id] = progress

                logger.debug(f"Step {step_id} complete: {step_result['success']}")

            except Exception as e:
                logger.error(f"Step {step_id} failed: {e}")
                result = self.create_agent_result(
                    success=False,
                    data={"step_id": step_id, "action": action},
                    error=str(e),
                    confidence=0.0
                )
                results.append(result)

        return results

    async def _execute_skill(
        self,
        skill_id: str,
        step: Dict[str, Any],
        retry_count: int = 0
    ) -> AgentResult:
        """
        Execute a single skill with retry logic.

        Returns:
            Execution result
        """
        step_id = step.get("step_id", "unknown")
        start_time = datetime.utcnow()

        try:
            # Use MCP for tool calling if available
            if self.use_mcp and self.mcp_client:
                # Extract action and parameters from step
                action = step.get("action", "navigate")
                parameters = step.get("parameters", {})

                # Get robot ID from parameters or state
                robot_id = parameters.get("robot_id", "MAV-01")  # Default robot

                # Map action to MCP tool name
                tool_name = self._map_action_to_tool(action)

                # Prepare MCP tool arguments
                tool_args = {
                    "robot_id": robot_id,
                    **parameters
                }

                logger.info(f"Calling MCP tool '{tool_name}' for step {step_id}")

                # Call MCP tool with timeout
                mcp_result = await self.mcp_client.call_tool(
                    tool_name=tool_name,
                    arguments=tool_args,
                    timeout=60.0  # 60 second timeout
                )

                duration = (datetime.utcnow() - start_time).total_seconds()

                # Convert MCP result to AgentResult
                result = self.create_agent_result(
                    success=mcp_result.get("success", False),
                    data={
                        "step_id": step_id,
                        "skill_id": skill_id,
                        "tool_name": tool_name,
                        "mcp_result": mcp_result,
                        "duration_seconds": mcp_result.get("duration_seconds", duration),
                        "started_at": start_time.isoformat(),
                        "completed_at": datetime.utcnow().isoformat()
                    },
                    error=mcp_result.get("error") if not mcp_result.get("success") else None,
                    confidence=0.95 if mcp_result.get("success") else 0.0
                )

                logger.info(f"MCP tool {tool_name} execution {'succeeded' if result['success'] else 'failed'}")
                return result

            else:
                # Legacy simulation mode (fallback)
                estimated_duration = step.get("estimated_duration", 5.0)

                logger.debug(f"Simulating execution of {skill_id} for {estimated_duration}s")
                await asyncio.sleep(min(estimated_duration / 10, 1.0))  # Simulate at 10x speed

                success = True
                duration = (datetime.utcnow() - start_time).total_seconds()

                result = self.create_agent_result(
                    success=success,
                    data={
                        "step_id": step_id,
                        "skill_id": skill_id,
                        "duration_seconds": duration,
                        "started_at": start_time.isoformat(),
                        "completed_at": datetime.utcnow().isoformat()
                    },
                    error=None if success else "Skill execution failed",
                    confidence=0.95 if success else 0.0
                )

                logger.info(f"Skill {skill_id} execution {'succeeded' if success else 'failed'}")
                return result

        except Exception as e:
            logger.error(f"Skill execution error: {e}")

            # Retry logic
            if retry_count < self.max_retries:
                logger.info(f"Retrying step {step_id} ({retry_count + 1}/{self.max_retries})")
                await asyncio.sleep(2 ** retry_count)  # Exponential backoff
                return await self._execute_skill(skill_id, step, retry_count + 1)

            return self.create_agent_result(
                success=False,
                data={
                    "step_id": step_id,
                    "skill_id": skill_id,
                    "retries": retry_count
                },
                error=str(e),
                confidence=0.0
            )

    async def execute_skill_direct(
        self,
        robot_id: str,
        skill_id: str,
        parameters: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Execute a skill directly on a specific robot.

        Args:
            robot_id: Target robot ID
            skill_id: Skill to execute
            parameters: Skill parameters

        Returns:
            Execution result or None if failed
        """
        try:
            logger.info(f"Executing {skill_id} on robot {robot_id}")

            # In production, would call actual robot API
            # For now, simulate execution
            result = {
                "robot_id": robot_id,
                "skill_id": skill_id,
                "status": "completed",
                "success": True,
                "duration_seconds": 5.0,
                "result_data": {}
            }

            logger.info(f"Skill execution on {robot_id} succeeded")
            return result

        except Exception as e:
            logger.error(f"Direct skill execution failed: {e}")
            return None

    def _map_action_to_tool(self, action: str) -> str:
        """
        Map execution plan action to MCP tool name.

        Args:
            action: Action from execution plan (e.g., "navigate", "pick")

        Returns:
            MCP tool name
        """
        # Direct mapping for most common actions
        action_lower = action.lower()

        tool_mapping = {
            "navigate": "navigate",
            "move": "navigate",
            "go_to": "navigate",
            "pick": "pick",
            "grasp": "pick",
            "grab": "pick",
            "place": "place",
            "put": "place",
            "drop": "place",
            "inspect": "inspect",
            "check": "inspect",
            "examine": "inspect",
            "load": "load_machine",
            "load_machine": "load_machine",
            "unload": "unload_machine",
            "unload_machine": "unload_machine"
        }

        tool_name = tool_mapping.get(action_lower, "navigate")  # Default to navigate
        logger.debug(f"Mapped action '{action}' to MCP tool '{tool_name}'")

        return tool_name

    def estimate_remaining_time(
        self,
        execution_results: List[AgentResult],
        execution_plan: List[Dict[str, Any]]
    ) -> float:
        """Estimate remaining execution time."""
        completed_steps = len(execution_results)
        total_steps = len(execution_plan)

        if completed_steps >= total_steps:
            return 0.0

        # Average time per step from completed steps
        if execution_results:
            avg_time = sum(
                r.get("data", {}).get("duration_seconds", 0) for r in execution_results
            ) / len(execution_results)
        else:
            avg_time = 5.0  # Default 5s per step

        remaining_steps = total_steps - completed_steps
        return avg_time * remaining_steps
