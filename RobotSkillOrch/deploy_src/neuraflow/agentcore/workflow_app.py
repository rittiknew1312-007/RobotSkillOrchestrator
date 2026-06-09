"""
AWS Bedrock AgentCore wrapper for the LangGraph workflow.

This module wraps the 7-agent LangGraph workflow for deployment to AgentCore Runtime.
"""

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from neuraflow.agents.workflow import MultiAgentWorkflow
from neuraflow.agents.base import AgentFactory
from neuraflow.db.repositories import (
    RobotRepository,
    SkillRepository,
    TaskRepository,
    ConstraintRepository,
    TraceRepository
)
from neuraflow.llm.groq_client import GroqClient, GroqConfig
from neuraflow.llm.gemini_client import GeminiClient, GeminiConfig
from neuraflow.db.base import SessionLocal
import os
import logging
import asyncio

logger = logging.getLogger(__name__)

# Create AgentCore app
app = BedrockAgentCoreApp()

# Workflow instance (initialized lazily)
_workflow = None


def get_workflow():
    """
    Lazy initialization of workflow.

    Creates the MultiAgentWorkflow with all repositories and LLM clients.
    """
    global _workflow

    if _workflow is None:
        logger.info("Initializing MultiAgentWorkflow for AgentCore")

        # Get database session
        session = SessionLocal()

        # Initialize repositories
        robot_repo = RobotRepository(session)
        skill_repo = SkillRepository(session)
        task_repo = TaskRepository(session)
        constraint_repo = ConstraintRepository(session)
        trace_repo = TraceRepository(session)

        # Initialize LLM clients only when keys are configured. Agents have
        # rule-based fallbacks for local smoke tests and low-cost development.
        groq_api_key = os.getenv("GROQ_API_KEY")
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        groq_client = (
            GroqClient(GroqConfig(api_key=groq_api_key))
            if groq_api_key
            else None
        )
        gemini_client = (
            GeminiClient(GeminiConfig(api_key=gemini_api_key))
            if gemini_api_key
            else None
        )

        # Create workflow
        agent_factory = AgentFactory(
            robot_repo=robot_repo,
            skill_repo=skill_repo,
            task_repo=task_repo,
            constraint_repo=constraint_repo,
            trace_repo=trace_repo,
            groq_client=groq_client,
            gemini_client=gemini_client
        )
        _workflow = MultiAgentWorkflow(agent_factory)

        logger.info("MultiAgentWorkflow initialized successfully")

    return _workflow


@app.entrypoint
def handler(payload: dict, context):
    """
    AgentCore entrypoint for workflow execution.

    This is the main entry point that AgentCore Runtime calls.

    Args:
        payload: Request payload containing:
            - prompt: str - User's natural language instruction
            - context: dict - Additional context (optional)
        context: AgentCore runtime context

    Returns:
        dict with workflow execution result
    """
    logger.info(f"AgentCore workflow handler invoked: {payload.get('prompt', 'N/A')[:50]}...")

    try:
        # Get workflow instance
        workflow = get_workflow()

        # Extract parameters from payload (standard AgentCore parameter)
        user_instruction = payload.get("prompt")
        task_context = payload.get("context", {})

        if not user_instruction:
            logger.error("No prompt provided in request")
            return {
                "result": "Error: prompt parameter is required"
            }

        # Run workflow (use asyncio.run to handle async workflow)
        logger.info(f"Running workflow for: {user_instruction}")
        result = asyncio.run(workflow.run(user_instruction, task_context))

        # Return structured result
        logger.info(f"Workflow completed with status: {result.get('workflow_status')}")
        return {
            "result": {
                "success": result.get("workflow_complete", False),
                "task_id": result.get("task_id"),
                "execution_results": result.get("execution_results", []),
                "errors": result.get("errors", []),
                "workflow_status": result.get("workflow_status")
            }
        }

    except Exception as e:
        logger.error(f"Workflow execution failed: {e}", exc_info=True)
        return {
            "result": f"Error: {str(e)}"
        }


def stream_handler(payload: dict, context):
    """
    Streaming version of handler for real-time updates.

    Yields state updates as the workflow progresses through agents.
    """
    logger.info("AgentCore streaming handler invoked")

    try:
        workflow = get_workflow()

        user_instruction = payload.get("prompt")
        task_context = payload.get("context", {})

        if not user_instruction:
            yield {
                "status": "error",
                "error": "prompt parameter is required"
            }
            return

        # Run workflow and yield final result
        logger.info(f"Running streaming workflow for: {user_instruction}")
        result = asyncio.run(workflow.run(user_instruction, task_context))

        logger.info(f"Streaming workflow completed with status: {result.get('workflow_status')}")
        yield {
            "status": "completed",
            "result": {
                "success": result.get("workflow_complete", False),
                "task_id": result.get("task_id"),
                "execution_results": result.get("execution_results", []),
                "errors": result.get("errors", []),
                "workflow_status": result.get("workflow_status")
            }
        }

    except Exception as e:
        logger.error(f"Streaming workflow failed: {e}", exc_info=True)
        yield {
            "status": "error",
            "error": str(e)
        }


if hasattr(app, "stream_handler"):
    stream_handler = app.stream_handler(stream_handler)


if __name__ == "__main__":
    # Local testing mode
    logger.info("Running AgentCore workflow app in local mode")
    app.run()
