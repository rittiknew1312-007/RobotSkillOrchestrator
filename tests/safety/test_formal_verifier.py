"""
Tests for formal safety verification module.
"""

import pytest
from neuraflow.safety.formal_verifier import FormalSafetyVerifier


def test_collision_free_trajectory():
    """Test verification of collision-free trajectory"""
    trajectory = [
        {"x": 0.0, "y": 0.0, "timestamp": 0},
        {"x": 1.0, "y": 0.0, "timestamp": 1},
        {"x": 2.0, "y": 0.0, "timestamp": 2},
    ]

    obstacles = [
        {"x": 0.0, "y": 5.0, "radius": 0.5, "type": "pillar"},  # Far away
        {"x": 10.0, "y": 10.0, "radius": 1.0, "type": "wall"},   # Far away
    ]

    other_robots = []

    verifier = FormalSafetyVerifier()
    result = verifier.verify_trajectory_collision_free(
        trajectory=trajectory,
        obstacles=obstacles,
        other_robots=other_robots,
        safety_margin_meters=0.5
    )

    assert result["collision_free"] is True
    assert len(result["violations"]) == 0
    assert result["num_constraints"] == 6  # 3 waypoints × 2 obstacles


def test_trajectory_with_obstacle_collision():
    """Test detection of obstacle collision"""
    trajectory = [
        {"x": 0.0, "y": 0.0, "timestamp": 0},
        {"x": 1.0, "y": 0.0, "timestamp": 1},  # Passes through obstacle
        {"x": 2.0, "y": 0.0, "timestamp": 2},
    ]

    obstacles = [
        {"x": 1.0, "y": 0.0, "radius": 0.3, "type": "pillar"},  # Right on path
    ]

    other_robots = []

    verifier = FormalSafetyVerifier()
    result = verifier.verify_trajectory_collision_free(
        trajectory=trajectory,
        obstacles=obstacles,
        other_robots=other_robots,
        safety_margin_meters=0.5
    )

    assert result["collision_free"] is False
    assert len(result["violations"]) >= 1

    # Check violation details
    violation = result["violations"][0]
    assert violation["type"] == "obstacle_collision"
    assert violation["waypoint_index"] == 1


def test_trajectory_with_robot_collision():
    """Test detection of robot-robot collision"""
    trajectory = [
        {"x": 0.0, "y": 0.0, "timestamp": 0},
        {"x": 1.0, "y": 0.0, "timestamp": 1},
    ]

    obstacles = []

    other_robots = [
        {
            "robot_id": "MAV-02",
            "x": 1.0,
            "y": 0.0,
            "z": 0.0,
            "radius": 0.3
        }
    ]

    verifier = FormalSafetyVerifier()
    result = verifier.verify_trajectory_collision_free(
        trajectory=trajectory,
        obstacles=obstacles,
        other_robots=other_robots,
        safety_margin_meters=0.5
    )

    assert result["collision_free"] is False
    assert len(result["violations"]) >= 1

    violation = result["violations"][0]
    assert violation["type"] == "robot_collision"
    assert violation["other_robot"] == "MAV-02"


def test_safety_margin_effect():
    """Test that safety margin affects collision detection"""
    trajectory = [
        {"x": 0.0, "y": 0.0, "timestamp": 0},
        {"x": 1.0, "y": 0.0, "timestamp": 1},
    ]

    obstacles = [
        {"x": 1.0, "y": 0.6, "radius": 0.2, "type": "pillar"},
    ]

    verifier = FormalSafetyVerifier()

    # With small margin - should be safe
    result_small = verifier.verify_trajectory_collision_free(
        trajectory=trajectory,
        obstacles=obstacles,
        other_robots=[],
        safety_margin_meters=0.3
    )
    assert result_small["collision_free"] is True

    # With large margin - should detect collision
    result_large = verifier.verify_trajectory_collision_free(
        trajectory=trajectory,
        obstacles=obstacles,
        other_robots=[],
        safety_margin_meters=0.5
    )
    assert result_large["collision_free"] is False


def test_preconditions_satisfied():
    """Test verification of satisfied preconditions"""
    robot_state = {
        "battery_percent": 80.0,
        "weight_held_kg": 2.0,
        "max_payload_kg": 10.0,
        "gripper_state": "open"
    }

    preconditions = {
        "min_battery_percent": 20.0,
        "max_weight_held_kg": 5.0,
        "gripper_state": "open"
    }

    verifier = FormalSafetyVerifier()
    result = verifier.verify_preconditions(
        skill_id="pick",
        robot_state=robot_state,
        preconditions=preconditions
    )

    assert result["verified"] is True
    assert len(result["unsatisfied"]) == 0
    assert result["proof"] is not None


