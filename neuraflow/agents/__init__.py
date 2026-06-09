"""
Multi-Agent Orchestration System

PHASE 2 Implementation - Advanced LLM-powered agents with latest technologies:
- LangGraph 1.2.1 with StateGraph
- Groq 1.2.0 with function calling
- Google Generative AI 0.8.6 with vision capabilities
- Advanced state management with TypedDict
- Error handling and recovery
- Human-in-the-loop capabilities
"""

from .state import (
    OrchestratorState,
    WorkflowStatus,
    AgentResult,
    ExecutionStep,
    SafetyValidation,
    create_initial_state,
    update_agent_status,
    add_error,
    is_workflow_complete,
    requires_human_approval
)

from .base import BaseAgent, AgentFactory
from .orchestrator import OrchestratorAgent
from .perception import PerceptionAgent
from .planner import PlanningAgent
from .skill_discovery import SkillDiscoveryAgent
from .safety import SafetyAgent
from .executor import ExecutionAgent
from .feedback import FeedbackAgent
from .workflow import MultiAgentWorkflow

__all__ = [
    # State management
    "OrchestratorState",
    "WorkflowStatus",
    "AgentResult",
    "ExecutionStep",
    "SafetyValidation",
    "create_initial_state",
    "update_agent_status",
    "add_error",
    "is_workflow_complete",
    "requires_human_approval",

    # Core agent classes
    "BaseAgent",
    "AgentFactory",
    "OrchestratorAgent",

    # Specialized agents
    "PerceptionAgent",
    "PlanningAgent",
    "SkillDiscoveryAgent",
    "SafetyAgent",
    "ExecutionAgent",
    "FeedbackAgent",

    # Workflow
    "MultiAgentWorkflow"
]