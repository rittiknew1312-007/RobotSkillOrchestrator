"""
Execution Trace Models
Captures detailed execution history for learning and analytics
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import Column, String, JSON, DateTime, Integer, Boolean, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from neuraflow.db.base import Base
import uuid


class ExecutionTrace(Base):
    """
    Complete record of task execution
    Used for fleet learning, debugging, and analytics
    """
    __tablename__ = "execution_traces"

    # Identification
    trace_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(255), index=True)
    robot_id = Column(String(100), index=True)
    operator_id = Column(String(255))

    # Timeline
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)

    # Execution details (serialized)
    steps = Column(JSON, nullable=False)
    decisions = Column(JSON, nullable=False)
    failures = Column(JSON, default=[])
    replans = Column(JSON, default=[])

    # Telemetry
    robot_telemetry = Column(JSON)
    perception_data = Column(JSON)

    # Outcome
    success = Column(Boolean)
    optimization_opportunities = Column(JSON, default=[])

    # Metadata
    created_at = Column(DateTime, index=True, default=datetime.utcnow)

    # Relationships
    embeddings = relationship("TraceEmbedding", back_populates="trace", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_trace_task', 'task_id'),
        Index('idx_trace_robot', 'robot_id'),
        Index('idx_trace_success', 'success'),
        Index('idx_trace_created', 'created_at'),
    )

    def __repr__(self):
        return f"<ExecutionTrace(id={self.trace_id}, task={self.task_id}, success={self.success})>"


class TraceEmbedding(Base):
    """
    Vector embeddings for execution traces
    Enables semantic search for similar past executions
    """
    __tablename__ = "trace_embeddings"

    trace_id = Column(String(255), ForeignKey("execution_traces.trace_id"), primary_key=True)

    # Different embeddings for different retrieval strategies
    trace_vector = Column(Vector(384), nullable=False)
    context_vector = Column(Vector(384), nullable=False)
    skill_sequence_vector = Column(Vector(384), nullable=False)

    # Metadata
    embedding_model = Column(String(100))
    embedding_version = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    trace = relationship("ExecutionTrace", back_populates="embeddings")

    __table_args__ = (
        Index('idx_embedding_trace', 'trace_id'),
    )

    def __repr__(self):
        return f"<TraceEmbedding(trace_id={self.trace_id})>"


class FleetLearning(Base):
    """
    Aggregated learning signals from fleet-wide execution
    Patterns, improvements, and failure modes
    """
    __tablename__ = "fleet_learnings"

    learning_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Learning classification
    learning_type = Column(String(100), index=True)  # "failure_pattern", "optimization", "success_pattern"
    description = Column(String(1000))

    # Scope
    robot_type = Column(String(100), nullable=True, index=True)
    skill_id = Column(String(255), nullable=True, index=True)
    scenario_embedding = Column(Vector(384), nullable=True)

    # Evidence
    occurrence_count = Column(Integer, default=1)
    last_observed_at = Column(DateTime, default=datetime.utcnow)
    confidence = Column(Integer)  # 0-100 scale

    # Recommendation
    recommended_action = Column(String(1000))
    implementation_status = Column(String(50), default="pending")

    created_at = Column(DateTime, index=True, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index('idx_learning_type', 'learning_type'),
        Index('idx_learning_skill', 'skill_id'),
        Index('idx_learning_confidence', 'confidence'),
    )

    def __repr__(self):
        return f"<FleetLearning(type={self.learning_type}, skill={self.skill_id}, confidence={self.confidence})>"


class RobotTelemetry(Base):
    """
    Robot telemetry data during execution
    Used for analysis and debugging
    """
    __tablename__ = "robot_telemetry"

    telemetry_id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))
    trace_id = Column(String(255), index=True)
    robot_id = Column(String(100), index=True)

    # Timeline
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)

    # Telemetry samples (could be compressed in real implementation)
    battery_samples = Column(JSON)  # [(timestamp, percent), ...]
    joint_samples = Column(JSON)    # Joint positions over time
    force_samples = Column(JSON)    # Applied forces

    # Events
    collision_count = Column(Integer, default=0)
    emergency_stops = Column(Integer, default=0)
    warnings = Column(JSON, default=[])

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_telemetry_trace', 'trace_id'),
        Index('idx_telemetry_robot', 'robot_id'),
    )

    def __repr__(self):
        return f"<RobotTelemetry(trace={self.trace_id}, robot={self.robot_id})>"
