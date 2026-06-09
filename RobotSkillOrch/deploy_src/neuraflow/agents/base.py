"""
Base Agent Class for Multi-Agent Orchestration

Provides common functionality for all agents including:
- Database repository access
- LLM client management
- Error handling and logging
- State management utilities
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, Any, Optional, List

from ..db.repositories import (
    RobotRepository, SkillRepository, TaskRepository,
    ConstraintRepository, TraceRepository, UserRepository
)
from ..llm.groq_client import GroqClient
from ..llm.gemini_client import GeminiClient
from .state import OrchestratorState, WorkflowStatus, AgentResult, add_error


logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Abstract base class for all orchestration agents.
    
    Provides:
    - Database access through repositories
    - LLM client management (Groq + Gemini)
    - Common error handling
    - State management utilities
    - Performance tracking
    """
    
    def __init__(
        self,
        agent_name: str,
        robot_repo: RobotRepository,
        skill_repo: SkillRepository,
        task_repo: TaskRepository,
        constraint_repo: ConstraintRepository,
        trace_repo: Optional[TraceRepository] = None,
        user_repo: Optional[UserRepository] = None,
        groq_client: Optional[GroqClient] = None,
        gemini_client: Optional[GeminiClient] = None
    ):
        self.agent_name = agent_name

        # Validate repository interfaces
        if not hasattr(robot_repo, 'get_available_robots'):
            raise TypeError("robot_repo must be RobotRepository instance")
        if not hasattr(skill_repo, 'get_all_active_skills'):
            raise TypeError("skill_repo must be SkillRepository instance")
        if not hasattr(task_repo, 'get_task_by_id'):
            raise TypeError("task_repo must be TaskRepository instance")
        if not hasattr(constraint_repo, 'get_constraints_by_type'):
            raise TypeError("constraint_repo must be ConstraintRepository instance")

        # Repository access
        self.robot_repo = robot_repo
        self.skill_repo = skill_repo
        self.task_repo = task_repo
        self.constraint_repo = constraint_repo
        self.trace_repo = trace_repo
        self.user_repo = user_repo

        # LLM clients
        self.groq_client = groq_client
        self.gemini_client = gemini_client

        # Performance tracking
        self.execution_start: Optional[datetime] = None
        self.execution_end: Optional[datetime] = None

        logger.info(f"Initialized {agent_name} agent")
    
    @abstractmethod
    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Main processing method for the agent.
        
        Args:
            state: Current orchestrator state
            
        Returns:
            Updated orchestrator state
        """
        pass
    
    def start_timer(self) -> None:
        """Start execution timer."""
        self.execution_start = datetime.utcnow()
    
    def stop_timer(self) -> float:
        """Stop execution timer and return duration."""
        self.execution_end = datetime.utcnow()
        if self.execution_start:
            return (self.execution_end - self.execution_start).total_seconds()
        return 0.0
    
    async def handle_error(
        self,
        state: OrchestratorState,
        error: Exception,
        context: Optional[Dict[str, Any]] = None
    ) -> OrchestratorState:
        """
        Handle agent errors with structured logging.
        
        Args:
            state: Current state
            error: Exception that occurred
            context: Additional error context
            
        Returns:
            State updated with error information
        """
        error_message = f"{self.agent_name} error: {str(error)}"
        logger.error(error_message, exc_info=True)
        
        # Add error to state
        updated_state = add_error(
            state,
            self.agent_name,
            error_message,
            {
                "exception_type": type(error).__name__,
                "context": context or {},
                "timestamp": datetime.utcnow().isoformat()
            }
        )
        
        # Update workflow status to failed
        updated_state["workflow_status"] = WorkflowStatus.FAILED
        updated_state["error"] = error_message
        
        return updated_state
    
    def create_agent_result(
        self,
        success: bool,
        data: Dict[str, Any],
        error: Optional[str] = None,
        confidence: float = 1.0
    ) -> AgentResult:
        """
        Create standardized agent result.
        
        Args:
            success: Whether operation succeeded
            data: Result data
            error: Error message if failed
            confidence: Confidence score (0.0-1.0)
            
        Returns:
            Structured agent result
        """
        return AgentResult(
            agent_name=self.agent_name,
            success=success,
            timestamp=datetime.utcnow(),
            data=data,
            error=error,
            confidence=confidence
        )
    
    def get_robot_capabilities(self) -> List[Dict[str, Any]]:
        """Get current robot fleet capabilities."""
        try:
            robots = self.robot_repo.get_available_robots()
            capabilities = []

            for robot in robots:
                # Validate required robot attributes
                if not hasattr(robot, 'robot_id') or not hasattr(robot, 'robot_type'):
                    logger.warning(f"Robot object missing required fields: {robot}")
                    continue

                capabilities.append({
                    "robot_id": robot.robot_id,
                    "type": robot.robot_type,
                    "status": getattr(robot, 'status', 'unknown'),
                    "battery_level": getattr(robot, 'battery_percent', 0.0),
                    "is_available": robot.status == "idle" if hasattr(robot, 'status') else False,
                    "current_location": getattr(robot, 'current_location', None)
                })

            logger.debug(f"Retrieved {len(capabilities)} robot capabilities")
            return capabilities

        except Exception as e:
            logger.error(f"Failed to get robot capabilities: {e}", exc_info=True)
            return []

    def get_available_skills(self) -> List[Dict[str, Any]]:
        """Get all available skills from database."""
        try:
            skills = self.skill_repo.get_all_active_skills()
            skill_data = []

            for skill in skills:
                # Validate required skill attributes
                if not hasattr(skill, 'skill_id') or not hasattr(skill, 'name'):
                    logger.warning(f"Skill object missing required fields: {skill}")
                    continue

                skill_data.append({
                    "skill_id": skill.skill_id,
                    "name": skill.name,
                    "description": getattr(skill, 'description', ''),
                    "category": getattr(skill, 'category', 'unknown'),
                    "parameters": getattr(skill, 'parameters', {}),
                    "success_rate": getattr(skill, 'success_rate', 0.5)
                })

            logger.debug(f"Retrieved {len(skill_data)} available skills")
            return skill_data

        except Exception as e:
            logger.error(f"Failed to get available skills: {e}", exc_info=True)
            return []

    async def save_trace(
        self,
        task_id: str,
        step_data: Dict[str, Any],
        trace_vector: Optional[List[float]] = None,
        context_vector: Optional[List[float]] = None,
        skill_sequence_vector: Optional[List[float]] = None
    ) -> Optional[str]:
        """
        Save execution trace for learning and analysis.

        Args:
            task_id: Task identifier
            step_data: Step execution data
            trace_vector: Main trace embedding vector
            context_vector: Context embedding vector
            skill_sequence_vector: Skill sequence embedding vector

        Returns:
            Trace ID if successful, None otherwise
        """
        try:
            if not self.trace_repo:
                logger.warning(f"TraceRepository not available for agent {self.agent_name}")
                return None

            # Create execution trace
            trace = self.trace_repo.create_trace(
                task_id=task_id,
                steps=step_data.get('steps', {}),
                decisions=step_data.get('decisions', {}),
                failures=step_data.get('failures', []),
                replans=step_data.get('replans', [])
            )

            # Create embeddings if provided
            if trace_vector and context_vector and skill_sequence_vector:
                self.trace_repo.create_trace_embedding(
                    trace_id=trace.trace_id,
                    trace_vector=trace_vector,
                    context_vector=context_vector,
                    skill_sequence_vector=skill_sequence_vector
                )

            logger.info(f"Saved execution trace: {trace.trace_id}")
            return trace.trace_id

        except Exception as e:
            logger.error(f"Failed to save trace: {e}", exc_info=True)
            return None
    
    def update_state_status(
        self,
        state: OrchestratorState,
        status: WorkflowStatus,
        next_agent: Optional[str] = None
    ) -> OrchestratorState:
        """
        Update workflow status and next agent.
        
        Args:
            state: Current state
            status: New workflow status
            next_agent: Next agent to execute
            
        Returns:
            Updated state
        """
        updated_state = state.copy()
        updated_state["workflow_status"] = status
        updated_state["current_agent"] = self.agent_name
        
        if next_agent:
            updated_state["next_agent"] = next_agent
        
        # Update agent sequence
        if self.agent_name not in state["agent_sequence"]:
            updated_state["agent_sequence"] = state["agent_sequence"] + [self.agent_name]
        
        return updated_state
    
    async def process_with_error_handling(
        self,
        state: OrchestratorState
    ) -> OrchestratorState:
        """
        Process with automatic error handling and performance tracking.
        
        Args:
            state: Current orchestrator state
            
        Returns:
            Updated state with results or errors
        """
        self.start_timer()
        
        try:
            logger.info(f"Starting {self.agent_name} processing")
            
            # Update state to show current agent
            updated_state = self.update_state_status(state, state["workflow_status"])
            
            # Process with concrete implementation
            result_state = await self.process(updated_state)
            
            # Record execution duration
            duration = self.stop_timer()
            if "agent_durations" not in result_state or result_state["agent_durations"] is None:
                result_state["agent_durations"] = {}
            result_state["agent_durations"][self.agent_name] = duration
            
            logger.info(f"Completed {self.agent_name} processing in {duration:.2f}s")
            return result_state
            
        except Exception as e:
            # Handle error and update state
            error_state = await self.handle_error(state, e)
            
            # Still record duration even on error
            duration = self.stop_timer()
            if "agent_durations" not in error_state or error_state["agent_durations"] is None:
                error_state["agent_durations"] = {}
            error_state["agent_durations"][self.agent_name] = duration
            
            return error_state


class AgentFactory:
    """Factory for creating agent instances with shared dependencies."""

    def __init__(
        self,
        robot_repo: RobotRepository,
        skill_repo: SkillRepository,
        task_repo: TaskRepository,
        constraint_repo: ConstraintRepository,
        trace_repo: Optional[TraceRepository] = None,
        user_repo: Optional[UserRepository] = None,
        groq_client: Optional[GroqClient] = None,
        gemini_client: Optional[GeminiClient] = None
    ):
        self.robot_repo = robot_repo
        self.skill_repo = skill_repo
        self.task_repo = task_repo
        self.constraint_repo = constraint_repo
        self.trace_repo = trace_repo
        self.user_repo = user_repo
        self.groq_client = groq_client
        self.gemini_client = gemini_client

    def create_agent(self, agent_class, agent_name: str) -> BaseAgent:
        """Create agent instance with shared dependencies."""
        return agent_class(
            robot_repo=self.robot_repo,
            skill_repo=self.skill_repo,
            task_repo=self.task_repo,
            constraint_repo=self.constraint_repo,
            trace_repo=self.trace_repo,
            user_repo=self.user_repo,
            groq_client=self.groq_client,
            gemini_client=self.gemini_client
        )
