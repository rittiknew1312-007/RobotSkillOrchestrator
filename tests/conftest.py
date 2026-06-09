"""
Pytest configuration and shared fixtures for PHASE 2 tests.
"""

import pytest
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional
from unittest.mock import Mock, AsyncMock, MagicMock

# Import components to test
from neuraflow.agents.state import OrchestratorState, WorkflowStatus, create_initial_state
from neuraflow.agents.base import BaseAgent, AgentFactory
from neuraflow.db.repositories import (
    RobotRepository,
    SkillRepository,
    TaskRepository,
    ConstraintRepository,
    TraceRepository,
    UserRepository
)


# ============================================================================
# Pytest Configuration
# ============================================================================

def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "asyncio: mark test as async")
    config.addinivalue_line("markers", "unit: mark test as unit test")
    config.addinivalue_line("markers", "integration: mark test as integration test")
    config.addinivalue_line("markers", "slow: mark test as slow running")


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# ============================================================================
# Mock Repositories
# ============================================================================

@pytest.fixture
def mock_robot_repo():
    """Create mock RobotRepository."""
    repo = Mock(spec=RobotRepository)

    # Mock robot data
    mock_robot = Mock()
    mock_robot.robot_id = "MAV-01"
    mock_robot.robot_type = "mobile"
    mock_robot.status = "idle"
    mock_robot.battery_percent = 85.0

    repo.get_available_robots = Mock(return_value=[mock_robot])
    repo.get_robot_by_id = Mock(return_value=mock_robot)

    return repo


@pytest.fixture
def mock_skill_repo():
    """Create mock SkillRepository."""
    repo = Mock(spec=SkillRepository)

    # Mock skill data
    mock_skill = Mock()
    mock_skill.skill_id = "skill-navigate-001"
    mock_skill.name = "navigate"
    mock_skill.category = "locomotion"
    mock_skill.is_active = True

    repo.get_all_active_skills = Mock(return_value=[mock_skill])
    repo.find_by_capability = Mock(return_value=[mock_skill])

    return repo


@pytest.fixture
def mock_task_repo():
    """Create mock TaskRepository."""
    repo = Mock(spec=TaskRepository)

    mock_task = Mock()
    mock_task.task_id = "task-123"
    mock_task.status = "pending"

    repo.create_task = Mock(return_value=mock_task)
    repo.get_task_by_id = Mock(return_value=mock_task)
    repo.update_task_status = Mock(return_value=mock_task)

    return repo


@pytest.fixture
def mock_constraint_repo():
    """Create mock ConstraintRepository."""
    repo = Mock(spec=ConstraintRepository)

    mock_constraint = Mock()
    mock_constraint.constraint_type = "safety"
    mock_constraint.is_active = True

    repo.get_critical_constraints = Mock(return_value=[mock_constraint])

    return repo


@pytest.fixture
def mock_trace_repo():
    """Create mock TraceRepository."""
    repo = Mock(spec=TraceRepository)

    mock_trace = Mock()
    mock_trace.trace_id = "trace-123"
    mock_trace.task_id = "task-123"
    mock_trace.success = True

    repo.create_trace = Mock(return_value=mock_trace)
    repo.create_trace_embedding = Mock(return_value=Mock())
    repo.get_fleet_learning_stats = Mock(return_value={
        "total_traces": 100,
        "success_rate": 95.0
    })

    return repo


@pytest.fixture
def mock_user_repo():
    """Create mock UserRepository."""
    repo = Mock(spec=UserRepository)
    return repo


@pytest.fixture
def mock_all_repos(
    mock_robot_repo,
    mock_skill_repo,
    mock_task_repo,
    mock_constraint_repo,
    mock_trace_repo,
    mock_user_repo
):
    """Bundle all mock repositories."""
    return {
        "robot_repo": mock_robot_repo,
        "skill_repo": mock_skill_repo,
        "task_repo": mock_task_repo,
        "constraint_repo": mock_constraint_repo,
        "trace_repo": mock_trace_repo,
        "user_repo": mock_user_repo
    }