def test_preconditions_battery_too_low():
    """Test detection of low battery precondition failure"""
    robot_state = {
        "battery_percent": 15.0,  # Too low
        "weight_held_kg": 2.0,
        "max_payload_kg": 10.0,
        "gripper_state": "open"
    }

    preconditions = {
        "min_battery_percent": 20.0,
        "max_weight_held_kg": 5.0,
        "gripper_state": "open"
    }

    verifier = FormalSafetyVerifier()
    result = verifier.verify_preconditions(
        skill_id="pick",
        robot_state=robot_state,
        preconditions=preconditions
    )

    assert result["verified"] is False
    assert len(result["unsatisfied"]) >= 1

    # Check that battery precondition is flagged
    battery_violation = [u for u in result["unsatisfied"] if u["precondition"] == "min_battery_percent"]
    assert len(battery_violation) == 1
    assert battery_violation[0]["actual"] == 15.0
    assert battery_violation[0]["required"] == 20.0


def test_preconditions_weight_too_high():
    """Test detection of overweight precondition failure"""
    robot_state = {
        "battery_percent": 80.0,
        "weight_held_kg": 12.0,  # Too heavy
        "max_payload_kg": 10.0,
        "gripper_state": "closed"
    }

    preconditions = {
        "min_battery_percent": 20.0,
        "max_weight_held_kg": 10.0,
        "gripper_state": "closed"
    }

    verifier = FormalSafetyVerifier()
    result = verifier.verify_preconditions(
        skill_id="place",
        robot_state=robot_state,
        preconditions=preconditions
    )

    assert result["verified"] is False

    # Check weight violation
    weight_violation = [u for u in result["unsatisfied"] if u["precondition"] == "max_weight_held_kg"]
    assert len(weight_violation) == 1
    assert weight_violation[0]["actual"] == 12.0


def test_preconditions_gripper_wrong_state():
    """Test detection of gripper state mismatch"""
    robot_state = {
        "battery_percent": 80.0,
        "weight_held_kg": 0.0,
        "max_payload_kg": 10.0,
        "gripper_state": "closed"  # Wrong state
    }

    preconditions = {
        "min_battery_percent": 20.0,
        "gripper_state": "open"  # Requires open
    }

    verifier = FormalSafetyVerifier()
    result = verifier.verify_preconditions(
        skill_id="pick",
        robot_state=robot_state,
        preconditions=preconditions
    )

    assert result["verified"] is False

    # Check gripper violation
    gripper_violation = [u for u in result["unsatisfied"] if u["precondition"] == "gripper_state"]
    assert len(gripper_violation) == 1
    assert gripper_violation[0]["actual"] == "closed"
    assert gripper_violation[0]["required"] == "open"


def test_multiple_precondition_failures():
    """Test detection of multiple precondition failures"""
    robot_state = {
        "battery_percent": 10.0,  # Too low
        "weight_held_kg": 15.0,   # Too high
        "max_payload_kg": 10.0,
        "gripper_state": "closed"  # Wrong state
    }

    preconditions = {
        "min_battery_percent": 20.0,
        "max_weight_held_kg": 10.0,
        "gripper_state": "open"
    }

    verifier = FormalSafetyVerifier()
    result = verifier.verify_preconditions(
        skill_id="pick",
        robot_state=robot_state,
        preconditions=preconditions
    )

    assert result["verified"] is False
    assert len(result["unsatisfied"]) == 3  # All 3 should fail


def test_empty_trajectory():
    """Test handling of empty trajectory"""
    trajectory = []
    obstacles = [{"x": 1.0, "y": 1.0, "radius": 0.5, "type": "pillar"}]

    verifier = FormalSafetyVerifier()
    result = verifier.verify_trajectory_collision_free(
        trajectory=trajectory,
        obstacles=obstacles,
        other_robots=[],
        safety_margin_meters=0.5
    )

    # Empty trajectory should be collision-free (no points to check)
    assert result["collision_free"] is True
    assert len(result["violations"]) == 0


def test_no_obstacles():
    """Test trajectory verification with no obstacles"""
    trajectory = [
        {"x": 0.0, "y": 0.0, "timestamp": 0},
        {"x": 10.0, "y": 10.0, "timestamp": 1},
    ]

    verifier = FormalSafetyVerifier()
    result = verifier.verify_trajectory_collision_free(
        trajectory=trajectory,
        obstacles=[],
        other_robots=[],
        safety_margin_meters=0.5
    )

    assert result["collision_free"] is True
    assert result["num_constraints"] == 0  # No obstacles to check


def test_verifier_statistics():
    """Test that verifier provides statistics"""
    verifier = FormalSafetyVerifier(timeout_ms=3000)

    stats = verifier.get_statistics()
    assert "timeout_ms" in stats
    assert stats["timeout_ms"] == 3000
