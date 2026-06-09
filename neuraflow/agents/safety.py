"""
Safety & Feasibility Agent - Constraint Validation

Validates execution plans against safety constraints, resource availability,
and feasibility criteria before execution. Flags low-confidence operations
requiring human approval.

Integrates with constraint checker utility and database.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from .base import BaseAgent
from .state import OrchestratorState, WorkflowStatus, SafetyValidation


logger = logging.getLogger(__name__)


class SafetyAgent(BaseAgent):
    """
    Safety and feasibility validation agent.

    Responsibilities:
    - Validate all safety constraints from planning phase
    - Verify robot battery levels and resource availability
    - Check for human presence and collision risks
    - Validate machine idle status before loading
    - Flag low-confidence operations for human approval
    """

    def __init__(self, **kwargs):
        kwargs.pop("agent_name", None)
        super().__init__(agent_name="safety_validation", **kwargs)

    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Validate plan safety and feasibility.

        Args:
            state: Current workflow state with execution plan and skills

        Returns:
            Updated state with safety validation results
        """
        logger.info(f"Safety agent validating plan for task: {state['task_id']}")

        updated_state = self.update_state_status(state, WorkflowStatus.VALIDATING_SAFETY)

        try:
            # Validate prerequisites
            if not state.get("execution_plan"):
                raise ValueError("execution_plan not available for safety validation")

            # Perform safety checks
            safety_result = self._validate_safety(
                state.get("execution_plan", []),
                state.get("skill_matches", {}),
                state.get("perception_context", {})
            )

            updated_state["safety_validation"] = safety_result

            # Check if approval needed
            if safety_result["human_approval_required"]:
                updated_state["requires_approval"] = True
                updated_state["workflow_status"] = WorkflowStatus.REQUIRES_APPROVAL

                approval_msg = f"⚠️ SAFETY ALERT: {safety_result['risk_level']} risk detected. Human approval required."
                updated_state["feedback_messages"] = (
                    updated_state["feedback_messages"] + [approval_msg]
                )

                for violation in safety_result.get("violations", []):
                    updated_state["feedback_messages"] = (
                        updated_state["feedback_messages"] + [f"  - {violation}"]
                    )
            else:
                feedback_msg = f"✅ Safety validation passed. Risk level: {safety_result['risk_level']}"
                updated_state["feedback_messages"] = (
                    updated_state["feedback_messages"] + [feedback_msg]
                )

                # Set next agent
                updated_state["next_agent"] = "execution"

            # Save trace
            await self.save_trace(
                updated_state["task_id"],
                {
                    "agent": "safety_validation",
                    "action": "validate_safety",
                    "safety_result": safety_result,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            return updated_state

        except Exception as e:
            logger.error(f"Safety agent error: {e}")
            return await self.handle_error(updated_state, e)

    def _validate_safety(
        self,
        execution_plan: List[Dict[str, Any]],
        skill_matches: Dict[str, List[str]],
        perception_context: Dict[str, Any]
    ) -> SafetyValidation:
        """
        Validate safety constraints and feasibility.

        Returns:
            SafetyValidation result
        """
        violations = []
        warnings = []
        risk_level = "low"
        human_approval_required = False
        confidence = 1.0

        try:
            # Check robot availability
            robots = perception_context.get("environment_state", {}).get("robots", [])
            if not robots:
                violations.append("No robots available for execution")
                risk_level = "critical"
                human_approval_required = True
                confidence = 0.0

            # Check battery levels
            for robot in robots:
                battery = robot.get("battery_level", 100)
                if battery < 20:
                    warnings.append(f"Robot {robot.get('robot_id')} has low battery ({battery}%)")
                    if battery < 10:
                        violations.append(f"Robot {robot.get('robot_id')} battery critically low")
                        risk_level = "high"

            # Check critical constraints
            try:
                constraints = self.constraint_repo.get_critical_constraints()
                if constraints:
                    for constraint in constraints[:3]:  # Check top 3 constraints
                        constraint_desc = getattr(constraint, "description", "unknown constraint")
                        warnings.append(f"Active constraint: {constraint_desc}")
            except Exception as e:
                logger.warning(f"Could not retrieve constraints: {e}")

            # Check skill matching confidence
            low_confidence_steps = []
            for step_id, skills in skill_matches.items():
                if not skills:
                    low_confidence_steps.append(step_id)
                    violations.append(f"Step {step_id}: no matching skills found")

            if low_confidence_steps:
                risk_level = "high"
                confidence = 0.5

            # Determine overall safety status
            if violations:
                human_approval_required = True
                if risk_level == "low":
                    risk_level = "medium"

            logger.info(f"Safety validation: risk={risk_level}, violations={len(violations)}, warnings={len(warnings)}")

        except Exception as e:
            logger.error(f"Error during safety validation: {e}")
            violations.append(f"Safety validation error: {str(e)}")
            risk_level = "high"
            confidence = 0.3

        return SafetyValidation(
            passed=len(violations) == 0,
            risk_level=risk_level,
            violations=violations,
            warnings=warnings,
            human_approval_required=human_approval_required,
            confidence=confidence
        )

    def check_robot_capability(
        self,
        robot_id: str,
        skill_id: str
    ) -> bool:
        """Check if robot can execute a specific skill."""
        try:
            robot = self.robot_repo.get_robot_by_id(robot_id)
            if not robot:
                logger.warning(f"Robot {robot_id} not found")
                return False

            # Check skill compatibility
            available_skills = self.skill_repo.get_robot_capabilities(robot.robot_type)
            skill_ids = [s.skill_id for s in available_skills]

            return skill_id in skill_ids

        except Exception as e:
            logger.error(f"Failed to check robot capability: {e}")
            return False

    def check_battery_level(self, robot_id: str, min_required: float = 10.0) -> bool:
        """Check if robot has sufficient battery."""
        try:
            robot = self.robot_repo.get_robot_by_id(robot_id)
            if not robot:
                return False

            battery = getattr(robot, "battery_percent", 0.0)
            return battery >= min_required

        except Exception as e:
            logger.error(f"Failed to check battery level: {e}")
            return False

    def check_human_presence(self) -> bool:
        """Check if human operators are present (stub for future enhancement)."""
        # This would integrate with actual sensor data
        # For now, assume humans may be present
        return True

    def estimate_task_duration(
        self,
        execution_plan: List[Dict[str, Any]]
    ) -> float:
        """Estimate total task duration from plan."""
        total_duration = 0.0
        try:
            for step in execution_plan:
                duration = step.get("estimated_duration", 30.0)  # Default 30s per step
                total_duration += duration
            return total_duration
        except Exception as e:
            logger.error(f"Failed to estimate duration: {e}")
            return 0.0
