"""
Planning Agent - Task Decomposition & Plan Generation

Converts high-level user goals into structured execution plans with steps,
constraints, and safety checks. Uses LLM for intelligent decomposition.

Integrates with task helper utilities for business logic.
"""

import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime

from ..llm.groq_client import GroqClient, AgentPrompts
from .base import BaseAgent
from .state import OrchestratorState, WorkflowStatus, ExecutionStep


logger = logging.getLogger(__name__)


class PlanningAgent(BaseAgent):
    """
    Planning agent for task decomposition and plan generation.

    Responsibilities:
    - Decompose high-level goals into ordered execution steps
    - Identify required robot capabilities
    - Add safety constraints to execution plan
    - Create structured ExecutionPlan with ExecutionStep records
    - Handle complex task dependencies
    """

    def __init__(self, **kwargs):
        kwargs.pop("agent_name", None)
        super().__init__(agent_name="planning", **kwargs)
        if not self.llm_client:
            logger.warning("LLM client not provided, planning will be limited")

    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Generate execution plan from parsed intent and context.

        Args:
            state: Current workflow state with parsed intent and perception context

        Returns:
            Updated state with execution plan
        """
        logger.info(f"Planning agent generating plan for task: {state['task_id']}")

        updated_state = self.update_state_status(state, WorkflowStatus.PLANNING)

        try:
            # Validate prerequisites
            if not state.get("parsed_intent"):
                raise ValueError("parsed_intent not available for planning")

            if not state.get("perception_context"):
                logger.warning("perception_context not available, using defaults")

            # Generate plan
            execution_plan = await self._generate_plan(state)

            if not execution_plan:
                raise ValueError("Failed to generate execution plan")

            # Create execution steps in database
            steps = []
            for i, step in enumerate(execution_plan):
                db_step = self.task_repo.create_execution_step(
                    task_id=state["task_id"],
                    step_index=i,
                    agent_name="planner",
                    action_type=step.get("action", "unknown"),
                    parameters=step,
                    status="planned"
                )
                steps.append(step)

            # Update state
            updated_state["execution_plan"] = steps
            updated_state["plan_confidence"] = 0.85

            # Add feedback
            feedback_msg = f"Plan generated with {len(steps)} steps. Confidence: 85%"
            updated_state["feedback_messages"] = (
                updated_state["feedback_messages"] + [feedback_msg]
            )

            # Save trace
            await self.save_trace(
                updated_state["task_id"],
                {
                    "agent": "planner",
                    "action": "generate_plan",
                    "steps": len(steps),
                    "plan": steps,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Set next agent
            updated_state["next_agent"] = "skill_discovery"

            return updated_state

        except Exception as e:
            logger.error(f"Planning agent error: {e}")
            return await self.handle_error(updated_state, e)

    async def _generate_plan(self, state: OrchestratorState) -> Optional[List[Dict[str, Any]]]:
        """
        Generate execution plan using LLM or rule-based approach.

        Args:
            state: Current workflow state

        Returns:
            List of execution steps or None if generation fails
        """
        try:
            parsed_intent = state.get("parsed_intent", {})
            intent_text = parsed_intent.get("intent", "unknown")

            logger.info(f"Generating plan for intent: {intent_text}")

            # Try LLM-based planning if LLM client available
            if self.llm_client:
                plan = await self._generate_plan_with_llm(state)
                if plan:
                    return plan

            # Fallback to rule-based planning
            plan = self._generate_plan_rule_based(state)
            return plan

        except Exception as e:
            logger.error(f"Failed to generate plan: {e}")
            return None

    async def _generate_plan_with_llm(self, state: OrchestratorState) -> Optional[List[Dict[str, Any]]]:
        """Generate plan using Groq LLM."""
        try:
            parsed_intent = state.get("parsed_intent", {})
            perception = state.get("perception_context", {})

            # Build system prompt
            system_prompt = """You are a robot task planning agent. Given a user intent,
