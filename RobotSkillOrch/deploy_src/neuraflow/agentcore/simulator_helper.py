"""
Helper module for MCP servers to get robot simulators.

Provides lazy initialization and caching of RobotSimulator instances.
"""

import os
import logging
from typing import Dict
from neuraflow.simulator.robot_simulator import RobotSimulator, SimulationMode

logger = logging.getLogger(__name__)

# Global cache of robot simulators
_simulator_cache: Dict[str, RobotSimulator] = {}


def get_simulator(robot_id: str) -> RobotSimulator:
    """
    Get or create simulator for a robot.

    Args:
        robot_id: Robot identifier (e.g., "MAV-01", "MAiRA-01", "4NE1-01")

    Returns:
        RobotSimulator instance for the robot
    """
    if robot_id not in _simulator_cache:
        # Infer robot type from ID prefix
        if robot_id.startswith("MAV"):
            robot_type = "mobile_robot"
        elif robot_id.startswith("MAiRA"):
            robot_type = "industrial_robot_arm"
        elif robot_id.startswith("4NE1"):
            robot_type = "mobile_manipulator"
        else:
            robot_type = "mobile_robot"  # Default

        # Get simulation mode from environment
        mode_str = os.getenv("ROBOT_SIMULATOR_MODE", "REALISTIC")
        mode = SimulationMode[mode_str]

        # Create and cache simulator
        _simulator_cache[robot_id] = RobotSimulator(
            robot_id=robot_id,
            robot_type=robot_type,
            mode=mode
        )
        logger.info(f"Created simulator for {robot_id} ({robot_type}, mode={mode.value})")

    return _simulator_cache[robot_id]


def clear_simulator_cache():
    """Clear all cached simulators (for testing)."""
    global _simulator_cache
    _simulator_cache.clear()
    logger.info("Cleared simulator cache")
