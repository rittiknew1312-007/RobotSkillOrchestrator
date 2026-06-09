"""
Robot and Fleet Management Models
Tracks robot types, instances, state, and telemetry
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from sqlalchemy import Column, String, JSON, DateTime, Boolean, Integer, Index, Numeric, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, UUID
from neuraflow.db.base import Base
import uuid


class RobotTypeEnum(str, Enum):
    """Types of robots in the warehouse"""
    MAV = "mav"                          # Mobile Autonomous Vehicle
    MAIRA = "maira"                      # MAiRA collaborative arm
    LARA = "lara"                        # Large articulated robot arm
    MOBILE_MANIPULATOR = "mobile_manipulator"  # Mobile base with arm
    AGV = "agv"                          # Automated Guided Vehicle


class RobotStatus(str, Enum):
    """Robot operational status"""
    IDLE = "idle"
    ACTIVE = "active"
    PAUSED = "paused"
    CHARGING = "charging"
    MAINTENANCE = "maintenance"
    OFFLINE = "offline"
    ERROR = "error"


class RobotTypeModel(Base):
    """
    Robot type specifications
    Defines capabilities, constraints, and hardware specs for robot models
    """
    __tablename__ = "robot_types"

    robot_type = Column(String(100), primary_key=True)

    # Hardware specs
    max_payload_kg = Column(Numeric(10, 2))
    max_speed_mps = Column(Numeric(10, 2))
    max_force_n = Column(Numeric(10, 2), nullable=True)
    max_torque_nm = Column(Numeric(10, 2), nullable=True)

    # Dimensions
    height_mm = Column(Integer, nullable=True)
    width_mm = Column(Integer, nullable=True)
    length_mm = Column(Integer, nullable=True)
    weight_kg = Column(Numeric(10, 2), nullable=True)

    # Battery & power
    battery_capacity_kwh = Column(Numeric(5, 2), nullable=True)
    charger_type = Column(String(100), nullable=True)

    # Gripper capabilities
    gripper_types = Column(JSON, default=[])  # [parallel_jaw, suction, magnetic]
    dexterous = Column(Boolean, default=False)

    # Skills this robot type can perform
    compatible_skills = Column(JSON, default=[])

    # Compliance & safety
    iso_compliance = Column(JSON, default=[])  # [ISO/TS 15066, ...]
    fail_safe_modes = Column(JSON, default=[])  # [stop, slow, manual_control]

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index('idx_robot_type_name', 'robot_type'),
    )

    def __repr__(self):
        return f"<RobotType(type={self.robot_type}, payload={self.max_payload_kg}kg)>"


class Robot(Base):
    """
    Individual robot instance
    Tracks specific robot state, location, battery, assignments
    """
    __tablename__ = "robots"

    robot_id = Column(String(100), primary_key=True)
    robot_type = Column(String(100), ForeignKey("robot_types.robot_type"), index=True)

    # Identification & ownership
    name = Column(String(255))
    facility_id = Column(String(100), nullable=True)

    # Current state
    status = Column(String(50), index=True, default=RobotStatus.IDLE.value)
    location = Column(JSONB, nullable=True)  # {x, y, z} coordinates or location_id
    orientation = Column(JSONB, nullable=True)  # Quaternion or euler angles

    # Resource state
    battery_percent = Column(Numeric(5, 2), nullable=True)
    battery_health_percent = Column(Numeric(5, 2), nullable=True)

    # Current assignment
    assigned_task_id = Column(String(255), nullable=True, index=True)
    current_skill = Column(String(255), nullable=True)

    # Active gripper
    active_gripper = Column(String(50), nullable=True)
    gripper_force_percent = Column(Numeric(5, 2), nullable=True)

    # Hardware state
    joint_positions = Column(JSON, nullable=True)  # Array of joint angles
    tool_info = Column(JSON, nullable=True)  # Attached tools/grippers

    # Network & communication
    ip_address = Column(String(50), nullable=True)
    last_heartbeat = Column(DateTime, nullable=True)
    is_connected = Column(Boolean, default=True)

    # Maintenance & diagnostics
    total_runtime_hours = Column(Integer, default=0)
    last_maintenance_at = Column(DateTime, nullable=True)
    maintenance_due_at = Column(DateTime, nullable=True)
    diagnostics = Column(JSON, nullable=True)  # {warnings, errors, checks}

    # Telemetry streaming
    telemetry_enabled = Column(Boolean, default=True)
    telemetry_topic = Column(String(255), nullable=True)  # MQTT or similar

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    states = relationship("RobotState", back_populates="robot", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_robot_status_type', 'status', 'robot_type'),
        Index('idx_robot_task', 'assigned_task_id'),
        Index('idx_robot_facility', 'facility_id'),
        Index('idx_robot_heartbeat', 'last_heartbeat'),
    )

    def __repr__(self):
        return f"<Robot(id={self.robot_id}, type={self.robot_type}, status={self.status}, battery={self.battery_percent}%)>"


class RobotState(Base):
    """
    Historical snapshots of robot state
    Used for diagnostics, telemetry analysis, and failure investigation
    """
    __tablename__ = "robot_states"

    state_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))
    robot_id = Column(String(100), ForeignKey("robots.robot_id"), index=True)
    trace_id = Column(String(255), nullable=True, index=True)  # Link to execution trace

    # Timeline
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    # State snapshot
    status = Column(String(50))
    location = Column(JSONB)
    battery_percent = Column(Numeric(5, 2))

    # Dynamics
    velocity = Column(JSON, nullable=True)  # {x, y, z, angular}
    acceleration = Column(JSON, nullable=True)
    joint_velocities = Column(JSON, nullable=True)
    joint_torques = Column(JSON, nullable=True)

    # Forces & interactions
    end_effector_force = Column(JSON, nullable=True)  # {fx, fy, fz}
    end_effector_torque = Column(JSON, nullable=True)

    # Sensor data
    temperature_celsius = Column(Numeric(5, 2), nullable=True)
    motor_currents = Column(JSON, nullable=True)  # Current draw per joint

    # Diagnostics
    error_codes = Column(JSON, default=[])
    warnings = Column(JSON, default=[])

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    robot = relationship("Robot", back_populates="states")

    __table_args__ = (
        Index('idx_state_robot_time', 'robot_id', 'timestamp'),
        Index('idx_state_trace', 'trace_id'),
    )

    def __repr__(self):
        return f"<RobotState(robot={self.robot_id}, status={self.status}, battery={self.battery_percent}%)>"


class RobotCapabilityStatus(Base):
    """
    Runtime capability availability for a robot
    Tracks which skills a robot can currently execute (changes dynamically)
    """
    __tablename__ = "robot_capability_status"

    robot_id = Column(String(100), ForeignKey("robots.robot_id"), primary_key=True)
    skill_id = Column(String(255), primary_key=True)

    # Availability
    is_available = Column(Boolean, default=True)
    reason_unavailable = Column(String(500), nullable=True)

    # Performance at runtime
    expected_duration_seconds = Column(Integer, nullable=True)
    estimated_success_rate = Column(Numeric(3, 2), nullable=True)  # 0-1

    # Last execution
    last_executed_at = Column(DateTime, nullable=True)
    last_execution_success = Column(Boolean, nullable=True)
    last_execution_error = Column(String(1000), nullable=True)

    # Confidence in capability
    confidence_percent = Column(Numeric(5, 2), default=100)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index('idx_capability_robot', 'robot_id'),
        Index('idx_capability_skill', 'skill_id'),
    )

    def __repr__(self):
        return f"<RobotCapabilityStatus(robot={self.robot_id}, skill={self.skill_id}, available={self.is_available})>"


# Sample robot types for seeding
SAMPLE_ROBOT_TYPES = [
    {
        "robot_type": "mav",
        "max_payload_kg": 5.0,
        "max_speed_mps": 2.0,
        "battery_capacity_kwh": 2.5,
        "charger_type": "dock_charging",
        "gripper_types": ["suction"],
        "iso_compliance": ["ISO/TS 15066"],
        "fail_safe_modes": ["stop"],
        "compatible_skills": ["skill/navigate", "skill/detect_objects", "skill/pick_object", "skill/place_object"],
    },
    {
        "robot_type": "maira",
        "max_payload_kg": 3.0,
        "max_speed_mps": 1.5,
        "max_force_n": 150.0,
        "max_torque_nm": 50.0,
        "gripper_types": ["parallel_jaw", "suction"],
        "dexterous": True,
        "iso_compliance": ["ISO/TS 15066", "ISO 13849-1"],
        "fail_safe_modes": ["slow", "stop", "manual_control"],
        "compatible_skills": ["skill/pick_object", "skill/place_object", "skill/inspect_quality", "skill/load_machine"],
    },
]

# Sample robot instances for seeding
SAMPLE_ROBOTS = [
    {
        "robot_id": "MAV-01",
        "robot_type": "mav",
        "name": "Mobile Autonomous Vehicle 01",
        "facility_id": "warehouse_a",
        "status": "idle",
        "battery_percent": 85.0,
        "is_connected": True,
    },
    {
        "robot_id": "MAV-02",
        "robot_type": "mav",
        "name": "Mobile Autonomous Vehicle 02",
        "facility_id": "warehouse_a",
        "status": "charging",
        "battery_percent": 45.0,
        "is_connected": True,
    },
    {
        "robot_id": "MAiRA-01",
        "robot_type": "maira",
        "name": "MAiRA Collaborative Arm 01",
        "facility_id": "warehouse_a",
        "status": "idle",
        "battery_percent": 92.0,
        "active_gripper": "parallel_jaw",
        "is_connected": True,
    },
]
