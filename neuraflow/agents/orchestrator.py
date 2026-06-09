"""
Orchestrator Agent - Main Coordinator

The main orchestrator that:
- Parses user instructions
- Coordinates workflow between agents
- Handles high-level decision making
- Manages error recovery and routing
"""

import json
import logging
from typing import Dict, Any, Optional

from ..llm.groq_client import AgentPrompts, parse_intent
from .base import BaseAgent
from .state import OrchestratorState, WorkflowStatus


logger = logging.getLogger(__name__)


class OrchestratorAgent(BaseAgent):
    """
    Main orchestrator agent that coordinates the multi-agent workflow.
    
    Responsibilities:
    - Parse and understand user instructions
    - Route requests to appropriate agents
    - Handle workflow coordination
    - Manage error scenarios and recovery
    """
    
    def __init__(self, **kwargs):
        kwargs.pop("agent_name", None)
        super().__init__(agent_name="orchestrator", **kwargs)
    
    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Main orchestration logic.
        
        Args:
            state: Current workflow state
            
        Returns:
            Updated state with orchestration decisions
        """
        logger.info(f"Orchestrator processing task: {state['task_id']}")
        
        # Update workflow status
        updated_state = self.update_state_status(state, WorkflowStatus.INITIALIZING)
        
        try:
            # Parse user instruction if not already done
            if not updated_state.get("parsed_intent"):
                logger.info("Parsing user instruction")
                intent = await self._parse_user_instruction(
                    updated_state["user_instruction"],
                    updated_state["context"]
                )
                updated_state["parsed_intent"] = intent
            
            # Determine next workflow step
            next_agent = self._determine_next_agent(updated_state)
            
            # Update state for next agent
            if next_agent:
                updated_state["next_agent"] = next_agent
                updated_state["workflow_status"] = self._get_status_for_agent(next_agent)
                
                # Add feedback message
                feedback_msg = f"Task understood. Proceeding with {next_agent} agent."
                updated_state["feedback_messages"] = (
                    updated_state["feedback_messages"] + [feedback_msg]
                )
            else:
                # No next agent means we're done or have an error
                updated_state["workflow_complete"] = True
                updated_state["workflow_status"] = WorkflowStatus.COMPLETED
            
            # Save trace for learning
            await self.save_trace(
                updated_state["task_id"],
                {
                    "action": "orchestrate",
                    "intent": updated_state.get("parsed_intent"),
                    "next_agent": next_agent,
                    "user_instruction": updated_state["user_instruction"]
                }
            )
            
            return updated_state
            
        except Exception as e:
            logger.error(f"Orchestrator error: {e}")
            return await self.handle_error(updated_state, e)
    
    async def _parse_user_instruction(
        self,
        instruction: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Parse user instruction using Groq LLM."""
        try:
            intent = await parse_intent(instruction, context, self.llm_client)
            logger.info(f"Parsed intent: {intent.get('intent', 'unknown')}")
            return intent
        except Exception as e:
            logger.error(f"Failed to parse instruction: {e}")
            return {
                "intent": "unknown",
                "raw_instruction": instruction,
                "confidence": 0.0,
                "error": str(e)
            }
    
    def _determine_next_agent(self, state: OrchestratorState) -> Optional[str]:
        """
        Determine which agent should process next based on current state.
        
        Args:
            state: Current workflow state
            
        Returns:
            Name of next agent or None if workflow is complete
        """
        parsed_intent = state.get("parsed_intent")
        
        if not parsed_intent:
            logger.error("Cannot determine next agent without parsed intent")
            return None
        
        # Check if this is a simple informational request
        intent_type = parsed_intent.get("intent", "").lower()
        if intent_type in ["status", "info", "query"]:
            # Can be handled directly without other agents
            return None
        
        # For complex tasks, always start with perception
        if not state.get("perception_context"):
            return "perception"
        
        # If we have perception but no plan, go to planning
        if not state.get("execution_plan"):
            return "planning"
        
        # If we have a plan but no skill matching, do skill discovery
        if not state.get("discovered_skills"):
            return "skill_discovery"
        
        # If we have skills but no safety validation, validate
        if not state.get("safety_validation"):
            return "safety_validation"
        
        # If safety validation requires approval and we don't have it
        safety = state.get("safety_validation")
        if safety and safety.get("human_approval_required") and not state.get("user_responses"):
            return "human_approval"
        
        # If everything is validated but not executed, execute
        if not state.get("execution_results"):
            return "execution"
        
        # Finally, learn from the execution
        if not state.get("learning_insights"):
            return "feedback"
        
        # All done!
        return None
    
    def _get_status_for_agent(self, agent_name: str) -> WorkflowStatus:
        """Get the appropriate workflow status for each agent."""
        status_map = {
            "perception": WorkflowStatus.PERCEIVING,
            "planning": WorkflowStatus.PLANNING,
            "skill_discovery": WorkflowStatus.DISCOVERING_SKILLS,
            "safety_validation": WorkflowStatus.VALIDATING_SAFETY,
            "human_approval": WorkflowStatus.REQUIRES_APPROVAL,
            "execution": WorkflowStatus.EXECUTING,
            "feedback": WorkflowStatus.LEARNING
        }
        
        return status_map.get(agent_name, WorkflowStatus.INITIALIZING)
    
    def can_handle_directly(self, intent: Dict[str, Any]) -> bool:
        """
        Check if orchestrator can handle request directly without other agents.
        
        Args:
            intent: Parsed intent data
            
        Returns:
            True if can handle directly
        """
        intent_type = intent.get("intent", "").lower()
        simple_intents = [
            "status", "info", "query", "help", "explain",
            "list", "show", "display"
        ]
        
        return intent_type in simple_intents
    
    async def handle_simple_request(
        self,
        state: OrchestratorState
    ) -> OrchestratorState:
        """
        Handle simple requests that don't need other agents.
        
        Args:
            state: Current state
            
        Returns:
            Updated state with response
        """
        intent = state.get("parsed_intent", {})
        intent_type = intent.get("intent", "").lower()
        
        response = ""
        
        if intent_type == "status":
            # Get robot fleet status
            robots = await self.get_robot_capabilities()
            response = f"Robot fleet status: {len(robots)} robots available"
            
        elif intent_type in ["list", "show"]:
            # Show available resources
            robots = await self.get_robot_capabilities()
            skills = await self.get_available_skills()
            response = f"Available: {len(robots)} robots, {len(skills)} skills"
            
        else:
            response = "I understand your request but need more specific instructions."
        
        # Update state
        updated_state = state.copy()
        updated_state["feedback_messages"] = (
            updated_state["feedback_messages"] + [response]
        )
        updated_state["workflow_complete"] = True
        updated_state["workflow_status"] = WorkflowStatus.COMPLETED
        
        return updated_state
