"""
Unit tests for MultiAgentWorkflow routing and node execution.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from neuraflow.agents.workflow import MultiAgentWorkflow
from neuraflow.agents.state import WorkflowStatus, create_initial_state


class TestWorkflowRouting:
    """Test workflow routing functions."""

    @pytest.fixture
    def workflow(self, mock_agent_factory):
        """Create workflow instance."""
        return MultiAgentWorkflow(mock_agent_factory)

    def test_route_from_orchestrator_to_perception(self, workflow):
        """Test routing from orchestrator to perception."""
        state = create_initial_state("Test instruction", {})
        state["next_agent"] = "perception"

        result = workflow._route_from_orchestrator(state)

        assert result == "perception"

    def test_route_from_orchestrator_to_planning(self, workflow):
        """Test routing from orchestrator directly to planning."""
        state = create_initial_state("Test instruction", {})
        state["next_agent"] = "planning"

        result = workflow._route_from_orchestrator(state)

        assert result == "planning"

    def test_route_from_orchestrator_with_error(self, workflow):
        """Test routing from orchestrator with error."""
        state = create_initial_state("Test instruction", {})
        state["error"] = "Test error"

        result = workflow._route_from_orchestrator(state)

        assert result == "error"

    def test_route_from_orchestrator_already_complete(self, workflow):
        """Test routing from orchestrator when already complete."""
        state = create_initial_state("Test instruction", {})
        state["workflow_complete"] = True

        result = workflow._route_from_orchestrator(state)

        assert result == "complete"

    def test_route_from_perception_to_planning(self, workflow):
        """Test routing from perception to planning."""
        state = create_initial_state("Test instruction", {})

        result = workflow._route_from_perception(state)

        assert result == "planning"

    def test_route_from_perception_with_error(self, workflow):
        """Test routing from perception with error."""
        state = create_initial_state("Test instruction", {})
        state["error"] = "Perception failed"

        result = workflow._route_from_perception(state)

        assert result == "error"

    def test_route_from_planning_to_skill_discovery(self, workflow):
        """Test routing from planning to skill discovery."""
        state = create_initial_state("Test instruction", {})
        state["execution_plan"] = [{"step_id": "step-1"}]

        result = workflow._route_from_planning(state)

        assert result == "skill_discovery"

    def test_route_from_planning_without_plan(self, workflow):
        """Test routing from planning without execution plan."""
        state = create_initial_state("Test instruction", {})

        result = workflow._route_from_planning(state)

        assert result == "error"
        assert "error" in state

    def test_route_from_skill_discovery_to_safety(self, workflow):
        """Test routing from skill discovery to safety validation."""
        state = create_initial_state("Test instruction", {})
        state["skill_matches"] = {"step-1": ["skill-1"]}

        result = workflow._route_from_skill_discovery(state)

        assert result == "safety_validation"

    def test_route_from_safety_passed_to_execution(self, workflow):
        """Test routing from safety validation when passed."""
        state = create_initial_state("Test instruction", {})
        state["safety_validation"] = {"passed": True}

        result = workflow._route_from_safety(state)

        assert result == "execution"

    def test_route_from_safety_requires_approval(self, workflow):
        """Test routing from safety when approval required."""
        state = create_initial_state("Test instruction", {})
        state["safety_validation"] = {
            "passed": False,
            "human_approval_required": True
        }

        result = workflow._route_from_safety(state)

        assert result == "human_approval"

    def test_route_from_safety_failed_to_feedback(self, workflow):
        """Test routing from safety when failed without approval."""
        state = create_initial_state("Test instruction", {})
        state["safety_validation"] = {
            "passed": False,
            "human_approval_required": False
        }

        result = workflow._route_from_safety(state)

        assert result == "feedback"
        assert state["workflow_complete"] == True

    def test_route_from_execution_to_feedback(self, workflow):
        """Test routing from execution to feedback."""
        state = create_initial_state("Test instruction", {})

        result = workflow._route_from_execution(state)

        assert result == "feedback"

    def test_route_from_human_approval_granted(self, workflow):
        """Test routing from human approval when granted."""
        state = create_initial_state("Test instruction", {})
        state["human_approval_granted"] = True

        result = workflow._route_from_human_approval(state)

        assert result == "execution"

    def test_route_from_human_approval_denied(self, workflow):
        """Test routing from human approval when denied."""
        state = create_initial_state("Test instruction", {})
        state["human_approval_granted"] = False

        result = workflow._route_from_human_approval(state)

        assert result == "feedback"
        assert state["workflow_complete"] == True


class TestWorkflowNodes:
    """Test workflow node execution."""

    @pytest.fixture
    def workflow(self, mock_agent_factory):
        """Create workflow instance."""
        return MultiAgentWorkflow(mock_agent_factory)

    @pytest.mark.asyncio
    async def test_orchestrator_node_success(self, workflow):
        """Test orchestrator node executes successfully."""
        state = create_initial_state("Test instruction", {})

        # Mock orchestrator process
        workflow.orchestrator.process = AsyncMock(return_value={
            **state,
            "parsed_intent": "test_intent",
            "next_agent": "perception"
        })

        result = await workflow._orchestrator_node(state)

        assert result["parsed_intent"] == "test_intent"
        assert result["next_agent"] == "perception"
        workflow.orchestrator.process.assert_called_once()

    @pytest.mark.asyncio
    async def test_orchestrator_node_error_handling(self, workflow):
        """Test orchestrator node handles errors."""
        state = create_initial_state("Test instruction", {})

        # Mock orchestrator to raise error
        workflow.orchestrator.process = AsyncMock(side_effect=Exception("Test error"))

        result = await workflow._orchestrator_node(state)

        assert result["error"] == "Test error"
        assert result["workflow_status"] == WorkflowStatus.ERROR

    @pytest.mark.asyncio
    async def test_perception_node_success(self, workflow):
        """Test perception node executes successfully."""
        state = create_initial_state("Test instruction", {})

        workflow.perception.process = AsyncMock(return_value={
            **state,
            "perception_context": {"detected_objects": []}
        })

        result = await workflow._perception_node(state)

        assert "perception_context" in result
        workflow.perception.process.assert_called_once()

    @pytest.mark.asyncio
    async def test_human_approval_node_critical_risk(self, workflow):
        """Test human approval node with critical risk."""
        state = create_initial_state("Test instruction", {})
        state["safety_validation"] = {
            "risk_level": "critical",
            "violations": ["Battery too low"]
        }

        result = await workflow._human_approval_node(state)

        assert result["human_approval_granted"] == False
        assert result["workflow_complete"] == True
        assert result["workflow_status"] == WorkflowStatus.FAILED

    @pytest.mark.asyncio
    async def test_human_approval_node_medium_risk(self, workflow):
        """Test human approval node with medium risk (auto-approve)."""
        state = create_initial_state("Test instruction", {})
        state["safety_validation"] = {
            "risk_level": "medium",
            "violations": ["Low confidence"]
        }

        result = await workflow._human_approval_node(state)

        assert result["human_approval_granted"] == True
        assert result["workflow_status"] == WorkflowStatus.EXECUTING


class TestWorkflowExecution:
    """Test workflow execution methods."""

    @pytest.fixture
    def workflow(self, mock_agent_factory):
        """Create workflow instance."""
        return MultiAgentWorkflow(mock_agent_factory)

    @pytest.mark.asyncio
    async def test_workflow_run_complete(self, workflow):
        """Test complete workflow execution."""
        # Mock the compiled app
        workflow.app.ainvoke = AsyncMock(return_value={
            "task_id": "task-123",
            "workflow_status": WorkflowStatus.COMPLETED,
            "workflow_complete": True,
            "user_instruction": "Test"
        })

        result = await workflow.run("Test instruction")

        assert result["workflow_status"] == WorkflowStatus.COMPLETED
        assert result["workflow_complete"] == True
        workflow.app.ainvoke.assert_called_once()

    @pytest.mark.asyncio
    async def test_workflow_run_with_error(self, workflow):
        """Test workflow execution with error."""
        # Mock the compiled app to raise error
        workflow.app.ainvoke = AsyncMock(side_effect=Exception("Workflow failed"))

        result = await workflow.run("Test instruction")

        assert result["workflow_status"] == WorkflowStatus.ERROR
        assert "Workflow failed" in result["error"]

    def test_workflow_graph_generation(self, workflow):
        """Test workflow graph ASCII generation."""
        graph_str = workflow.get_workflow_graph()

        # Should return a string (even if visualization not available)
        assert isinstance(graph_str, str)
        assert len(graph_str) > 0


class TestWorkflowIntegration:
    """Integration tests for complete workflow paths."""

    @pytest.fixture
    def workflow_with_mocked_agents(self, mock_agent_factory):
        """Create workflow with fully mocked agents."""
        workflow = MultiAgentWorkflow(mock_agent_factory)

        # Mock all agent process methods
        workflow.orchestrator.process = AsyncMock(side_effect=lambda s: {
            **s,
            "next_agent": "perception",
            "parsed_intent": "test"
        })

        workflow.perception.process = AsyncMock(side_effect=lambda s: {
            **s,
            "perception_context": {},
            "next_agent": "planning"
        })

        workflow.planner.process = AsyncMock(side_effect=lambda s: {
            **s,
            "execution_plan": [{"step_id": "1"}],
            "next_agent": "skill_discovery"
        })

        workflow.skill_discovery.process = AsyncMock(side_effect=lambda s: {
            **s,
            "skill_matches": {"1": ["skill-1"]},
            "next_agent": "safety_check"
        })

        workflow.safety.process = AsyncMock(side_effect=lambda s: {
            **s,
            "safety_validation": {"passed": True},
            "next_agent": "execution"
        })

        workflow.executor.process = AsyncMock(side_effect=lambda s: {
            **s,
            "execution_results": [{"success": True}],
            "next_agent": "feedback"
        })

        workflow.feedback.process = AsyncMock(side_effect=lambda s: {
            **s,
            "workflow_complete": True,
            "workflow_status": WorkflowStatus.COMPLETED
        })

        return workflow

    @pytest.mark.asyncio
    async def test_happy_path_workflow(self, workflow_with_mocked_agents):
        """Test complete happy path through workflow."""
        workflow = workflow_with_mocked_agents
        state = create_initial_state("Test instruction", {})

        # Execute each node in sequence
        state = await workflow._orchestrator_node(state)
        assert state["parsed_intent"] == "test"

        state = await workflow._perception_node(state)
        assert "perception_context" in state

        state = await workflow._planning_node(state)
        assert "execution_plan" in state

        state = await workflow._skill_discovery_node(state)
        assert "skill_matches" in state

        state = await workflow._safety_validation_node(state)
        assert state["safety_validation"]["passed"] == True

        state = await workflow._execution_node(state)
        assert len(state["execution_results"]) > 0

        state = await workflow._feedback_node(state)
        assert state["workflow_complete"] == True

    @pytest.mark.asyncio
    async def test_workflow_with_human_approval_path(self, workflow_with_mocked_agents):
        """Test workflow path requiring human approval."""
        workflow = workflow_with_mocked_agents

        # Override safety to require approval
        workflow.safety.process = AsyncMock(side_effect=lambda s: {
            **s,
            "safety_validation": {
                "passed": False,
                "human_approval_required": True,
                "risk_level": "medium"
            }
        })

        state = create_initial_state("Test instruction", {})

        # Execute through safety
        state = await workflow._orchestrator_node(state)
        state = await workflow._perception_node(state)
        state = await workflow._planning_node(state)
        state = await workflow._skill_discovery_node(state)
        state = await workflow._safety_validation_node(state)

        # Should route to human approval
        route = workflow._route_from_safety(state)
        assert route == "human_approval"

        # Execute human approval node
        state = await workflow._human_approval_node(state)
        assert "human_approval_granted" in state
