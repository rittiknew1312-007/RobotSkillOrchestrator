"""
Constraint Models
Defines safety, resource, and operational constraints
"""

from enum import Enum
from sqlalchemy import Column, String, JSON, DateTime, Integer, Numeric, Index
from neuraflow.db.base import Base
from datetime import datetime
import uuid


class ConstraintType(str, Enum):
    """Types of constraints"""
    SPATIAL = "spatial"               # Distance, location
    TEMPORAL = "temporal"             # Time, deadline
    RESOURCE = "resource"             # Battery, memory
    PERMISSION = "permission"         # RBAC, approvals
    MECHANICAL = "mechanical"         # Load, speed, torque
    SAFETY = "safety"                 # Human presence, collision
    ENVIRONMENTAL = "environmental"   # Aisle blockage, conditions


class ConstraintSeverity(str, Enum):
    """Constraint enforcement levels"""
    CRITICAL = "critical"             # Task cannot proceed
    HIGH = "high"                     # Task paused until resolved
    MEDIUM = "medium"                 # Log warning, proceed carefully
    LOW = "low"                       # Informational only


class Constraint(Base):
    """
    Generic constraint definition
    Enforced at planning and execution time
    """
    __tablename__ = "constraints"

    constraint_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Classification
    constraint_type = Column(String(100), index=True)
    name = Column(String(255))
    description = Column(String(1000))
    severity = Column(String(50))

    # Validation logic
    check_function = Column(String(255))
    parameters = Column(JSON)

    # Enforcement
    enforcement_mode = Column(String(50))  # "hard" (must fail) vs "soft" (warn)
    failure_action = Column(String(50))    # "abort", "pause", "retry", "escalate"

    # Scope
    applies_to = Column(JSON, default=[])  # Skill IDs or ["all"]
    applies_at = Column(String(50))        # "precondition", "during_execution", "postcondition"

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_constraint_type', 'constraint_type'),
        Index('idx_constraint_severity', 'severity'),
    )

    def __repr__(self):
        return f"<Constraint(id={self.constraint_id}, type={self.constraint_type}, name={self.name})>"


class SpatialConstraint(Base):
    """Spatial relationship constraints"""
    __tablename__ = "spatial_constraints"

    constraint_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Distance requirements
    min_distance_mm = Column(Numeric(10, 2), nullable=True)
    max_distance_mm = Column(Numeric(10, 2), nullable=True)

    # Reference frame
    reference_frame = Column(String(50))  # "robot", "facility", "absolute"
    dynamic = Column(String(255), nullable=True)  # Does reference point move?

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<SpatialConstraint(id={self.constraint_id}, min_dist={self.min_distance_mm}mm)>"


class TemporalConstraint(Base):
    """Time-based constraints"""
    __tablename__ = "temporal_constraints"

    constraint_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    deadline_seconds = Column(Integer, nullable=True)
    min_duration_seconds = Column(Integer, nullable=True)
    max_duration_seconds = Column(Integer, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<TemporalConstraint(id={self.constraint_id}, deadline={self.deadline_seconds}s)>"


class ResourceConstraint(Base):
    """Resource availability constraints"""
    __tablename__ = "resource_constraints"

    constraint_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    resource_type = Column(String(100))  # "battery", "gripper", "memory"
    min_available = Column(Numeric(10, 2))
    unit = Column(String(50))  # "percent", "joules", "count"

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<ResourceConstraint(id={self.constraint_id}, type={self.resource_type}, min={self.min_available}{self.unit})>"


class PermissionConstraint(Base):
    """Authorization constraints"""
    __tablename__ = "permission_constraints"

    constraint_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    required_roles = Column(JSON, default=[])  # ["operator", "supervisor"]
    requires_approval = Column(String(255))
    approval_timeout_seconds = Column(Integer)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<PermissionConstraint(id={self.constraint_id}, roles={self.required_roles})>"


class MechanicalConstraint(Base):
    """Robot mechanical limits"""
    __tablename__ = "mechanical_constraints"

    constraint_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    max_payload_kg = Column(Numeric(10, 2), nullable=True)
    max_speed_mps = Column(Numeric(10, 2), nullable=True)
    max_force_n = Column(Numeric(10, 2), nullable=True)
    max_torque_nm = Column(Numeric(10, 2), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<MechanicalConstraint(id={self.constraint_id}, max_payload={self.max_payload_kg}kg)>"


class SafetyConstraint(Base):
    """Safety-critical constraints"""
    __tablename__ = "safety_constraints"

    constraint_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Human safety (ISO/TS 15066)
    min_human_distance_mm = Column(Numeric(10, 2), nullable=True)
    iso_compliance = Column(JSON, default=[])

    # Collision detection
    max_allowed_collisions = Column(Integer, default=0)

    # Failure modes
    fail_safe_mode = Column(String(50))  # "stop", "slow", "manual_control"

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<SafetyConstraint(id={self.constraint_id}, min_human_dist={self.min_human_distance_mm}mm)>"
