"""
Skill Registry Models
Defines robot skills and their metadata for discovery and orchestration
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy import Column, String, JSON, DateTime, Boolean, Index, ARRAY, ForeignKey, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from pgvector.sqlalchemy import Vector
from neuraflow.db.base import Base
import uuid


class Skill(Base):
    """
    Core skill definition
    Represents a robot capability that can be discovered and executed
    """
    __tablename__ = "skills"

    # Primary identification
    skill_id = Column(String(255), primary_key=True)
    skill_version = Column(String(50), nullable=False)
    skill_name = Column(String(255), nullable=False)

    # Documentation
    description = Column(String(2000))
    category = Column(String(100), index=True)
    semantic_tags = Column(ARRAY(String), default=[])

    # Schema definitions
    input_schema = Column(JSONB, nullable=False)
    output_schema = Column(JSONB, nullable=False)
    constraints = Column(JSONB, nullable=False)
    failure_modes = Column(JSONB, nullable=False)
    performance_profile = Column(JSONB)

    # Metadata
    safety_metadata = Column(JSONB)
    capability_mapping = Column(JSONB)

    # Lifecycle
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deprecated_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, index=True)

    # Relationships
    embeddings = relationship("SkillEmbedding", back_populates="skill", cascade="all, delete-orphan")
    robot_capabilities = relationship("RobotCapability", back_populates="skill", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_skill_category', 'category'),
        Index('idx_skill_tags', 'semantic_tags'),
        Index('idx_skill_active', 'is_active'),
    )

    def __repr__(self):
        return f"<Skill(id={self.skill_id}, name={self.skill_name}, version={self.skill_version})>"


class SkillEmbedding(Base):
    """
    Vector embeddings for skill semantic search
    Enables semantic matching of operator intent to available skills
    """
    __tablename__ = "skill_embeddings"

    skill_id = Column(String(255), ForeignKey("skills.skill_id"), primary_key=True)

    # Different embeddings for different matching strategies
    description_vector = Column(Vector(384), nullable=False)
    semantic_vector = Column(Vector(384), nullable=False)
    capability_vector = Column(Vector(384), nullable=False)

    # Metadata
    embedding_model = Column(String(100))
    embedding_version = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    skill = relationship("Skill", back_populates="embeddings")

    __table_args__ = (
        Index('idx_embedding_created', 'created_at'),
    )

    def __repr__(self):
        return f"<SkillEmbedding(skill_id={self.skill_id})>"


class RobotCapability(Base):
    """
    Robot-specific capability constraints
    Maps which robots can execute which skills and with what parameters
    """
    __tablename__ = "robot_capabilities"

    robot_type = Column(String(100), primary_key=True)
    skill_id = Column(String(255), ForeignKey("skills.skill_id"), primary_key=True)

    # Gripper/hardware support
    gripper_types = Column(ARRAY(String), default=[])

    # Mechanical specifications
    max_payload_kg = Column(Numeric(10, 2))
    precision_mm = Column(Numeric(10, 2))

    # Performance profile
    speed_profile = Column(String(50))

    # Compatibility
    min_robot_version = Column(String(50))

    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    skill = relationship("Skill", back_populates="robot_capabilities")

    __table_args__ = (
        Index('idx_robot_type', 'robot_type'),
        Index('idx_robot_skill', 'robot_type', 'skill_id'),
    )

    def __repr__(self):
        return f"<RobotCapability(robot={self.robot_type}, skill={self.skill_id})>"


# Sample skill data for seeding (will be loaded during migrations)
SAMPLE_SKILLS = [
    {
        "skill_id": "skill/pick_object",
        "skill_version": "1.0.0",
        "skill_name": "Pick Object",
        "description": "Grasp and lift an object from a defined location",
        "category": "manipulation",
        "semantic_tags": ["pick", "grasp", "object_handling", "dexterity"],
        "input_schema": {
            "type": "object",
            "required": ["target_object_id", "grasp_point"],
            "properties": {
                "target_object_id": {"type": "string"},
                "grasp_point": {
                    "type": "object",
                    "properties": {
                        "x": {"type": "number"},
                        "y": {"type": "number"},
                        "z": {"type": "number"}
                    }
                },
                "gripper_type": {"type": "string", "enum": ["parallel_jaw", "suction"]},
            }
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "object_id": {"type": "string"},
                "grasp_confidence": {"type": "number"},
            }
        },
        "constraints": {
            "preconditions": [
                {
                    "type": "environment",
                    "constraint": "clear_workspace",
                    "description": "No obstacles within 500mm radius"
                },
                {
                    "type": "robot_state",
                    "constraint": "battery_above_20",
                    "value": 20,
                    "unit": "percent"
                }
            ],
            "timeout_seconds": 30,
            "max_retries": 2
        },
        "failure_modes": [
            {
                "code": "GRASP_FAILED",
                "probability": 0.05,
                "recovery_strategies": [
                    {"rank": 1, "strategy": "retry_different_grasp_point"},
                    {"rank": 2, "strategy": "fallback_to_suction_gripper"},
                    {"rank": 3, "strategy": "human_intervention"}
                ]
            }
        ],
        "performance_profile": {
            "typical_duration_seconds": 8.5,
            "min_duration_seconds": 5.0,
            "max_duration_seconds": 25.0,
            "energy_consumed_joules": 120,
            "cpu_load_percent": 15
        },
        "safety_metadata": {
            "iso_compliance": ["ISO/TS 15066"],
            "requires_human_approval_below_confidence": 0.75,
            "audit_logging_required": True,
            "sensitive_operation": False
        }
    },
    {
        "skill_id": "skill/place_object",
        "skill_version": "1.0.0",
        "skill_name": "Place Object",
        "description": "Release an object at a defined location",
        "category": "manipulation",
        "semantic_tags": ["place", "put", "release", "drop"],
        "input_schema": {
            "type": "object",
            "required": ["target_location"],
            "properties": {
                "target_location": {
                    "type": "object",
                    "properties": {
                        "x": {"type": "number"},
                        "y": {"type": "number"},
                        "z": {"type": "number"}
                    }
                }
            }
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "placement_accuracy_mm": {"type": "number"}
            }
        },
        "constraints": {
            "preconditions": [
                {
                    "type": "robot_state",
                    "constraint": "holding_object",
                    "description": "Robot must have object in gripper"
                }
            ],
            "timeout_seconds": 20
        },
        "failure_modes": [],
        "performance_profile": {
            "typical_duration_seconds": 5.0,
            "min_duration_seconds": 3.0,
            "max_duration_seconds": 15.0,
            "energy_consumed_joules": 80,
            "cpu_load_percent": 10
        },
        "safety_metadata": {
            "iso_compliance": ["ISO/TS 15066"],
            "requires_human_approval_below_confidence": 0.8,
            "audit_logging_required": True,
            "sensitive_operation": False
        }
    },
    {
        "skill_id": "skill/navigate",
        "skill_version": "1.0.0",
        "skill_name": "Navigate to Location",
        "description": "Move robot to a specified warehouse location",
        "category": "locomotion",
        "semantic_tags": ["navigate", "move", "travel", "transport"],
        "input_schema": {
            "type": "object",
            "required": ["target_location"],
            "properties": {
                "target_location": {"type": "string"},
                "path_strategy": {"type": "string", "enum": ["shortest", "safest", "energy_efficient"]}
            }
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "distance_traveled": {"type": "number"},
                "duration_seconds": {"type": "number"}
            }
        },
        "constraints": {
            "preconditions": [
                {
                    "type": "safety",
                    "constraint": "human_distance_check",
                    "min_distance_mm": 2000
                }
            ],
            "timeout_seconds": 300
        },
        "failure_modes": [],
        "performance_profile": {
            "typical_duration_seconds": 30.0,
            "min_duration_seconds": 10.0,
            "max_duration_seconds": 120.0,
            "energy_consumed_joules": 500,
            "cpu_load_percent": 20
        },
        "safety_metadata": {
            "iso_compliance": ["ISO/TS 15066"],
            "requires_human_approval_below_confidence": 0.7,
            "audit_logging_required": True,
            "sensitive_operation": False
        }
    },
    {
        "skill_id": "skill/detect_objects",
        "skill_version": "1.0.0",
        "skill_name": "Detect Objects",
        "description": "Use vision to detect and identify objects",
        "category": "perception",
        "semantic_tags": ["detect", "vision", "perception", "identify"],
        "input_schema": {
            "type": "object",
            "required": ["target_area"],
            "properties": {
                "target_area": {"type": "string"},
                "object_types": {"type": "array", "items": {"type": "string"}}
            }
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "detected_objects": {"type": "array"},
                "confidence": {"type": "number"}
            }
        },
        "constraints": {
            "preconditions": [],
            "timeout_seconds": 10
        },
        "failure_modes": [],
        "performance_profile": {
            "typical_duration_seconds": 2.0,
            "min_duration_seconds": 1.0,
            "max_duration_seconds": 10.0,
            "energy_consumed_joules": 50,
            "cpu_load_percent": 30
        },
        "safety_metadata": {
            "iso_compliance": [],
            "requires_human_approval_below_confidence": 0.6,
            "audit_logging_required": False,
            "sensitive_operation": False
        }
    },
    {
        "skill_id": "skill/inspect_quality",
        "skill_version": "1.0.0",
        "skill_name": "Inspect Quality",
        "description": "Perform quality inspection of an object",
        "category": "inspection",
        "semantic_tags": ["inspect", "quality", "check", "validate"],
        "input_schema": {
            "type": "object",
            "required": ["object_id", "inspection_standard"],
            "properties": {
                "object_id": {"type": "string"},
                "inspection_standard": {"type": "string"}
            }
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "pass": {"type": "boolean"},
                "confidence": {"type": "number"},
                "defects": {"type": "array"}
            }
        },
        "constraints": {
            "preconditions": [],
            "timeout_seconds": 20
        },
        "failure_modes": [],
        "performance_profile": {
            "typical_duration_seconds": 5.0,
            "min_duration_seconds": 2.0,
            "max_duration_seconds": 15.0,
            "energy_consumed_joules": 100,
            "cpu_load_percent": 25
        },
        "safety_metadata": {
            "iso_compliance": [],
            "requires_human_approval_below_confidence": 0.75,
            "audit_logging_required": True,
            "sensitive_operation": False
        }
    }
]
