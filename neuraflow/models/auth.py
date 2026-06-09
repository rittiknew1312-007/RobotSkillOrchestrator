"""
Authentication & Authorization Models
RBAC (Role-Based Access Control) for operators, supervisors, and admins
"""

from datetime import datetime
from enum import Enum
from sqlalchemy import Column, String, JSON, DateTime, Boolean, Integer, Index, ForeignKey, Table
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from neuraflow.db.base import Base
import uuid


class UserRole(str, Enum):
    """User role classifications"""
    ADMIN = "admin"
    SUPERVISOR = "supervisor"
    OPERATOR = "operator"
    VIEWER = "viewer"


class User(Base):
    """
    User account and operator profile
    """
    __tablename__ = "users"

    user_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Identification
    username = Column(String(255), unique=True, index=True)
    email = Column(String(255), unique=True, index=True)
    full_name = Column(String(255))

    # Authentication (hash stored, never plaintext)
    password_hash = Column(String(255), nullable=True)  # bcrypt hash
    is_active = Column(Boolean, default=True, index=True)
    is_verified = Column(Boolean, default=False)

    # Profile
    role = Column(String(50), index=True, default=UserRole.OPERATOR.value)
    facility_id = Column(String(100), nullable=True, index=True)
    department = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)

    # Permissions & approvals
    can_approve_tasks = Column(Boolean, default=False)
    can_modify_safety_constraints = Column(Boolean, default=False)
    can_view_all_robots = Column(Boolean, default=False)
    robot_ids_assigned = Column(JSON, default=[])  # Specific robots this operator can command

    # Session & activity
    last_login_at = Column(DateTime, nullable=True)
    last_activity_at = Column(DateTime, nullable=True)
    login_count = Column(Integer, default=0)

    # Audit
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)

    # Relationships
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="approver", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_user_email', 'email'),
        Index('idx_user_role', 'role'),
        Index('idx_user_facility', 'facility_id'),
    )

    def __repr__(self):
        return f"<User(id={self.user_id}, username={self.username}, role={self.role})>"


class Session(Base):
    """
    User session tracking
    """
    __tablename__ = "sessions"

    session_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(255), ForeignKey("users.user_id"), index=True)

    # Tokens
    access_token = Column(String(1000), nullable=True)
    refresh_token = Column(String(1000), nullable=True)

    # Session info
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(500), nullable=True)
    device_info = Column(JSON, nullable=True)

    # Lifecycle
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)
    last_activity = Column(DateTime, default=datetime.utcnow)

    is_active = Column(Boolean, default=True)

    # Relationships
    user = relationship("User", back_populates="sessions")

    __table_args__ = (
        Index('idx_session_user', 'user_id'),
        Index('idx_session_token', 'access_token'),
    )

    def __repr__(self):
        return f"<Session(id={self.session_id}, user={self.user_id}, expires={self.expires_at})>"


class Permission(Base):
    """
    Fine-grained permissions for features
    """
    __tablename__ = "permissions"

    permission_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Permission identifier
    resource = Column(String(100), index=True)  # e.g., "robot", "task", "skill", "constraint"
    action = Column(String(100), index=True)    # e.g., "read", "write", "delete", "approve"

    # Description for admin UI
    description = Column(String(500))

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_permission_resource', 'resource'),
        Index('idx_permission_action', 'action'),
    )

    def __repr__(self):
        return f"<Permission(resource={self.resource}, action={self.action})>"


class Role(Base):
    """
    Role definition with associated permissions
    """
    __tablename__ = "roles"

    role_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Role name
    role_name = Column(String(100), unique=True, index=True)
    description = Column(String(500))

    # Permissions (stored as JSON list of permission_ids)
    permission_ids = Column(JSON, default=[])

    # Metadata
    is_system_role = Column(Boolean, default=False)  # Cannot be modified/deleted
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index('idx_role_name', 'role_name'),
    )

    def __repr__(self):
        return f"<Role(name={self.role_name}, permissions={len(self.permission_ids)})>"


