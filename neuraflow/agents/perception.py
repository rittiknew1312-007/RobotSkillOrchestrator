"""
Perception Agent - Multimodal Context Analysis

Consumes multimodal inputs (camera images, sensor data, telemetry) and
builds rich contextual understanding for planning and decision-making.

Uses Gemini Vision API for image analysis and integrates with robot telemetry.
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime

from ..llm.gemini_client import GeminiClient
from .base import BaseAgent
from .state import OrchestratorState, WorkflowStatus


logger = logging.getLogger(__name__)


class PerceptionAgent(BaseAgent):
    """
    Perception agent for multimodal context analysis.

    Responsibilities:
    - Analyze camera images using Gemini Vision
    - Extract object information (color, type, location)
    - Interpret machine status and robot telemetry
    - Build environmental understanding
    - Detect anomalies and hazards
    """

    def __init__(self, **kwargs):
        kwargs.pop("agent_name", None)
        super().__init__(agent_name="perception", **kwargs)
        # Check if LLM client is available (contains both Groq and Gemini)
        if not self.llm_client:
            logger.warning("LLM client not provided, vision analysis will be limited")

    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Process perception inputs and build environmental context.

        Args:
            state: Current workflow state

        Returns:
            Updated state with perception context
        """
        logger.info(f"Perception agent processing task: {state['task_id']}")

        updated_state = self.update_state_status(state, WorkflowStatus.PERCEIVING)

        try:
            # Get context from state
            context = state.get("context", {})

            # Extract perception data
            perception_context = await self._analyze_context(context)

            # Update state with perception results
            updated_state["perception_context"] = perception_context
            updated_state["visual_analysis"] = perception_context.get("visual_analysis")
            updated_state["environment_state"] = perception_context.get("environment_state")

            # Add feedback message
            feedback_msg = f"Environment analyzed. Detected {perception_context.get('object_count', 0)} objects."
            updated_state["feedback_messages"] = (
                updated_state["feedback_messages"] + [feedback_msg]
            )

            # Save trace
            await self.save_trace(
                updated_state["task_id"],
                {
                    "agent": "perception",
                    "action": "analyze_environment",
                    "perception_context": perception_context,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Set next agent
            updated_state["next_agent"] = "planning"
            updated_state["workflow_status"] = WorkflowStatus.PLANNING

            return updated_state

        except Exception as e:
            logger.error(f"Perception agent error: {e}")
            return await self.handle_error(updated_state, e)

    async def _analyze_context(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze provided context and extract perception data.

        Args:
            context: Context dictionary with warehouse/environment info

        Returns:
            Structured perception context
        """
        perception = {
            "timestamp": datetime.utcnow().isoformat(),
            "object_count": 0,
            "detected_objects": [],
            "environment_state": {},
            "visual_analysis": {},
            "hazards": [],
            "confidence": 0.8
        }

        try:
            # Extract warehouse layout
            if "warehouse_layout" in context:
                perception["environment_state"]["layout"] = context["warehouse_layout"]

            # Extract robot fleet info
            if "robot_fleet" in context:
                fleet = context["robot_fleet"]
                perception["environment_state"]["available_robots"] = fleet.get("total_available", 0)

            # Get active robots from database
            robots = self.get_robot_capabilities()
            perception["environment_state"]["robots"] = robots
            perception["environment_state"]["robot_count"] = len(robots)

            # Get available skills
            skills = self.get_available_skills()
            perception["environment_state"]["available_skills"] = len(skills)

            # Check for hazards or constraints
            try:
                constraints = self.constraint_repo.get_critical_constraints()
                if constraints:
                    perception["hazards"] = [
                        {
                            "type": c.constraint_type,
                            "description": c.description
                        }
                        for c in constraints[:5]  # Top 5 critical constraints
                    ]
            except Exception as e:
                logger.warning(f"Failed to retrieve constraints: {e}")

            logger.info(f"Perception analysis complete: {len(robots)} robots, {len(skills)} skills")

        except Exception as e:
            logger.error(f"Error during context analysis: {e}")
            perception["confidence"] = 0.5

        return perception

    async def analyze_image(self, image_path: str, prompt: str) -> Optional[Dict[str, Any]]:
        """
        Analyze image using Gemini Vision API.

        Args:
            image_path: Path to image file
            prompt: Analysis prompt for the vision model

        Returns:
            Image analysis results
        """
        if not self.gemini_client:
            logger.warning("Gemini client not available for image analysis")
            return None

        try:
            result = await self.gemini_client.analyze_image(
                image=image_path,
                prompt=prompt,
                context={
                    "task": "warehouse_object_detection",
                    "focus": "objects, boxes, hazards"
                }
            )
            logger.info(f"Image analysis completed")
            return result

        except Exception as e:
            logger.error(f"Image analysis failed: {e}")
            return None
