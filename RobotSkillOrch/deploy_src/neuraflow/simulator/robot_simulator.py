"""
Robot Simulator for Testing and Development
Simulates robot behavior without physical hardware
"""

import random
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from enum import Enum
import asyncio
import json

logger = logging.getLogger(__name__)


class SimulationMode(str, Enum):
    """Simulation modes"""
    IDEAL = "ideal"              # Perfect execution
    REALISTIC = "realistic"      # Normal failures
    CHAOS = "chaos"              # High failure rate


class RobotSimulator:
    """Simulates robot execution for skill testing"""

    def __init__(self, robot_id: str, robot_type: str, mode: SimulationMode = SimulationMode.REALISTIC):
        self.robot_id = robot_id
        self.robot_type = robot_type
        self.mode = mode
        self.battery = 85.0
        self.is_busy = False
        self.current_task = None
        self.telemetry_history = []

    async def execute_skill(
        self,
        skill_id: str,
        inputs: Dict[str, Any],
        estimated_duration: int = 5
    ) -> Dict[str, Any]:
        """Simulate skill execution"""
        logger.info(f"[{self.robot_id}] Starting skill execution: {skill_id}")

        if self.is_busy:
            return {"success": False, "error": "Robot is busy"}

        self.is_busy = True
        start_time = datetime.now()

        try:
            # Simulate execution with random duration variance
            actual_duration = estimated_duration + random.uniform(-1, 2)

            # Check for failure based on mode
            failure_prob = self._get_failure_probability(skill_id)

            if random.random() < failure_prob:
                # Simulate failure
                await asyncio.sleep(actual_duration * 0.3)  # Fail after 30% of time
                error = self._get_random_error(skill_id)
                return {
                    "success": False,
                    "error": error,
                    "duration": actual_duration * 0.3,
                    "recovery_possible": True
                }

            # Simulate successful execution
            await asyncio.sleep(actual_duration)

            # Update battery
            battery_drain = self._calculate_battery_drain(skill_id, actual_duration)
            self.battery = max(0, self.battery - battery_drain)

            # Generate telemetry
            telemetry = self._generate_telemetry(skill_id, actual_duration)
            self.telemetry_history.append(telemetry)

            return {
                "success": True,
                "robot_id": self.robot_id,
                "skill_id": skill_id,
                "duration": actual_duration,
                "battery_after": self.battery,
                "confidence": 0.95 if self.battery > 30 else 0.75,
                "telemetry": telemetry,
                "output": self._generate_skill_output(skill_id, inputs)
            }

        finally:
            self.is_busy = False
            logger.info(f"[{self.robot_id}] Skill execution completed: {skill_id}")

    def _get_failure_probability(self, skill_id: str) -> float:
        """Get failure probability based on mode and skill"""
        base_failure = 0.05  # 5% base failure

        if self.mode == SimulationMode.IDEAL:
            return 0.0
        elif self.mode == SimulationMode.REALISTIC:
            return base_failure
        elif self.mode == SimulationMode.CHAOS:
            return base_failure * 3

        return base_failure

    def _get_random_error(self, skill_id: str) -> str:
        """Generate random error for failed execution"""
        errors = {
            "skill/pick_object": [
                "Grasp failed - object slipped",
                "Vision error - object not visible",
                "Collision detected - aborted",
                "Gripper malfunction",
                "Target location unreachable"
            ],
            "skill/navigate": [
                "Path blocked - no alternative route",
                "GPS error - position unknown",
                "Obstacle detected - cannot proceed",
                "Localization failure",
                "Motor failure"
            ],
            "skill/inspect_quality": [
                "Camera error - cannot focus",
                "Lighting insufficient",
                "Pattern not recognized",
                "Timeout - inspection too long",
                "Defect classification failed"
            ]
        }

        skill_errors = errors.get(skill_id, ["Unknown error"])
        return random.choice(skill_errors)

    def _calculate_battery_drain(self, skill_id: str, duration: float) -> float:
        """Calculate battery drain for skill execution"""
        # Base drain per second
        drain_rates = {
            "skill/navigate": 0.05,    # 5% per 100 seconds
            "skill/pick_object": 0.02, # 2% per 100 seconds
            "skill/place_object": 0.01,
            "skill/detect_objects": 0.015,
            "skill/inspect_quality": 0.025
        }

        rate = drain_rates.get(skill_id, 0.02)
        return (duration / 100.0) * rate

    def _generate_telemetry(self, skill_id: str, duration: float) -> Dict[str, Any]:
        """Generate telemetry data for execution"""
        return {
            "timestamp": datetime.now().isoformat(),
            "robot_id": self.robot_id,
            "skill_id": skill_id,
            "battery_percent": self.battery,
            "joint_positions": [random.uniform(-180, 180) for _ in range(6)],
            "joint_velocities": [random.uniform(-2, 2) for _ in range(6)],
            "end_effector_force": {
                "x": random.uniform(-10, 10),
                "y": random.uniform(-10, 10),
                "z": random.uniform(0, 50)
            },
            "temperature_celsius": 45.0 + random.uniform(-2, 5),
            "collision_count": random.randint(0, 2) if random.random() < 0.1 else 0,
            "warnings": []
        }

    def _generate_skill_output(self, skill_id: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Generate output from skill execution"""
        outputs = {
            "skill/pick_object": {
                "success": True,
                "object_id": inputs.get("target_object_id", "obj-001"),
                "grasp_confidence": random.uniform(0.8, 1.0),
                "grasp_force_percent": random.uniform(70, 100)
            },
            "skill/place_object": {
                "success": True,
                "placement_accuracy_mm": random.uniform(5, 25),
                "placement_time_seconds": random.uniform(2, 5)
            },
            "skill/navigate": {
                "success": True,
                "distance_traveled": random.uniform(10, 50),
                "duration_seconds": random.uniform(5, 30),
                "path_efficiency": random.uniform(0.85, 1.0)
            },
            "skill/detect_objects": {
                "detected_objects": [
                    {"id": "obj-001", "class": "box", "confidence": 0.95},
                    {"id": "obj-002", "class": "box", "confidence": 0.92}
                ],
                "detection_time_ms": random.uniform(100, 500),
                "confidence": 0.93
            },
            "skill/inspect_quality": {
                "pass": random.random() > 0.1,
                "confidence": random.uniform(0.75, 0.99),
                "defects": [] if random.random() > 0.2 else ["small_dent", "color_mismatch"]
            }
        }

        return outputs.get(skill_id, {"success": True})

    def get_status(self) -> Dict[str, Any]:
        """Get current robot status"""
        return {
            "robot_id": self.robot_id,
            "robot_type": self.robot_type,
            "battery_percent": self.battery,
            "is_busy": self.is_busy,
            "current_task": self.current_task,
            "status": "busy" if self.is_busy else "idle",
            "telemetry_count": len(self.telemetry_history)
        }

    def get_telemetry_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get telemetry history"""
        return self.telemetry_history[-limit:]

    async def charge(self, target_percent: float = 100.0) -> bool:
        """Simulate charging"""
        logger.info(f"[{self.robot_id}] Starting charge to {target_percent}%")

        self.is_busy = True
        start_battery = self.battery

        try:
            # Simulate charging (1% per second in simulation)
            while self.battery < target_percent:
                await asyncio.sleep(0.1)  # 0.1 second per 1% in real time
                self.battery = min(target_percent, self.battery + 1.0)

            logger.info(f"[{self.robot_id}] Charge complete: {start_battery}% -> {self.battery}%")
            return True

        finally:
            self.is_busy = False


class FleetSimulator:
    """Simulates a fleet of robots"""

    def __init__(self, robots: Dict[str, RobotSimulator]):
        self.robots = robots
        self.execution_history = []

    def get_robot(self, robot_id: str) -> Optional[RobotSimulator]:
        """Get robot by ID"""
        return self.robots.get(robot_id)

    def get_available_robots(self) -> List[str]:
        """Get list of available (not busy) robot IDs"""
        return [rid for rid, robot in self.robots.items() if not robot.is_busy]

    def get_fleet_status(self) -> Dict[str, Any]:
        """Get status of entire fleet"""
        return {
            "robot_count": len(self.robots),
            "available_count": len(self.get_available_robots()),
            "avg_battery": sum(r.battery for r in self.robots.values()) / len(self.robots),
            "robots": {rid: robot.get_status() for rid, robot in self.robots.items()}
        }

    async def execute_on_robot(
        self,
        robot_id: str,
        skill_id: str,
        inputs: Dict[str, Any],
        estimated_duration: int = 5
    ) -> Dict[str, Any]:
        """Execute skill on specific robot"""
        robot = self.get_robot(robot_id)
        if not robot:
            return {"success": False, "error": f"Robot {robot_id} not found"}

        result = await robot.execute_skill(skill_id, inputs, estimated_duration)
        self.execution_history.append(result)
        return result

    def get_execution_history(self, robot_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get execution history"""
        history = self.execution_history
        if robot_id:
            history = [h for h in history if h.get("robot_id") == robot_id]
        return history[-limit:]


# Helper function to create default fleet
def create_default_fleet(mode: SimulationMode = SimulationMode.REALISTIC) -> FleetSimulator:
    """Create default fleet with MAV and MAiRA robots"""
    robots = {
        "MAV-01": RobotSimulator("MAV-01", "mav", mode),
        "MAV-02": RobotSimulator("MAV-02", "mav", mode),
        "MAiRA-01": RobotSimulator("MAiRA-01", "maira", mode)
    }

    # Set initial battery levels
    robots["MAV-01"].battery = 85.0
    robots["MAV-02"].battery = 45.0
    robots["MAiRA-01"].battery = 92.0

    return FleetSimulator(robots)
