"""
Constraint-based planning using Google OR-Tools for optimal robot task allocation.

This module implements multi-objective optimization to minimize:
- Total execution time
- Energy consumption
- Risk score

Subject to constraints:
- Battery capacity
- Robot workload limits
- Skill compatibility
"""

from ortools.sat.python import cp_model
from typing import List, Dict, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class Task:
    """Represents a task to be executed by a robot"""
    task_id: str
    robot_types: List[str]  # Which robot types can execute this
    duration_seconds: float
    energy_kwh: float
    risk_score: float  # 0-1 (0=safe, 1=dangerous)
    priority: int  # 1-5 (5=highest)
    required_capabilities: List[str] = None

    def __post_init__(self):
        if self.required_capabilities is None:
            self.required_capabilities = []


@dataclass
class Robot:
    """Represents a robot available for task execution"""
    robot_id: str
    robot_type: str
    battery_percent: float
    current_location: str
    capabilities: List[str]
    max_battery_kwh: float = 50.0


class ConstraintBasedPlanner:
    """
    Multi-objective constraint programming solver for robot task allocation.

    Uses Google OR-Tools CP-SAT solver to find optimal task assignments
    that minimize time, energy, and risk while respecting all constraints.
    """

    def __init__(self):
        self.model = cp_model.CpModel()
        self.solver = cp_model.CpSolver()

    def plan_multi_robot_tasks(
        self,
        tasks: List[Task],
        robots: List[Robot],
        constraints: Optional[Dict] = None
    ) -> Dict:
        """
        Solve constraint satisfaction problem for optimal task allocation.

        Args:
            tasks: List of tasks to allocate
            robots: List of available robots
            constraints: Configuration dict with:
                - max_battery_kwh: Maximum battery capacity
                - max_workload_seconds: Maximum workload per robot
                - time_weight: Weight for time objective (default: 1.0)
                - energy_weight: Weight for energy objective (default: 0.5)
                - risk_weight: Weight for risk objective (default: 2.0)

        Returns:
            Dict with:
                - success: bool
                - plan: List of task assignments if successful
                - objective_value: Optimal value achieved
                - solve_time_seconds: Time taken to solve
                - reason: Error message if not successful
        """
        if constraints is None:
            constraints = {}

        # Set default constraint values
        max_battery_kwh = constraints.get("max_battery_kwh", 50.0)
        max_workload_seconds = constraints.get("max_workload_seconds", 3600)
        time_weight = constraints.get("time_weight", 1.0)
        energy_weight = constraints.get("energy_weight", 0.5)
        risk_weight = constraints.get("risk_weight", 2.0)

        # Create new model for this problem
        self.model = cp_model.CpModel()

        # Decision variables: task_i assigned to robot_j
        assignments = {}
        for i, task in enumerate(tasks):
            for j, robot in enumerate(robots):
                if self._is_compatible(task, robot):
                    var_name = f"assign_t{i}_r{j}"
                    assignments[(i, j)] = self.model.NewBoolVar(var_name)

        # Check if any tasks have no compatible robots
        for i, task in enumerate(tasks):
            compatible_robots = [j for j in range(len(robots)) if (i, j) in assignments]
            if not compatible_robots:
                return {
                    "success": False,
                    "reason": f"Task {task.task_id} has no compatible robots"
                }

        # Constraint 1: Each task assigned to exactly one robot
        for i, task in enumerate(tasks):
            compatible_vars = [assignments[(i, j)] for j in range(len(robots)) if (i, j) in assignments]
            self.model.Add(sum(compatible_vars) == 1)

        # Constraint 2: Battery sufficient for assigned tasks
        for j, robot in enumerate(robots):
            total_energy = sum(
                assignments.get((i, j), 0) * int(tasks[i].energy_kwh * 1000)  # Convert to Wh for integer math
                for i in range(len(tasks))
            )
            max_energy_wh = int((robot.battery_percent / 100) * robot.max_battery_kwh * 1000)
            self.model.Add(total_energy <= max_energy_wh)

        # Constraint 3: Robot workload balanced (max duration per robot)
        for j, robot in enumerate(robots):
            total_duration = sum(
                assignments.get((i, j), 0) * int(tasks[i].duration_seconds)
                for i in range(len(tasks))
            )
            self.model.Add(total_duration <= max_workload_seconds)

        # Objective: Minimize weighted sum of time, energy, and risk
        # Scale factors to make objectives comparable (all in seconds)
        total_time = sum(
            assignments.get((i, j), 0) * int(tasks[i].duration_seconds)
            for i in range(len(tasks))
            for j in range(len(robots))
            if (i, j) in assignments
        )

        total_energy_scaled = sum(
            assignments.get((i, j), 0) * int(tasks[i].energy_kwh * 1000)  # kWh → Wh for scaling
            for i in range(len(tasks))
            for j in range(len(robots))
            if (i, j) in assignments
        )

        total_risk_scaled = sum(
            assignments.get((i, j), 0) * int(tasks[i].risk_score * 1000)  # Scale 0-1 to 0-1000
            for i in range(len(tasks))
            for j in range(len(robots))
            if (i, j) in assignments
        )

        # Weighted objective
        objective = (
            int(time_weight * 100) * total_time +
            int(energy_weight * 100) * total_energy_scaled +
            int(risk_weight * 100) * total_risk_scaled
        )

        self.model.Minimize(objective)

        # Solve
        logger.info(f"Solving constraint problem with {len(tasks)} tasks and {len(robots)} robots")
        status = self.solver.Solve(self.model)

        if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
            # Extract solution
            plan = []
            for i, task in enumerate(tasks):
                for j, robot in enumerate(robots):
                    if (i, j) in assignments and self.solver.Value(assignments[(i, j)]):
                        plan.append({
                            "task_id": task.task_id,
                            "robot_id": robot.robot_id,
                            "robot_type": robot.robot_type,
                            "duration_seconds": task.duration_seconds,
                            "energy_kwh": task.energy_kwh,
                            "risk_score": task.risk_score,
                            "priority": task.priority
                        })

            objective_value = self.solver.ObjectiveValue() / 100  # Unscale

            logger.info(
                f"Optimal solution found: objective={objective_value:.2f}, "
                f"solve_time={self.solver.WallTime():.3f}s"
            )

            return {
                "success": True,
                "plan": plan,
                "objective_value": objective_value,
                "solve_time_seconds": self.solver.WallTime(),
                "status": "OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE"
            }
        else:
            status_names = {
                cp_model.INFEASIBLE: "INFEASIBLE",
                cp_model.MODEL_INVALID: "MODEL_INVALID",
                cp_model.UNKNOWN: "UNKNOWN"
            }
            return {
                "success": False,
                "reason": f"No feasible solution found: {status_names.get(status, 'UNKNOWN')}"
            }

    def _is_compatible(self, task: Task, robot: Robot) -> bool:
        """
        Check if robot can execute task.

        Compatibility requires:
        - Robot type matches one of task's acceptable types
        - Robot has all required capabilities
        """
        # Check robot type
        if robot.robot_type not in task.robot_types:
            return False

        # Check capabilities
        for required_cap in task.required_capabilities:
            if required_cap not in robot.capabilities:
                return False

        return True

    def get_statistics(self) -> Dict:
        """Get solver statistics from last solve"""
        return {
            "wall_time_seconds": self.solver.WallTime(),
            "user_time_seconds": self.solver.UserTime(),
            "num_branches": self.solver.NumBranches(),
            "num_conflicts": self.solver.NumConflicts(),
            "objective_value": self.solver.ObjectiveValue() if self.solver.ObjectiveValue() else None
        }