generate a detailed execution plan with specific steps, required resources, and constraints.
Return JSON with array of steps: [{"action": "...", "robot_id": "...", "parameters": {...}}]"""

            user_message = f"""
Intent: {parsed_intent.get('intent', 'unknown')}
User Instruction: {state.get('user_instruction', '')}
Available Robots: {perception.get('environment_state', {}).get('robot_count', 0)}
Available Skills: {perception.get('environment_state', {}).get('available_skills', 0)}
Constraints: {len(perception.get('hazards', []))} critical hazards

Generate a detailed step-by-step execution plan."""

            # Call LLM via unified client
            response = await self.llm_client.generate_async(
                system_prompt=system_prompt,
                user_message=user_message,
                temperature=0.5,
                max_tokens=2048
            )

            if response.get("response"):
                # Parse JSON response
                try:
                    plan_text = response["response"]
                    # Extract JSON from response
                    start = plan_text.find('[')
                    end = plan_text.rfind(']') + 1
                    if start >= 0 and end > start:
                        json_str = plan_text[start:end]
                        plan = json.loads(json_str)
                        logger.info(f"LLM generated plan with {len(plan)} steps")
                        return plan
                except json.JSONDecodeError:
                    logger.warning("Failed to parse LLM response as JSON")
                    return None

        except Exception as e:
            logger.error(f"LLM planning failed: {e}")
            return None

    def _generate_plan_rule_based(self, state: OrchestratorState) -> List[Dict[str, Any]]:
        """Generate basic plan using rule-based approach as fallback."""
        try:
            parsed_intent = state.get("parsed_intent", {})
            intent = parsed_intent.get("intent", "").lower()

            plan = []

            # Simple rule-based decomposition
            if "move" in intent or "transport" in intent:
                plan = [
                    {
                        "step_id": "step_1",
                        "action": "navigate",
                        "robot_id": None,  # Will be filled by skill discovery
                        "skill_name": "navigate",
                        "parameters": {"target": "source_location"},
                        "constraints": ["no_human_collision", "avoid_obstacles"],
                        "priority": 5
                    },
                    {
                        "step_id": "step_2",
                        "action": "pick",
                        "robot_id": None,
                        "skill_name": "pick",
                        "parameters": {"object": "item"},
                        "constraints": ["safe_grip"],
                        "priority": 5
                    },
                    {
                        "step_id": "step_3",
                        "action": "navigate",
                        "robot_id": None,
                        "skill_name": "navigate",
                        "parameters": {"target": "destination"},
                        "constraints": ["no_human_collision"],
                        "priority": 5
                    },
                    {
                        "step_id": "step_4",
                        "action": "place",
                        "robot_id": None,
                        "skill_name": "place",
                        "parameters": {"location": "destination"},
                        "constraints": ["safe_release"],
                        "priority": 5
                    }
                ]

            elif "inspect" in intent:
                plan = [
                    {
                        "step_id": "step_1",
                        "action": "navigate",
                        "robot_id": None,
                        "skill_name": "navigate",
                        "parameters": {"target": "inspection_location"},
                        "constraints": [],
                        "priority": 5
                    },
                    {
                        "step_id": "step_2",
                        "action": "inspect",
                        "robot_id": None,
                        "skill_name": "inspect",
                        "parameters": {"inspection_type": "visual"},
                        "constraints": ["high_confidence"],
                        "priority": 7
                    }
                ]

            else:
                # Generic single-step plan
                plan = [
                    {
                        "step_id": "step_1",
                        "action": intent or "unknown",
                        "robot_id": None,
                        "skill_name": None,
                        "parameters": {"instruction": state.get("user_instruction", "")},
                        "constraints": [],
                        "priority": 5
                    }
                ]

            logger.info(f"Generated rule-based plan with {len(plan)} steps")
            return plan

        except Exception as e:
            logger.error(f"Rule-based planning failed: {e}")
            return []
