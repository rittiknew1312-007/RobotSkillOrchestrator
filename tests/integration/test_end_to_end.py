"""
End-to-end integration tests for complete workflow execution.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from neuraflow.agents.workflow import MultiAgentWorkflow
from neuraflow.agents.state import WorkflowStatus, create_initial_state


class TestEndToEndWorkflow:
    """End-to-end workflow integration tests."""

    @pytest.fixture
    def full_workflow_mocked(self, mock_agent_factory):
        """Create workflow with all agents mocked for integration testing."""
        workflow = MultiAgentWorkflow(mock_agent_factory)

        # Mock orchestrator
        workflow.orchestrator.process = AsyncMock(side_effect=lambda s: {
            **s,
            "parsed_intent": {
                "intent": "pick_and_inspect",
                "objects": ["actuator"],
                "locations": ["B3"],
                "confidence": 0.95
            },
            "next_agent": "perception",
            "workflow_status": WorkflowStatus.PARSING
        })

        # Mock perception
        workflow.perception.process = AsyncMock(side_effect=lambda s: {
            **s,
            "perception_context": {
                "environment_state": {
                    "robots": [{"robot_id": "MAV-01", "status": "idle"}],
                    "available_skills": 10
                },
                "detected_objects": [
                    {"type": "actuator", "color": "red", "location": "B3"}
                ],
                "hazards": []
            },
            "next_agent": "planning",
            "workflow_status": WorkflowStatus.PERCEIVING
        })

        # Mock planner
        workflow.planner.process = AsyncMock(side_effect=lambda s: {
            **s,
            "execution_plan": [
                {
                    "step_id": "step-1",
                    "action": "navigate",
                    "parameters": {"target": "B3"},
                    "estimated_duration": 10.0
                },
                {
                    "step_id": "step-2",
                    "action": "pick",
                    "parameters": {"object": "actuator"},
                    "estimated_duration": 15.0
                },
                {
                    "step_id": "step-3",
                    "action": "inspect",
                    "parameters": {"check": "damage"},
                    "estimated_duration": 20.0
                }
            ],
            "next_agent": "skill_discovery",
            "workflow_status": WorkflowStatus.PLANNING
        })

        # Mock skill discovery
        workflow.skill_discovery.process = AsyncMock(side_effect=lambda s: {
            **s,
            "skill_matches": {
                "step-1": ["skill-navigate-001"],
                "step-2": ["skill-pick-001"],
                "step-3": ["skill-inspect-001"]
            },
            "next_agent": "safety_check",
            "workflow_status": WorkflowStatus.DISCOVERING_SKILLS
        })

        # Mock safety
        workflow.safety.process = AsyncMock(side_effect=lambda s: {
            **s,
            "safety_validation": {
                "passed": True,
                "risk_level": "low",
                "violations": [],
                "warnings": [],
                "human_approval_required": False
            },
            "next_agent": "execution",
            "workflow_status": WorkflowStatus.VALIDATING_SAFETY
        })

        # Mock executor
        workflow.executor.process = AsyncMock(side_effect=lambda s: {
            **s,
            "execution_results": [
                {"success": True, "data": {"step_id": "step-1"}, "duration_seconds": 10.0},
                {"success": True, "data": {"step_id": "step-2"}, "duration_seconds": 15.0},
                {"success": True, "data": {"step_id": "step-3"}, "duration_seconds": 20.0}
            ],
            "next_agent": "feedback",
            "workflow_status": WorkflowStatus.EXECUTING
        })

        # Mock feedback
        workflow.feedback.process = AsyncMock(side_effect=lambda s: {
            **s,
            "feedback_messages": [
                "📊 Execution Summary: 3/3 steps successful (100%)",
                "✅ Excellent execution!"
            ],
            "workflow_complete": True,
            "workflow_status": WorkflowStatus.COMPLETED
        })

        return workflow

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_successful_workflow_execution(self, full_workflow_mocked):
        """Test complete successful workflow execution."""
        workflow = full_workflow_mocked
        state = create_initial_state(
            user_instruction="Pick red actuators from B3 and inspect for damage",
            context={"warehouse_layout": {"aisles": ["B3"]}}
        )

        # Execute workflow step by step
        state = await workflow._orchestrator_node(state)
        assert state["parsed_intent"]["confidence"] > 0.9

        state = await workflow._perception_node(state)
        assert len(state["perception_context"]["detected_objects"]) > 0

        state = await workflow._planning_node(state)
        assert len(state["execution_plan"]) == 3

        state = await workflow._skill_discovery_node(state)
        assert len(state["skill_matches"]) == 3

        state = await workflow._safety_validation_node(state)
        assert state["safety_validation"]["passed"] == True

        state = await workflow._execution_node(state)
        assert len(state["execution_results"]) == 3
        assert all(r["success"] for r in state["execution_results"])

        state = await workflow._feedback_node(state)
        assert state["workflow_complete"] == True
        assert state["workflow_status"] == WorkflowStatus.COMPLETED

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_with_safety_failure(self, mock_agent_factory):
        """Test workflow with safety validation failure."""
        workflow = MultiAgentWorkflow(mock_agent_factory)

        # Setup: orchestrator → perception → planning → skill_discovery → safety FAILS
        workflow.orchestrator.process = AsyncMock(side_effect=lambda s: {
            **s,
            "parsed_intent": {"intent": "test"},
            "next_agent": "perception"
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
            "safety_validation": {
                "passed": False,
                "risk_level": "high",
                "violations": ["Battery critically low"],
                "human_approval_required": False
            }
        })

        workflow.feedback.process = AsyncMock(side_effect=lambda s: {
            **s,
            "workflow_complete": True,
            "workflow_status": WorkflowStatus.FAILED
        })

        # Execute through safety
        state = create_initial_state("Test", {})
        state = await workflow._orchestrator_node(state)
        state = await workflow._perception_node(state)
        state = await workflow._planning_node(state)
        state = await workflow._skill_discovery_node(state)
        state = await workflow._safety_validation_node(state)

        # Should route to feedback (not execution)
        route = workflow._route_from_safety(state)
        assert route == "feedback"
        assert state["workflow_complete"] == True

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_with_execution_partial_failure(self, mock_agent_factory):
        """Test workflow with partial execution failure."""
        workflow = MultiAgentWorkflow(mock_agent_factory)

        # Setup successful path until execution
        workflow.orchestrator.process = AsyncMock(side_effect=lambda s: {
            **s,
            "next_agent": "perception"
        })

        workflow.perception.process = AsyncMock(side_effect=lambda s: {
            **s,
            "perception_context": {},
            "next_agent": "planning"
        })

        workflow.planner.process = AsyncMock(side_effect=lambda s: {
            **s,
            "execution_plan": [{"step_id": "1"}, {"step_id": "2"}, {"step_id": "3"}],
            "next_agent": "skill_discovery"
        })

        workflow.skill_discovery.process = AsyncMock(side_effect=lambda s: {
            **s,
            "skill_matches": {"1": ["s1"], "2": ["s2"], "3": ["s3"]},
            "next_agent": "safety_check"
        })

        workflow.safety.process = AsyncMock(side_effect=lambda s: {
            **s,
            "safety_validation": {"passed": True},
            "next_agent": "execution"
        })

        # Execution: 2 succeed, 1 fails
        workflow.executor.process = AsyncMock(side_effect=lambda s: {
            **s,
            "execution_results": [
                {"success": True, "data": {"step_id": "1"}},
                {"success": False, "data": {"step_id": "2"}, "error": "Skill failed"},
                {"success": True, "data": {"step_id": "3"}}
            ],
            "next_agent": "feedback"
        })

        workflow.feedback.process = AsyncMock(side_effect=lambda s: {
            **s,
            "feedback_messages": ["📊 Execution Summary: 2/3 steps successful (67%)"],
            "workflow_complete": True
        })

        # Execute complete workflow
        state = create_initial_state("Test", {})
        state = await workflow._orchestrator_node(state)
        state = await workflow._perception_node(state)
        state = await workflow._planning_node(state)
        state = await workflow._skill_discovery_node(state)
        state = await workflow._safety_validation_node(state)
        state = await workflow._execution_node(state)
        state = await workflow._feedback_node(state)

        # Verify partial success
        results = state["execution_results"]
        assert len(results) == 3
        assert sum(1 for r in results if r["success"]) == 2
        assert state["workflow_complete"] == True

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_human_approval_required(self, mock_agent_factory):
        """Test workflow requiring human approval."""
        workflow = MultiAgentWorkflow(mock_agent_factory)

        # Setup through safety requiring approval
        workflow.orchestrator.process = AsyncMock(side_effect=lambda s: {
            **s,
            "next_agent": "perception"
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
            "safety_validation": {
                "passed": False,
                "risk_level": "medium",
                "violations": ["Low confidence detection"],
                "human_approval_required": True
            }
        })

        workflow.executor.process = AsyncMock(side_effect=lambda s: {
            **s,
            "execution_results": [{"success": True}],
            "next_agent": "feedback"
        })

        workflow.feedback.process = AsyncMock(side_effect=lambda s: {
            **s,
            "workflow_complete": True
        })

        # Execute through human approval
        state = create_initial_state("Test", {})
        state = await workflow._orchestrator_node(state)
        state = await workflow._perception_node(state)
        state = await workflow._planning_node(state)
        state = await workflow._skill_discovery_node(state)
        state = await workflow._safety_validation_node(state)

        # Should route to human approval
        route = workflow._route_from_safety(state)
        assert route == "human_approval"

        # Execute human approval node (auto-approves medium risk in demo)
        state = await workflow._human_approval_node(state)
        assert state["human_approval_granted"] == True

        # Should now route to execution
        route = workflow._route_from_human_approval(state)
        assert route == "execution"

        # Execute and complete
        state = await workflow._execution_node(state)
        state = await workflow._feedback_node(state)

        assert state["workflow_complete"] == True

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_error_recovery(self, mock_agent_factory):
        """Test workflow error handling and recovery."""
        workflow = MultiAgentWorkflow(mock_agent_factory)

        # Setup: orchestrator works, but perception fails
        workflow.orchestrator.process = AsyncMock(side_effect=lambda s: {
            **s,
            "next_agent": "perception"
        })

        workflow.perception.process = AsyncMock(
            side_effect=Exception("Camera unavailable")
        )

        # Execute through perception error
        state = create_initial_state("Test", {})
        state = await workflow._orchestrator_node(state)

        # Perception should handle error
        state = await workflow._perception_node(state)

        assert state["workflow_status"] == WorkflowStatus.ERROR
        assert "Camera unavailable" in state["error"]

        # Should route to error
        route = workflow._route_from_perception(state)
        assert route == "error"
