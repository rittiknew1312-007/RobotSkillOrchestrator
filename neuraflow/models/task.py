"""
Task and Execution Models
Tracks task state, execution plans, and step-by-step progress
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from sqlalchemy import Column, String, JSON, DateTime, Integer, Boolean, Index
from sqlalchemy.dialects.postgresql import JSONB
from neuraflow.db.base import Base


class TaskStatus(str, Enum):
    """Task lifecycle states"""
    PENDING = "pending"
    PLANNING = "planning"
    READY = "ready"
    EXECUTING = "executing"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskStateModel(Base):
    """
    Central task state
    Shared across all agents via this single source of truth
    """
    __tablename__ = "task_states"

    # Identification
    task_id = Column(String(255), primary_key=True)
    operator_id = Column(String(255), index=True)

    # User input
    user_instruction = Column(String(2000))
    context_input = Column(JSONB)

    # Processing pipeline
    parsed_intent = Column(JSONB)
    execution_plan = Column(JSONB)
    safety_validation = Column(JSONB)

    # Execution state
    status = Column(String(50), index=True, default=TaskStatus.PENDING.value)
    current_step_index = Column(Integer, default=0)
    steps = Column(JSONB, default=[])

    # Dynamic context
    current_context = Column(JSONB)

    # Feedback and trace
    feedback_messages = Column(JSONB, default=[])
    execution_trace = Column(JSONB)

    # Lifecycle timestamps
    created_at = Column(DateTime, index=True, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Optimistic locking (concurrency control)
    version = Column(Integer, default=1)

    __table_args__ = (
        Index('idx_task_status_operator', 'status', 'operator_id'),
        Index('idx_task_created', 'created_at'),
        Index('idx_task_updated', 'updated_at'),
    )

    def __repr__(self):
        return f"<TaskState(id={self.task_id}, status={self.status}, operator={self.operator_id})>"


class ExecutionPlan(Base):
    """
    Execution plan decomposition
    High-level task broken into executable steps
    """
    __tablename__ = "execution_plans"

    plan_id = Column(String(255), primary_key=True)
    task_id = Column(String(255), index=True)

    # Plan metadata
    steps = Column(JSONB, nullable=False)
    dependencies = Column(JSONB)  # DAG of step dependencies
    estimated_duration_seconds = Column(Integer)
    estimated_energy_joules = Column(Integer)

    # Safety & constraints
    constraints = Column(JSONB)
    safety_checks_required = Column(JSONB, default=[])

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_plan_task', 'task_id'),
    )

    def __repr__(self):
        return f"<ExecutionPlan(id={self.plan_id}, task={self.task_id})>"


class ExecutionStep(Base):
    """
    Individual step in execution plan
    Corresponds to one skill invocation
    """
    __tablename__ = "execution_steps"

    step_id = Column(String(255), primary_key=True)
    task_id = Column(String(255), index=True)
    step_index = Column(Integer)

    # Skill assignment
    skill_id = Column(String(255), index=True)
    robot_id = Column(String(100), nullable=True)
    inputs = Column(JSONB)

    # Agent and action tracking
    agent_name = Column(String(100), nullable=True)
    action_type = Column(String(100), nullable=True)

    # Status
    status = Column(String(50), default="pending")
    attempts = Column(Integer, default=0)
    max_retries = Column(Integer, default=2)

    # Timing
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    execution_duration_seconds = Column(Integer, nullable=True)

    # Results
    output = Column(JSONB, nullable=True)
    error_details = Column(JSONB, nullable=True)

    # Approvals
    approvals_needed = Column(JSONB, default=[])
    approvals_received = Column(JSONB, default=[])

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_step_task', 'task_id'),
        Index('idx_step_status', 'status'),
    )

    def __init__(self, **kwargs):
        """
        Custom constructor to handle all parameters including agent_name, action_type, and parameters
        """
        # Map 'parameters' to 'inputs' if provided
        if 'parameters' in kwargs:
            kwargs['inputs'] = kwargs.pop('parameters')
        super().__init__(**kwargs)

    def __repr__(self):
        return f"<ExecutionStep(id={self.step_id}, skill={self.skill_id}, action={self.action_type}, agent={self.agent_name}, status={self.status})>"
