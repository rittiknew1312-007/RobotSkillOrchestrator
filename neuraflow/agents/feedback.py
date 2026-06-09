"""
Feedback & Learning Agent - Real-time Updates & Fleet Learning

Streams real-time progress updates to operator, handles exceptions,
stores execution traces with embeddings for fleet-wide learning.

Integrates with learning repository and embedding models.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from .base import BaseAgent
from .state import OrchestratorState, WorkflowStatus


logger = logging.getLogger(__name__)


class FeedbackAgent(BaseAgent):
    """
    Feedback and learning agent for user updates and fleet learning.

    Responsibilities:
    - Stream real-time progress updates to operator UI
    - Request human approval for low-confidence operations
    - Handle execution failures and suggest recovery
    - Store execution traces with vector embeddings
    - Update fleet learning statistics
    """

    def __init__(self, **kwargs):
        kwargs.pop("agent_name", None)
        super().__init__(agent_name="feedback", **kwargs)

    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Process execution results and provide feedback.

        Args:
            state: Current workflow state with execution results

        Returns:
            Updated state with feedback messages and learning insights
        """
        logger.info(f"Feedback agent processing task: {state['task_id']}")

        updated_state = self.update_state_status(state, WorkflowStatus.LEARNING)

        try:
            # Generate feedback messages
            feedback_messages = await self._generate_feedback(state)
            updated_state["feedback_messages"] = (
                updated_state["feedback_messages"] + feedback_messages
            )

            # Extract learning insights
            learning_insights = self._extract_learning_insights(state)
            if learning_insights:
                updated_state["learning_insights"] = (
                    updated_state["learning_insights"] + [learning_insights]
                )

            # Store execution trace with embeddings
            if self.trace_repo:
                await self._store_execution_trace(state)

            # Update fleet learning statistics
            try:
                stats = self.trace_repo.get_fleet_learning_stats() if self.trace_repo else None
                if stats:
                    logger.info(f"Fleet learning stats: {stats}")
            except Exception as e:
                logger.warning(f"Failed to get fleet stats: {e}")

            # Mark workflow complete
            updated_state["workflow_complete"] = True
            updated_state["workflow_status"] = WorkflowStatus.COMPLETED
            updated_state["end_time"] = datetime.utcnow()

            # Calculate total duration
            start_time = state.get("start_time")
            if start_time:
                duration = (datetime.utcnow() - start_time).total_seconds()
                updated_state["total_duration"] = duration
                logger.info(f"Task completed in {duration:.1f}s")

            # Save final trace
            execution_results = state.get("execution_results", [])
            successful = sum(1 for r in execution_results if r.get("success", False))

            await self.save_trace(
                updated_state["task_id"],
                {
                    "agent": "feedback",
                    "action": "provide_feedback",
                    "final_status": "success" if successful == len(execution_results) else "partial",
                    "steps_executed": len(execution_results),
                    "steps_successful": successful,
                    "learning_insights": learning_insights,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"Task {state['task_id']} workflow complete")
            return updated_state

        except Exception as e:
            logger.error(f"Feedback agent error: {e}")
            return await self.handle_error(updated_state, e)

    async def _generate_feedback(self, state: OrchestratorState) -> List[str]:
        """
        Generate human-readable feedback messages.

        Returns:
            List of feedback messages
        """
        messages = []

        try:
            execution_results = state.get("execution_results", [])

            if not execution_results:
                messages.append("⚠️ No execution results available")
                return messages

            # Overall status
            successful = sum(1 for r in execution_results if r.get("success", False))
            total = len(execution_results)
            success_rate = (successful / total * 100) if total > 0 else 0

            messages.append(f"📊 Execution Summary: {successful}/{total} steps successful ({success_rate:.0f}%)")

            # Timing
            total_duration = state.get("total_duration", 0)
            if total_duration:
                messages.append(f"⏱️  Total execution time: {total_duration:.1f} seconds")

            # Failures
            failures = [r for r in execution_results if not r.get("success", False)]
            if failures:
                messages.append(f"❌ {len(failures)} step(s) failed:")
                for failure in failures[:3]:  # Show top 3 failures
                    step_id = failure.get("data", {}).get("step_id", "unknown")
                    error = failure.get("error", "unknown error")
                    messages.append(f"  • {step_id}: {error}")

            # Insights
            learning_insights = state.get("learning_insights", [])
            if learning_insights:
                messages.append(f"💡 Learning insights: {len(learning_insights)} pattern(s) identified")

            # Next steps recommendation
            if success_rate < 100:
                messages.append("🔄 Recommendation: Review failed steps for optimization opportunities")
            else:
                messages.append("✅ Excellent execution! Consider repeating this workflow for similar tasks.")

        except Exception as e:
            logger.error(f"Error generating feedback: {e}")
            messages.append(f"Error generating feedback: {str(e)}")

        return messages

    def _extract_learning_insights(self, state: OrchestratorState) -> Optional[Dict[str, Any]]:
        """
        Extract learning insights from execution results.

        Returns:
            Learning insight data or None
        """
        try:
            execution_results = state.get("execution_results", [])
            execution_plan = state.get("execution_plan", [])

            if not execution_results or not execution_plan:
                return None

            successful = sum(1 for r in execution_results if r.get("success", False))
            success_rate = successful / len(execution_results) if execution_results else 0

            # Identify patterns
            patterns = []
            if success_rate > 0.9:
                patterns.append("high_success_workflow")
            if success_rate < 0.7:
                patterns.append("needs_optimization")

            # Identify slow steps
            slow_steps = []
            for result in execution_results:
                duration = result.get("data", {}).get("duration_seconds", 0)
                if duration > 10:
                    slow_steps.append(result.get("data", {}).get("step_id"))

            insight = {
                "task_id": state["task_id"],
                "success_rate": success_rate,
                "patterns": patterns,
                "slow_steps": slow_steps,
                "execution_plan_length": len(execution_plan),
                "total_duration": state.get("total_duration", 0),
                "timestamp": datetime.utcnow().isoformat()
            }

            logger.info(f"Extracted learning insights: {insight}")
            return insight

        except Exception as e:
            logger.error(f"Error extracting insights: {e}")
            return None

    async def _store_execution_trace(self, state: OrchestratorState) -> Optional[str]:
        """
        Store complete execution trace with embeddings for fleet learning.

        Returns:
            Trace ID if successful
        """
        try:
            execution_results = state.get("execution_results", [])
            execution_plan = state.get("execution_plan", [])

            if not self.trace_repo:
                logger.warning("TraceRepository not available, skipping trace storage")
                return None

            # Create trace record
            successful = sum(1 for r in execution_results if r.get("success", False))
            trace = self.trace_repo.create_trace(
                task_id=state["task_id"],
                steps={
                    "plan": execution_plan,
                    "results": [r for r in execution_results]
                },
                decisions={
                    "user_instruction": state.get("user_instruction", ""),
                    "parsed_intent": state.get("parsed_intent", {})
                },
                failures=[r for r in execution_results if not r.get("success", False)],
                success=successful == len(execution_results) if execution_results else False
            )

            logger.info(f"Stored execution trace: {trace.trace_id}")

            # Create embeddings (stub - would use actual embedding model)
            # For now, create dummy vectors
            if len(execution_plan) > 0:
                trace_vector = [0.1] * 384  # Dummy 384-dim vector
                context_vector = [0.2] * 384
                skill_vector = [0.3] * 384

                self.trace_repo.create_trace_embedding(
                    trace_id=trace.trace_id,
                    trace_vector=trace_vector,
                    context_vector=context_vector,
                    skill_sequence_vector=skill_vector
                )

            return trace.trace_id

        except Exception as e:
            logger.error(f"Failed to store execution trace: {e}")
            return None

    async def request_human_approval(
        self,
        state: OrchestratorState,
        reason: str,
        options: List[str] = None
    ) -> Optional[str]:
        """
        Request human approval via operator UI.

        Args:
            state: Current state
            reason: Reason for approval request
            options: Available options

        Returns:
            User response if received
        """
        if options is None:
            options = ["approve", "reject", "manual_override"]

        approval_request = {
            "task_id": state["task_id"],
            "reason": reason,
            "options": options,
            "timestamp": datetime.utcnow().isoformat()
        }

        logger.info(f"Requesting human approval: {reason}")

        # In a real system, this would send SSE to frontend and wait for response
        # For now, log and return None (demo mode)
        return None

    def suggest_recovery(self, failed_steps: List[Dict[str, Any]]) -> List[str]:
        """
        Suggest recovery strategies for failed steps.

        Args:
            failed_steps: List of failed execution results

        Returns:
            List of recovery suggestions
        """
        suggestions = []

        try:
            for step in failed_steps:
                error = step.get("error", "unknown error")
                step_id = step.get("data", {}).get("step_id", "unknown")

                if "no matching skills" in error.lower():
                    suggestions.append(f"Step {step_id}: Update skill registry with compatible skills")
                elif "robot unavailable" in error.lower():
                    suggestions.append(f"Step {step_id}: Wait for robot availability or use different robot")
                elif "battery" in error.lower():
                    suggestions.append(f"Step {step_id}: Charge robot before retry")
                else:
                    suggestions.append(f"Step {step_id}: Review logs and retry with adjusted parameters")

        except Exception as e:
            logger.error(f"Error generating recovery suggestions: {e}")
            suggestions.append("Check execution logs for more details")

        return suggestions
