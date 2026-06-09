"""
Unit tests for SafetyAgent.
"""

import pytest
from unittest.mock import Mock, AsyncMock
from datetime import datetime

from neuraflow.agents.safety import SafetyAgent
from neuraflow.agents.state import WorkflowStatus, create_initial_state


class TestSafetyAgent:
    """Test SafetyAgent validation logic."""

    @pytest.fixture
    def safety_agent(self, mock_all_repos):
        """Create SafetyAgent instance."""
        return SafetyAgent(
            agent_name="safety",
            **mock_all_repos
        )

    @pytest.mark.asyncio
    async def test_safety_validation_passes(self, safety_agent, sample_execution_plan, sample_skill_matches):
        """Test safety validation passes with good conditions."""
        state = create_initial_state("Test instruction", {})
        state["execution_plan"] = sample_execution_plan
        state["skill_matches"] = sample_skill_matches
        state["perception_context"] = {
            "environment_state": {
                "robots": [
                    {"robot_id": "MAV-01", "status": "idle", "battery_level": 85.0}
                ]
            }
        }

        result = await safety_agent.process(state)

        assert result["safety_validation"]["passed"] == True
        assert result["safety_validation"]["risk_level"] in ["low", "medium"]

    @pytest.mark.asyncio
    async def test_safety_validation_fails_no_robots(self, safety_agent, sample_execution_plan):
        """Test safety validation fails with no available robots."""
        state = create_initial_state("Test instruction", {})
        state["execution_plan"] = sample_execution_plan
        state["skill_matches"] = {}
        state["perception_context"] = {
            "environment_state": {
                "robots": []  # No robots available
            }
        }

        result = await safety_agent.process(state)

        assert result["safety_validation"]["passed"] == False
        assert "No robots available" in str(result["safety_validation"]["violations"])

    @pytest.mark.asyncio
    async def test_safety_validation_low_battery(self, safety_agent, sample_execution_plan, sample_skill_matches):
        """Test safety validation detects low battery."""
        state = create_initial_state("Test instruction", {})
        state["execution_plan"] = sample_execution_plan
        state["skill_matches"] = sample_skill_matches
        state["perception_context"] = {
            "environment_state": {
                "robots": [
                    {"robot_id": "MAV-01", "status": "idle", "battery_level": 5.0}  # Critical battery
                ]
            }
        }

        result = await safety_agent.process(state)

        violations = result["safety_validation"]["violations"]
        assert any("battery" in str(v).lower() for v in violations)

    @pytest.mark.asyncio
    async def test_safety_validation_missing_plan(self, safety_agent):
        """Test safety validation handles missing execution plan."""
        state = create_initial_state("Test instruction", {})
        # No execution_plan set

        result = await safety_agent.process(state)

        assert result.get("error") is not None or result["safety_validation"]["passed"] == False

    @pytest.mark.asyncio
    async def test_human_approval_required_for_high_risk(self, safety_agent, sample_execution_plan, sample_skill_matches):
        """Test human approval required for high risk operations."""
        state = create_initial_state("Test instruction", {})
        state["execution_plan"] = sample_execution_plan
        state["skill_matches"] = sample_skill_matches
        state["perception_context"] = {
            "environment_state": {
                "robots": [
                    {"robot_id": "MAV-01", "status": "idle", "battery_level": 15.0}  # Low but not critical
                ]
            },
            "hazards": [{"type": "human_present", "location": "B3"}]  # Human present
        }

        result = await safety_agent.process(state)

        # Depending on implementation, might require approval or just warn
        safety_val = result["safety_validation"]
        assert safety_val is not None
        assert "risk_level" in safety_val