class Approval(Base):
    """
    Task approval workflow
    Tracks human approvals for low-confidence operations
    """
    __tablename__ = "approvals"

    approval_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # What is being approved
    task_id = Column(String(255), index=True)
    step_id = Column(String(255), nullable=True, index=True)
    request_type = Column(String(50))  # "low_confidence", "safety_exception", "override"

    # Request details
    description = Column(String(1000))
    confidence_score = Column(Integer, nullable=True)  # 0-100
    requested_by = Column(String(255), nullable=True)  # operator_id

    # Approval details
    approver_id = Column(String(255), ForeignKey("users.user_id"), nullable=True, index=True)
    approved = Column(Boolean, nullable=True)  # null = pending, true = approved, false = rejected
    approval_reason = Column(String(500), nullable=True)

    # Timestamps
    requested_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)  # Approval request expires after X time
    responded_at = Column(DateTime, nullable=True)

    # Relationships
    approver = relationship("User", back_populates="approvals")

    __table_args__ = (
        Index('idx_approval_task', 'task_id'),
        Index('idx_approval_approver', 'approver_id'),
        Index('idx_approval_status', 'approved'),
    )

    def __repr__(self):
        return f"<Approval(id={self.approval_id}, task={self.task_id}, approved={self.approved})>"


class AuditLog(Base):
    """
    Audit trail for compliance and debugging
    Logs all significant actions: task creation, approvals, failures, safety violations
    """
    __tablename__ = "audit_logs"

    log_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Actor
    user_id = Column(String(255), ForeignKey("users.user_id"), nullable=True, index=True)

    # Event
    event_type = Column(String(100), index=True)  # "task_created", "task_approved", "skill_executed", "safety_violation"
    resource_type = Column(String(100), index=True)  # "task", "robot", "skill", "constraint"
    resource_id = Column(String(255), index=True)

    # Details
    action = Column(String(100))  # "create", "update", "delete", "execute", "approve"
    before_state = Column(JSONB, nullable=True)  # Previous state for updates
    after_state = Column(JSONB, nullable=True)   # New state for updates
    event_metadata = Column(JSONB, default={})  # Additional context

    # Status
    success = Column(Boolean, default=True)
    error_message = Column(String(1000), nullable=True)

    # Timestamp & context
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    ip_address = Column(String(50), nullable=True)
    session_id = Column(String(255), nullable=True)

    # Relationships
    user = relationship("User", back_populates="audit_logs")

    __table_args__ = (
        Index('idx_audit_user', 'user_id'),
        Index('idx_audit_event_type', 'event_type'),
        Index('idx_audit_resource', 'resource_type', 'resource_id'),
        Index('idx_audit_timestamp', 'timestamp'),
    )

    def __repr__(self):
        return f"<AuditLog(event={self.event_type}, resource={self.resource_id}, success={self.success})>"


# Sample permissions for seeding
SAMPLE_PERMISSIONS = [
    {"resource": "task", "action": "read", "description": "View task status and history"},
    {"resource": "task", "action": "create", "description": "Create new tasks"},
    {"resource": "task", "action": "approve", "description": "Approve pending tasks"},
    {"resource": "robot", "action": "read", "description": "View robot status"},
    {"resource": "robot", "action": "command", "description": "Command robot to execute skills"},
    {"resource": "skill", "action": "read", "description": "View available skills"},
    {"resource": "constraint", "action": "read", "description": "View safety constraints"},
    {"resource": "constraint", "action": "modify", "description": "Modify safety constraints"},
    {"resource": "user", "action": "read", "description": "View user information"},
    {"resource": "user", "action": "manage", "description": "Manage users and permissions"},
    {"resource": "audit", "action": "read", "description": "View audit logs"},
]

# Sample roles for seeding
SAMPLE_ROLES = [
    {
        "role_name": "admin",
        "description": "System administrator with full access",
        "is_system_role": True,
        "permission_ids": [
            "task:read", "task:create", "task:approve",
            "robot:read", "robot:command",
            "skill:read",
            "constraint:read", "constraint:modify",
            "user:read", "user:manage",
            "audit:read",
        ]
    },
    {
        "role_name": "supervisor",
        "description": "Warehouse supervisor - can approve tasks and manage constraints",
        "is_system_role": True,
        "permission_ids": [
            "task:read", "task:create", "task:approve",
            "robot:read", "robot:command",
            "skill:read",
            "constraint:read",
            "user:read",
            "audit:read",
        ]
    },
    {
        "role_name": "operator",
        "description": "Warehouse operator - can create and execute tasks",
        "is_system_role": True,
        "permission_ids": [
            "task:read", "task:create",
            "robot:read", "robot:command",
            "skill:read",
        ]
    },
    {
        "role_name": "viewer",
        "description": "Read-only access to task and robot status",
        "is_system_role": True,
        "permission_ids": [
            "task:read",
            "robot:read",
            "skill:read",
        ]
    },
]
