"""
Skill Discovery Agent - Capability Matching

Discovers appropriate robot skills from the skill registry and matches them
to execution plan steps. Supports skill caching and semantic search via pgvector.

Integrates with AWS Agent Registry patterns (mocked via local database).
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from .base import BaseAgent
from .state import OrchestratorState, WorkflowStatus, ExecutionStep


logger = logging.getLogger(__name__)


class SkillDiscoveryAgent(BaseAgent):
    """
    Skill discovery agent for capability matching and skill caching.

    Responsibilities:
    - Query skill registry from database
    - Match execution steps to available skills
    - Validate skill compatibility with robot types
    - Support semantic search with pgvector
    - Cache skill definitions locally
    """

    def __init__(self, **kwargs):
        kwargs.pop("agent_name", None)
        super().__init__(agent_name="skill_discovery", **kwargs)
        self.skill_cache: Dict[str, Dict[str, Any]] = {}
        self.cache_initialized = False

    async def process(self, state: OrchestratorState) -> OrchestratorState:
        """
        Discover skills and match to execution plan steps.

        Args:
            state: Current workflow state with execution plan

        Returns:
            Updated state with discovered skills and matches
        """
        logger.info(f"Skill discovery agent processing task: {state['task_id']}")

        updated_state = self.update_state_status(state, WorkflowStatus.DISCOVERING)

        try:
            # Validate prerequisites
            if not state.get("execution_plan"):
                raise ValueError("execution_plan not available for skill discovery")

            # Initialize skill cache if needed
            if not self.cache_initialized:
                await self._refresh_skill_cache()
                self.cache_initialized = True

            # Get available skills
            execution_plan = state.get("execution_plan", [])
            discovered_skills = self.get_available_skills()

            # Match skills to plan steps
            skill_matches, confidence_scores = self._match_skills_to_steps(
                execution_plan,
                discovered_skills
            )

            # Update state
            updated_state["discovered_skills"] = discovered_skills
            updated_state["skill_matches"] = skill_matches
            updated_state["skill_confidence"] = confidence_scores

            # Add feedback
            matched_count = sum(1 for v in skill_matches.values() if v)
            feedback_msg = f"Matched {matched_count}/{len(execution_plan)} plan steps to skills"
            updated_state["feedback_messages"] = (
                updated_state["feedback_messages"] + [feedback_msg]
            )

            # Save trace
            await self.save_trace(
                updated_state["task_id"],
                {
                    "agent": "skill_discovery",
                    "action": "discover_skills",
                    "skills_discovered": len(discovered_skills),
                    "steps_matched": matched_count,
                    "matches": skill_matches,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Set next agent
            updated_state["next_agent"] = "safety_validation"

            return updated_state

        except Exception as e:
            logger.error(f"Skill discovery agent error: {e}")
            return await self.handle_error(updated_state, e)

    async def _refresh_skill_cache(self) -> None:
        """Refresh skill cache from database (simulates AWS Agent Registry refresh)."""
        try:
            skills = self.skill_repo.get_all_active_skills()

            for skill in skills:
                self.skill_cache[skill.skill_id] = {
                    "skill_id": skill.skill_id,
                    "name": skill.name,
                    "description": getattr(skill, "description", ""),
                    "category": getattr(skill, "category", "unknown"),
                    "success_rate": getattr(skill, "success_rate", 0.5),
                    "cached_at": datetime.utcnow().isoformat()
                }

            logger.info(f"Refreshed skill cache with {len(self.skill_cache)} skills")

        except Exception as e:
            logger.error(f"Failed to refresh skill cache: {e}")

    def _match_skills_to_steps(
        self,
        execution_plan: List[Dict[str, Any]],
        available_skills: List[Dict[str, Any]]
    ) -> tuple[Dict[str, List[str]], Dict[str, float]]:
        """
        Match execution steps to available skills.

        Args:
            execution_plan: List of execution steps
            available_skills: List of available skill definitions

        Returns:
            Tuple of (skill_matches, confidence_scores)
            - skill_matches: step_id -> list of matching skill_ids
            - confidence_scores: step_id -> confidence (0.0-1.0)
        """
        skill_matches: Dict[str, List[str]] = {}
        confidence_scores: Dict[str, float] = {}

        try:
            # Create skill index by category
            skills_by_category: Dict[str, List[Dict[str, Any]]] = {}
            for skill in available_skills:
                category = skill.get("category", "unknown")
                if category not in skills_by_category:
                    skills_by_category[category] = []
                skills_by_category[category].append(skill)

            # Match each step to skills
            for step in execution_plan:
                step_id = step.get("step_id", "unknown")
                action = step.get("action", "").lower()
                skill_name = step.get("skill_name", action).lower()

                matched_skills = []
                confidence = 0.0

                # Look for exact skill name match
                for skill in available_skills:
                    if skill["name"].lower() == skill_name:
                        matched_skills.append(skill["skill_id"])
                        confidence = skill.get("success_rate", 0.5)
                        break

                # Fallback: match by category/action
                if not matched_skills:
                    for skill in available_skills:
                        if self._skill_matches_action(skill, action):
                            matched_skills.append(skill["skill_id"])
                            confidence = skill.get("success_rate", 0.5) * 0.8  # Lower confidence for fuzzy match
                            break

                skill_matches[step_id] = matched_skills
                confidence_scores[step_id] = confidence

                logger.debug(f"Step {step_id} ({action}): matched to {matched_skills} (confidence: {confidence:.2f})")

        except Exception as e:
            logger.error(f"Error matching skills: {e}")

        return skill_matches, confidence_scores

    def _skill_matches_action(self, skill: Dict[str, Any], action: str) -> bool:
        """Check if a skill matches the action."""
        skill_name = skill.get("name", "").lower()
        skill_category = skill.get("category", "").lower()

        # Simple matching logic
        action_keywords = action.split("_")
        for keyword in action_keywords:
            if keyword in skill_name or keyword in skill_category:
                return True

        return False

    async def search_similar_skills(
        self,
        query: str,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Search for similar skills using semantic search.

        Args:
            query: Search query string
            limit: Maximum number of results

        Returns:
            List of similar skill definitions
        """
        try:
            # Simple keyword matching fallback
            results = []
            query_lower = query.lower()

            for skill in self.get_available_skills():
                if (query_lower in skill.get("name", "").lower() or
                    query_lower in skill.get("description", "").lower() or
                    query_lower in skill.get("category", "").lower()):
                    results.append(skill)
                    if len(results) >= limit:
                        break

            logger.info(f"Found {len(results)} skills matching '{query}'")
            return results

        except Exception as e:
            logger.error(f"Skill search failed: {e}")
            return []

    def get_skills_for_robot_type(self, robot_type: str) -> List[Dict[str, Any]]:
        """Get skills available for a specific robot type."""
        try:
            available_skills = self.skill_repo.get_robot_capabilities(robot_type)
            return [
                {
                    "skill_id": s.skill_id,
                    "name": s.name,
                    "category": getattr(s, "category", "unknown")
                }
                for s in available_skills
            ]
        except Exception as e:
            logger.error(f"Failed to get skills for robot type {robot_type}: {e}")
            return []