# ============================================================================
# Mock Agent Factory
# ============================================================================

@pytest.fixture
def mock_agent_factory(mock_all_repos):
    """Create mock AgentFactory."""
    factory = Mock(spec=AgentFactory)

    def create_agent_mock(agent_class, name):
        """Create mock agent with process method."""
        agent = Mock()
        agent.agent_name = name
        agent.process = AsyncMock(return_value={"workflow_status": WorkflowStatus.COMPLETED})
        return agent

    factory.create_agent = Mock(side_effect=create_agent_mock)

    return factory


# ============================================================================
# Test State Fixtures
# ============================================================================

@pytest.fixture
def sample_orchestrator_state():
    """Create sample OrchestratorState for testing."""
    return create_initial_state(
        user_instruction="Pick red actuators from B3 and inspect for damage",
        context={
            "warehouse_layout": {"aisles": ["A1", "A2", "B1", "B2", "B3"]},
            "robot_fleet": ["MAV-01", "MAiRA-02"],
            "blocked_aisles": ["A2"]
        }
    )


@pytest.fixture
def sample_perception_context():
    """Sample perception context."""
    return {
        "environment_state": {
            "robots": [
                {
                    "robot_id": "MAV-01",
                    "type": "mobile",
                    "status": "idle",
                    "battery_level": 85.0
                }
            ],
            "available_skills": 10
        },
        "detected_objects": [
            {"type": "actuator", "color": "red", "location": "B3"}
        ],
        "hazards": []
    }


@pytest.fixture
def sample_execution_plan():
    """Sample execution plan."""
    return [
        {
            "step_id": "step-1",
            "action": "navigate",
            "robot_type": "mobile",
            "parameters": {"target": "B3"},
            "estimated_duration": 10.0
        },
        {
            "step_id": "step-2",
            "action": "pick",
            "robot_type": "mobile",
            "parameters": {"object": "actuator", "color": "red"},
            "estimated_duration": 15.0
        }
    ]


@pytest.fixture
def sample_skill_matches():
    """Sample skill matches."""
    return {
        "step-1": ["skill-navigate-001"],
        "step-2": ["skill-pick-001"]
    }


@pytest.fixture
def sample_safety_validation():
    """Sample safety validation result."""
    return {
        "passed": True,
        "risk_level": "low",
        "violations": [],
        "warnings": [],
        "human_approval_required": False
    }


# ============================================================================
# Mock LLM Clients
# ============================================================================

@pytest.fixture
def mock_groq_client():
    """Create mock GroqClient."""
    client = AsyncMock()

    client.generate_async = AsyncMock(return_value={
        "response": '{"intent": "pick_and_inspect", "confidence": 0.95}',
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150
        },
        "finish_reason": "stop",
        "model": "llama-3.1-70b-versatile",
        "timestamp": datetime.utcnow()
    })

    return client


@pytest.fixture
def mock_gemini_client():
    """Create mock GeminiClient."""
    client = AsyncMock()

    client.analyze_image = AsyncMock(return_value={
        "analysis": '{"detected_objects": [{"type": "actuator", "color": "red"}]}',
        "model": "gemini-1.5-pro",
        "timestamp": datetime.utcnow(),
        "prompt_tokens": 200,
        "completion_tokens": 80,
        "safety_ratings": []
    })

    return client


# ============================================================================
# Helper Functions
# ============================================================================

def create_test_state(**overrides) -> OrchestratorState:
    """Helper to create test state with overrides."""
    state = create_initial_state(
        user_instruction="Test instruction",
        context={}
    )
    state.update(overrides)
    return state


def assert_state_valid(state: OrchestratorState) -> None:
    """Assert state has required fields."""
    assert "task_id" in state
    assert "user_instruction" in state
    assert "workflow_status" in state
    assert "workflow_complete" in state


def assert_agent_result_valid(result: Dict[str, Any]) -> None:
    """Assert agent result has required fields."""
    assert "success" in result
    assert "data" in result
    assert "timestamp" in result
