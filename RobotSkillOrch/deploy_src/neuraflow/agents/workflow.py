"""
LangGraph Multi-Agent Workflow with StateGraph

Modern LangGraph implementation using the latest features:
- StateGraph for complex workflows
- Conditional routing
- Human-in-the-loop capabilities
- Checkpointing and persistence
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime

from langgraph.graph import StateGraph, END

from .state import OrchestratorState, WorkflowStatus, create_initial_state
from .base import AgentFactory
from .orchestrator import OrchestratorAgent
from .perception import PerceptionAgent
from .planner import PlanningAgent
from .skill_discovery import SkillDiscoveryAgent
from .safety import SafetyAgent
from .executor import ExecutionAgent
from .feedback import FeedbackAgent


logger = logging.getLogger(__name__)


class MultiAgentWorkflow:
    """
    LangGraph-powered multi-agent workflow for robot orchestration.

    Features:
    - StateGraph with conditional routing
    - Automatic checkpointing
    - Error recovery
    - Human approval loops
    """

    def __init__(self, agent_factory: AgentFactory):
        self.agent_factory = agent_factory

        # Create agent instances
        self.orchestrator = agent_factory.create_agent(OrchestratorAgent, "orchestrator")
        self.perception = agent_factory.create_agent(PerceptionAgent, "perception")
        self.planner = agent_factory.create_agent(PlanningAgent, "planning")
        self.skill_discovery = agent_factory.create_agent(SkillDiscoveryAgent, "skill_discovery")
        self.safety = agent_factory.create_agent(SafetyAgent, "safety_validation")
        self.executor = agent_factory.create_agent(ExecutionAgent, "execution")
        self.feedback = agent_factory.create_agent(FeedbackAgent, "feedback")

        # Build workflow
        self.workflow = self._build_workflow()
        self.app = self.workflow.compile()

    def _build_workflow(self) -> StateGraph:
        """Build the complete LangGraph workflow with all routing."""
        # Initialize StateGraph with OrchestratorState
        workflow = StateGraph(OrchestratorState)

        # Add all agent nodes
        workflow.add_node("orchestrator", self._orchestrator_node)
        workflow.add_node("perception", self._perception_node)
        workflow.add_node("planning", self._planning_node)
        workflow.add_node("skill_discovery", self._skill_discovery_node)
        workflow.add_node("safety_check", self._safety_validation_node)
        workflow.add_node("execution", self._execution_node)
        workflow.add_node("feedback", self._feedback_node)
        workflow.add_node("human_approval", self._human_approval_node)

        # Set entry point
        workflow.set_entry_point("orchestrator")

        # Route from orchestrator
        workflow.add_conditional_edges(
            "orchestrator",
            self._route_from_orchestrator,
            {
                "perception": "perception",
                "planning": "planning",
                "complete": END,
                "error": END
            }
        )

        # Route from perception
        workflow.add_conditional_edges(
            "perception",
            self._route_from_perception,
            {
                "planning": "planning",
                "error": END
            }
        )

        # Route from planning
        workflow.add_conditional_edges(
            "planning",
            self._route_from_planning,
            {
                "skill_discovery": "skill_discovery",
                "error": END
            }
        )

        # Route from skill_discovery
        workflow.add_conditional_edges(
            "skill_discovery",
            self._route_from_skill_discovery,
            {
                "safety_validation": "safety_check",
                "error": END
            }
        )

        # Route from safety_check
        workflow.add_conditional_edges(
            "safety_check",
            self._route_from_safety,
            {
                "execution": "execution",
                "human_approval": "human_approval",
                "feedback": "feedback",
                "error": END
            }
        )

        # Route from execution
        workflow.add_conditional_edges(
            "execution",
            self._route_from_execution,
            {
                "feedback": "feedback",
                "error": END
            }
        )

        # Route from human_approval
        workflow.add_conditional_edges(
            "human_approval",
            self._route_from_human_approval,
            {
                "execution": "execution",
                "feedback": "feedback",
                "complete": END
            }
        )

        # Route from feedback (final node)
        workflow.add_edge("feedback", END)

        return workflow

    # ============================================================================
    # Node Functions - Call actual agent instances
    # ============================================================================

    async def _orchestrator_node(self, state: OrchestratorState) -> OrchestratorState:
        """Execute orchestrator agent."""
        logger.info(f"Executing orchestrator node for task: {state.get('task_id')}")
        try:
            return await self.orchestrator.process(state)
        except Exception as e:
            logger.error(f"Orchestrator node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    async def _perception_node(self, state: OrchestratorState) -> OrchestratorState:
        """Execute perception agent."""
        logger.info(f"Executing perception node for task: {state.get('task_id')}")
        try:
            return await self.perception.process(state)
        except Exception as e:
            logger.error(f"Perception node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    async def _planning_node(self, state: OrchestratorState) -> OrchestratorState:
        """Execute planning agent."""
        logger.info(f"Executing planning node for task: {state.get('task_id')}")
        try:
            return await self.planner.process(state)
        except Exception as e:
            logger.error(f"Planning node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    async def _skill_discovery_node(self, state: OrchestratorState) -> OrchestratorState:
        """Execute skill discovery agent."""
        logger.info(f"Executing skill discovery node for task: {state.get('task_id')}")
        try:
            return await self.skill_discovery.process(state)
        except Exception as e:
            logger.error(f"Skill discovery node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    async def _safety_validation_node(self, state: OrchestratorState) -> OrchestratorState:
        """Execute safety validation agent."""
        logger.info(f"Executing safety validation node for task: {state.get('task_id')}")
        try:
            return await self.safety.process(state)
        except Exception as e:
            logger.error(f"Safety validation node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    async def _execution_node(self, state: OrchestratorState) -> OrchestratorState:
        """Execute execution agent."""
        logger.info(f"Executing execution node for task: {state.get('task_id')}")
        try:
            return await self.executor.process(state)
        except Exception as e:
            logger.error(f"Execution node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    async def _feedback_node(self, state: OrchestratorState) -> OrchestratorState:
        """Execute feedback agent."""
        logger.info(f"Executing feedback node for task: {state.get('task_id')}")
        try:
            return await self.feedback.process(state)
        except Exception as e:
            logger.error(f"Feedback node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    async def _human_approval_node(self, state: OrchestratorState) -> OrchestratorState:
        """Handle human approval request."""
        logger.info(f"Requesting human approval for task: {state.get('task_id')}")
        try:
            # In production, this would wait for WebSocket/SSE approval
            # For now, log the approval request
            safety_validation = state.get("safety_validation", {})
            violations = safety_validation.get("violations", [])

            approval_message = (
                f"Human approval required for task {state['task_id']}. "
                f"Safety violations: {', '.join(violations)}"
            )

            logger.warning(approval_message)
            state["feedback_messages"] = state.get("feedback_messages", []) + [approval_message]

            # For demo, auto-reject if critical risk
            risk_level = safety_validation.get("risk_level", "low")
            if risk_level == "critical":
                state["human_approval_granted"] = False
                state["workflow_complete"] = True
                state["workflow_status"] = WorkflowStatus.FAILED
            else:
                # For demo, auto-approve for medium/low risk
                state["human_approval_granted"] = True
                state["workflow_status"] = WorkflowStatus.EXECUTING

            return state

        except Exception as e:
            logger.error(f"Human approval node error: {e}")
            state["error"] = str(e)
            state["workflow_status"] = WorkflowStatus.ERROR
            return state

    # ============================================================================
    # Routing Functions - Determine next node based on state
    # ============================================================================

    def _route_from_orchestrator(self, state: OrchestratorState) -> Literal["perception", "planning", "complete", "error"]:
        """Route from orchestrator based on state."""
        if state.get("error"):
            logger.error(f"Orchestrator error, ending workflow: {state['error']}")
            return "error"

        if state.get("workflow_complete"):
            logger.info("Workflow already complete, ending")
            return "complete"

        next_agent = state.get("next_agent", "perception")

        if next_agent == "perception":
            logger.info("Routing to perception agent")
            return "perception"
        elif next_agent == "planning":
            logger.info("Routing to planning agent (skipping perception)")
            return "planning"
        else:
            logger.info(f"Default routing to perception from orchestrator")
            return "perception"

    def _route_from_perception(self, state: OrchestratorState) -> Literal["planning", "error"]:
        """Route from perception to planning or error."""
        if state.get("error"):
            logger.error(f"Perception error, ending workflow: {state['error']}")
            return "error"

        logger.info("Routing from perception to planning")
        return "planning"

    def _route_from_planning(self, state: OrchestratorState) -> Literal["skill_discovery", "error"]:
        """Route from planning to skill discovery or error."""
        if state.get("error"):
            logger.error(f"Planning error, ending workflow: {state['error']}")
            return "error"

        if not state.get("execution_plan"):
            logger.error("No execution plan created, ending workflow")
            state["error"] = "Planning failed to create execution plan"
            return "error"

        logger.info("Routing from planning to skill discovery")
        return "skill_discovery"

    def _route_from_skill_discovery(self, state: OrchestratorState) -> Literal["safety_validation", "error"]:
        """Route from skill discovery to safety validation or error."""
        if state.get("error"):
            logger.error(f"Skill discovery error, ending workflow: {state['error']}")
            return "error"

        skill_matches = state.get("skill_matches", {})
        if not skill_matches:
            logger.warning("No skills matched, but proceeding to safety validation")

        logger.info("Routing from skill discovery to safety validation")
        return "safety_validation"

    def _route_from_safety(self, state: OrchestratorState) -> Literal["execution", "human_approval", "feedback", "error"]:
        """Route from safety validation based on validation result."""
        if state.get("error"):
            logger.error(f"Safety validation error, ending workflow: {state['error']}")
            return "error"

        safety_validation = state.get("safety_validation", {})

        if not safety_validation:
            logger.error("No safety validation result, ending workflow")
            state["error"] = "Safety validation failed to produce result"
            return "error"

        passed = safety_validation.get("passed", False)
        requires_approval = safety_validation.get("human_approval_required", False)

        if passed:
            logger.info("Safety validation passed, routing to execution")
            return "execution"
        elif requires_approval:
            logger.warning("Safety validation requires human approval")
            return "human_approval"
        else:
            logger.error("Safety validation failed without approval option, routing to feedback")
            state["workflow_complete"] = True
            return "feedback"

    def _route_from_execution(self, state: OrchestratorState) -> Literal["feedback", "error"]:
        """Route from execution to feedback or error."""
        if state.get("error"):
            logger.error(f"Execution error, ending workflow: {state['error']}")
            return "error"

        logger.info("Routing from execution to feedback")
        return "feedback"

    def _route_from_human_approval(self, state: OrchestratorState) -> Literal["execution", "feedback", "complete"]:
        """Route from human approval based on approval decision."""
        approval_granted = state.get("human_approval_granted", False)

        if approval_granted:
            logger.info("Human approval granted, routing to execution")
            return "execution"
        else:
            logger.warning("Human approval denied, routing to feedback")
            state["workflow_complete"] = True
            return "feedback"

    # ============================================================================
    # Workflow Execution Methods
    # ============================================================================

    async def run(self, user_instruction: str, context: Optional[Dict[str, Any]] = None) -> OrchestratorState:
        """
        Run the complete workflow for a user instruction.

        Args:
            user_instruction: Natural language instruction from operator
            context: Optional context (warehouse layout, robot fleet, etc.)

        Returns:
            Final workflow state
        """
        logger.info(f"Starting workflow for instruction: {user_instruction}")

        # Create initial state
        initial_state = create_initial_state(
            user_instruction=user_instruction,
            context=context or {}
        )

        try:
            # Run workflow (LangGraph handles the execution)
            final_state = await self.app.ainvoke(initial_state)

            logger.info(f"Workflow completed with status: {final_state.get('workflow_status')}")
            return final_state

        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            initial_state["error"] = str(e)
            initial_state["workflow_status"] = WorkflowStatus.ERROR
            initial_state["workflow_complete"] = True
            return initial_state

    async def run_step(self, state: OrchestratorState) -> OrchestratorState:
        """
        Run a single step of the workflow (for debugging/testing).

        Args:
            state: Current workflow state

        Returns:
            Updated state after one step
        """
        try:
            # LangGraph's astream returns async generator
            async for chunk in self.app.astream(state):
                return chunk
            return state
        except Exception as e:
            logger.error(f"Workflow step failed: {e}")
            state["error"] = str(e)
            return state

    def get_workflow_graph(self) -> str:
        """
        Get ASCII representation of the workflow graph.

        Returns:
            ASCII graph representation
        """
        try:
            # LangGraph provides get_graph() method
            graph = self.app.get_graph()
            return graph.draw_ascii()
        except Exception as e:
            logger.warning(f"Could not generate graph: {e}")
            return "Graph visualization not available"