"""
LangGraph State Schema for Multi-Agent Orchestration

This module defines the shared state structure that flows between all agents
in the orchestration workflow. Uses TypedDict for type safety and supports
LangGraph's latest state management features.
"""

from typing import TypedDict, List, Dict, Optional, Annotated, Any
from operator import add
from datetime import datetime
from enum import Enum


class WorkflowStatus(str, Enum):
    """Current status of the workflow execution."""
    INITIALIZING = "initializing"
    PARSING = "parsing"
    PERCEIVING = "perceiving"
    PLANNING = "planning"
    DISCOVERING_SKILLS = "discovering_skills"
    VALIDATING_SAFETY = "validating_safety"
    EXECUTING = "executing"
    LEARNING = "learning"
    COMPLETED = "completed"
    FAILED = "failed"
    ERROR = "error"
    REQUIRES_APPROVAL = "requires_approval"


class AgentResult(TypedDict):
    """Standard result structure for agent operations."""
    agent_name: str
    success: bool
    timestamp: datetime
    data: Dict[str, Any]
    error: Optional[str]
    confidence: float  # 0.0 to 1.0


class ExecutionStep(TypedDict):
    """Individual execution step in a plan."""
    step_id: str
    action: str
    robot_id: Optional[str]
    skill_name: Optional[str]
    parameters: Dict[str, Any]
    constraints: List[str]
    estimated_duration: float  # seconds
    priority: int  # 1-10, higher = more important


class SafetyValidation(TypedDict):
    """Safety validation result."""
    passed: bool
    risk_level: str  # "low", "medium", "high", "critical"
    violations: List[str]
    warnings: List[str]
    human_approval_required: bool
    confidence: float


class OrchestratorState(TypedDict):
    """
    Shared state for the multi-agent orchestration workflow.
    
    This state flows through all agents and maintains the complete
    context of task execution. Uses LangGraph's latest features:
    - Annotated with operator.add for list accumulation
    - Optional fields for incremental updates
    - Structured data for type safety
    """
    
    # === Core Task Information ===
    task_id: str
    user_instruction: str
    context: Dict[str, Any]  # warehouse layout, robot fleet info, environmental conditions
    workflow_status: WorkflowStatus
    created_at: datetime
    
    # === Orchestrator Agent State ===
    parsed_intent: Optional[Dict[str, Any]]
    current_agent: str
    agent_sequence: Annotated[List[str], add]  # Track agent execution order
    
    # === Perception Agent State ===
    perception_context: Optional[Dict[str, Any]]  # detected objects, machine status, robot telemetry
    visual_analysis: Optional[Dict[str, Any]]  # Gemini vision results
    environment_state: Optional[Dict[str, Any]]  # real-time sensor data
    
    # === Planning Agent State ===
    execution_plan: Optional[List[ExecutionStep]]
    plan_confidence: Optional[float]
    alternative_plans: Annotated[List[Dict[str, Any]], add]  # backup plans
    
    # === Skill Discovery State ===
    discovered_skills: Optional[List[Dict[str, Any]]]
    skill_matches: Optional[Dict[str, List[str]]]  # step_id -> skill_ids
    skill_confidence: Optional[Dict[str, float]]  # skill_id -> confidence
    
    # === Safety & Feasibility State ===
    safety_validation: Optional[SafetyValidation]
    feasibility_check: Optional[Dict[str, Any]]
    constraint_violations: Annotated[List[str], add]
    
    # === Execution State ===
    execution_results: Annotated[List[AgentResult], add]  # Accumulate all execution results
    active_executions: Optional[Dict[str, Any]]  # currently running tasks
    execution_progress: Optional[Dict[str, float]]  # step_id -> progress (0.0-1.0)
    
    # === Feedback & Learning State ===
    feedback_messages: Annotated[List[str], add]  # User-facing messages
    learning_insights: Annotated[List[Dict[str, Any]], add]  # Patterns discovered
    trace_embeddings: Optional[List[List[float]]]  # For similarity search
    
    # === Error Handling & Recovery ===
    errors: Annotated[List[Dict[str, Any]], add]  # All errors encountered
    error: Optional[str]  # Current terminal error, if any
    retry_count: int
    recovery_attempts: Annotated[List[Dict[str, Any]], add]
    
    # === Human-in-the-Loop ===
    requires_approval: bool
    approval_request: Optional[Dict[str, Any]]
    user_responses: Annotated[List[Dict[str, Any]], add]
    
    # === Workflow Control ===
    workflow_complete: bool
    next_agent: Optional[str]
    checkpoint_data: Optional[Dict[str, Any]]  # For persistence
    
    # === Performance Metrics ===
    start_time: datetime
    end_time: Optional[datetime]
    agent_durations: Optional[Dict[str, float]]  # agent_name -> duration_seconds
    total_duration: Optional[float]


