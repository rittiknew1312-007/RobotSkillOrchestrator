"""
Helper functions for common operations
Utility functions for task management, validation, and formatting
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from enum import Enum
import uuid

logger = logging.getLogger(__name__)


class StatusTransitions:
    """Valid task status transitions"""
    VALID_TRANSITIONS = {
        "pending": ["planning", "cancelled"],
        "planning": ["ready", "failed", "cancelled"],
        "ready": ["executing", "cancelled"],
        "executing": ["completed", "paused", "failed"],
        "paused": ["executing", "cancelled"],
        "completed": [],
        "failed": ["planning", "cancelled"],
        "cancelled": [],
    }

    @staticmethod
    def can_transition(from_status: str, to_status: str) -> bool:
        """Check if a status transition is valid"""
        if from_status not in StatusTransitions.VALID_TRANSITIONS:
            return False
        return to_status in StatusTransitions.VALID_TRANSITIONS[from_status]


class ConstraintChecker:
    """Validate constraints before execution"""

    @staticmethod
    def check_robot_battery(robot_battery_percent: float, min_required: float = 15.0) -> bool:
        """Check if robot has sufficient battery"""
        return robot_battery_percent >= min_required

    @staticmethod
    def check_human_distance(distance_mm: float, min_distance_mm: float = 2000) -> bool:
        """Check if human is at safe distance"""
        return distance_mm >= min_distance_mm

    @staticmethod
    def check_payload_weight(current_weight_kg: float, max_capacity_kg: float) -> bool:
        """Check if payload is within capacity"""
        return current_weight_kg <= max_capacity_kg

    @staticmethod
    def check_time_available(available_seconds: float, required_seconds: float) -> bool:
        """Check if sufficient time available"""
        return available_seconds >= required_seconds

    @staticmethod
    def check_aisle_blocked(blocked_aisles: List[str], required_aisles: List[str]) -> bool:
        """Check if required aisles are not blocked"""
        for aisle in required_aisles:
            if aisle in blocked_aisles:
                return False
        return True


class TaskHelper:
    """Helper functions for task management"""

    @staticmethod
    def generate_task_id() -> str:
        """Generate unique task ID"""
        return f"task-{uuid.uuid4().hex[:12]}"

    @staticmethod
    def generate_step_id() -> str:
        """Generate unique execution step ID"""
        return f"step-{uuid.uuid4().hex[:12]}"

    @staticmethod
    def generate_trace_id() -> str:
        """Generate unique execution trace ID"""
        return f"trace-{uuid.uuid4().hex[:12]}"

    @staticmethod
    def estimate_task_duration(steps: List[Dict]) -> int:
        """Estimate task duration from steps"""
        total_seconds = 0
        for step in steps:
            duration = step.get("estimated_duration_seconds", 0)
            total_seconds += duration
        return total_seconds

    @staticmethod
    def estimate_task_energy(steps: List[Dict]) -> int:
        """Estimate energy consumption from steps"""
        total_joules = 0
        for step in steps:
            energy = step.get("estimated_energy_joules", 0)
            total_joules += energy
        return total_joules

    @staticmethod
    def calculate_task_progress(completed_steps: int, total_steps: int) -> float:
        """Calculate task progress percentage"""
        if total_steps == 0:
            return 0.0
        return (completed_steps / total_steps) * 100.0


class RobotHelper:
    """Helper functions for robot management"""

    @staticmethod
    def generate_robot_id(robot_type: str, index: int) -> str:
        """Generate robot ID based on type"""
        type_codes = {
            "mav": "MAV",
            "maira": "MAiRA",
            "lara": "LARA",
        }
        code = type_codes.get(robot_type.lower(), "ROBOT")
        return f"{code}-{index:02d}"

    @staticmethod
    def is_robot_available(robot_status: str) -> bool:
        """Check if robot is available for tasks"""
        available_statuses = ["idle", "ready"]
        return robot_status.lower() in available_statuses

    @staticmethod
    def should_charge_robot(battery_percent: float, threshold: float = 30.0) -> bool:
        """Determine if robot should be charged"""
        return battery_percent < threshold

    @staticmethod
    def estimate_charge_time(battery_percent: float, charge_rate_percent_per_minute: float = 2.0) -> int:
        """Estimate time to full charge"""
        percent_needed = 100.0 - battery_percent
        minutes = percent_needed / charge_rate_percent_per_minute
        return int(minutes * 60)  # Return seconds

    @staticmethod
    def calculate_robot_health_score(
        battery_percent: float,
        error_count: int,
        warning_count: int,
        runtime_hours: int
    ) -> float:
        """Calculate overall robot health score (0-100)"""
        battery_score = battery_percent  # 0-100
        error_penalty = max(0, 20 - error_count)  # -20 per error
        warning_penalty = max(0, 10 - (warning_count * 2))  # -2 per warning
        age_penalty = max(0, 10 - (runtime_hours / 100))  # -10 for 1000+ hours

        total = battery_score + error_penalty + warning_penalty + age_penalty
        return max(0, min(100, total))


class ValidationHelper:
    """Input and data validation"""

    @staticmethod
    def validate_task_instruction(instruction: str, min_length: int = 10, max_length: int = 2000) -> tuple[bool, Optional[str]]:
        """Validate task instruction"""
        if not instruction:
            return False, "Task instruction cannot be empty"
        if len(instruction) < min_length:
            return False, f"Task instruction too short (min {min_length} characters)"
        if len(instruction) > max_length:
            return False, f"Task instruction too long (max {max_length} characters)"
        return True, None

    @staticmethod
    def validate_skill_input(input_data: Dict[str, Any], required_fields: List[str]) -> tuple[bool, Optional[str]]:
        """Validate skill input against required fields"""
        for field in required_fields:
            if field not in input_data:
                return False, f"Missing required field: {field}"
        return True, None

    @staticmethod
    def validate_json_schema(data: Dict, schema: Dict) -> tuple[bool, Optional[str]]:
        """Basic JSON schema validation"""
        try:
            required = schema.get("required", [])
            for field in required:
                if field not in data:
                    return False, f"Missing required field: {field}"
            return True, None
        except Exception as e:
            return False, f"Validation error: {str(e)}"


class FormatHelper:
    """Formatting and conversion utilities"""

    @staticmethod
    def format_duration(seconds: int) -> str:
        """Format duration in human-readable format"""
        if seconds < 60:
            return f"{seconds}s"
        elif seconds < 3600:
            minutes = seconds // 60
            secs = seconds % 60
            return f"{minutes}m{secs}s"
        else:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{hours}h{minutes}m"

    @staticmethod
    def format_confidence(confidence: float) -> str:
        """Format confidence as percentage with emoji"""
        if confidence >= 0.9:
            emoji = "🟢"  # Green
        elif confidence >= 0.7:
            emoji = "🟡"  # Yellow
        elif confidence >= 0.5:
            emoji = "🟠"  # Orange
        else:
            emoji = "🔴"  # Red
        return f"{emoji} {confidence*100:.1f}%"

    @staticmethod
    def format_timestamp(dt: datetime, include_time: bool = True) -> str:
        """Format datetime for display"""
        if include_time:
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        else:
            return dt.strftime("%Y-%m-%d")

    @staticmethod
    def truncate_string(text: str, max_length: int = 100) -> str:
        """Truncate string with ellipsis"""
        if len(text) <= max_length:
            return text
        return text[:max_length-3] + "..."

    @staticmethod
    def dict_to_pretty_json(data: Dict, indent: int = 2) -> str:
        """Convert dict to pretty JSON"""
        return json.dumps(data, indent=indent, default=str)


class LoggingHelper:
    """Structured logging utilities"""

    @staticmethod
    def log_task_event(task_id: str, event: str, details: Optional[Dict] = None) -> None:
        """Log task event with context"""
        message = f"[TASK:{task_id}] {event}"
        if details:
            message += f" | {details}"
        logger.info(message)

    @staticmethod
    def log_robot_event(robot_id: str, event: str, details: Optional[Dict] = None) -> None:
        """Log robot event with context"""
        message = f"[ROBOT:{robot_id}] {event}"
        if details:
            message += f" | {details}"
        logger.info(message)

    @staticmethod
    def log_skill_execution(skill_id: str, robot_id: str, status: str, duration_seconds: Optional[int] = None) -> None:
        """Log skill execution"""
        message = f"[SKILL:{skill_id}] {status} on {robot_id}"
        if duration_seconds:
            duration_str = FormatHelper.format_duration(duration_seconds)
            message += f" (duration: {duration_str})"
        logger.info(message)

    @staticmethod
    def log_constraint_violation(constraint_name: str, severity: str, reason: str) -> None:
        """Log constraint violation"""
        message = f"[CONSTRAINT-VIOLATION:{severity}] {constraint_name}: {reason}"
        if severity.upper() == "CRITICAL":
            logger.error(message)
        elif severity.upper() == "HIGH":
            logger.warning(message)
        else:
            logger.info(message)