class MessageType(str, Enum):
    """Types of messages for agent communication."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    SUCCESS = "success"
    PROGRESS = "progress"
    APPROVAL_REQUEST = "approval_request"


class AgentMessage(TypedDict):
    """Structured message between agents."""
    type: MessageType
    content: str
    timestamp: datetime
    source_agent: str
    target_agent: Optional[str]
    data: Optional[Dict[str, Any]]


def create_initial_state(
    user_instruction: str,
    context: Optional[Dict[str, Any]] = None,
    task_id: Optional[str] = None
) -> OrchestratorState:
    """
    Create initial state for a new orchestration workflow.
    
    Args:
        user_instruction: Natural language instruction from user
        context: Additional context (warehouse layout, robot fleet, etc.)
        task_id: Optional unique identifier for this task
    
    Returns:
        Initial OrchestratorState ready for workflow execution
    """
    now = datetime.utcnow()
    task_id = task_id or f"task-{int(now.timestamp() * 1000)}"
    context = context or {}
    
    return OrchestratorState(
        # Core task info
        task_id=task_id,
        user_instruction=user_instruction,
        context=context,
        workflow_status=WorkflowStatus.INITIALIZING,
        created_at=now,
        
        # Orchestrator state
        parsed_intent=None,
        current_agent="orchestrator",
        agent_sequence=[],
        
        # Agent-specific states (all None initially)
        perception_context=None,
        visual_analysis=None,
        environment_state=None,
        execution_plan=None,
        plan_confidence=None,
        alternative_plans=[],
        discovered_skills=None,
        skill_matches=None,
        skill_confidence=None,
        safety_validation=None,
        feasibility_check=None,
        constraint_violations=[],
        execution_results=[],
        active_executions=None,
        execution_progress=None,
        feedback_messages=[],
        learning_insights=[],
        trace_embeddings=None,
        
        # Error handling
        errors=[],
        error=None,
        retry_count=0,
        recovery_attempts=[],
        
        # Human approval
        requires_approval=False,
        approval_request=None,
        user_responses=[],
        
        # Workflow control
        workflow_complete=False,
        next_agent=None,
        checkpoint_data=None,
        
        # Performance tracking
        start_time=now,
        end_time=None,
        agent_durations=None,
        total_duration=None
    )


def update_agent_status(
    state: OrchestratorState,
    agent_name: str,
    status: WorkflowStatus
) -> OrchestratorState:
    """
    Update current agent and workflow status.
    
    Args:
        state: Current orchestrator state
        agent_name: Name of the currently active agent
        status: New workflow status
    
    Returns:
        Updated state with new agent and status
    """
    # Create a copy to avoid mutations
    updated_state = state.copy()
    updated_state["current_agent"] = agent_name
    updated_state["workflow_status"] = status
    updated_state["agent_sequence"] = state["agent_sequence"] + [agent_name]
    
    return updated_state


def add_error(
    state: OrchestratorState,
    agent_name: str,
    error_message: str,
    error_data: Optional[Dict[str, Any]] = None
) -> OrchestratorState:
    """
    Add an error to the state with structured information.
    
    Args:
        state: Current orchestrator state
        agent_name: Agent that encountered the error
        error_message: Human-readable error description
        error_data: Additional error context
    
    Returns:
        Updated state with error recorded
    """
    error_entry = {
        "agent": agent_name,
        "message": error_message,
        "timestamp": datetime.utcnow(),
        "data": error_data or {}
    }
    
    updated_state = state.copy()
    updated_state["errors"] = state["errors"] + [error_entry]
    
    return updated_state


def is_workflow_complete(state: OrchestratorState) -> bool:
    """
    Check if the workflow has completed successfully or failed.
    
    Args:
        state: Current orchestrator state
    
    Returns:
        True if workflow is complete (success or failure)
    """
    return state["workflow_status"] in [
        WorkflowStatus.COMPLETED,
        WorkflowStatus.FAILED
    ]


def requires_human_approval(state: OrchestratorState) -> bool:
    """
    Check if the workflow is waiting for human approval.
    
    Args:
        state: Current orchestrator state
    
    Returns:
        True if human approval is required
    """
    return (
        state["requires_approval"] or
        state["workflow_status"] == WorkflowStatus.REQUIRES_APPROVAL
    )
