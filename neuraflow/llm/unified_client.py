"""
Unified LLM Client with Automatic Fallback

This client provides a unified interface that automatically falls back from Groq to Gemini
when connection issues occur, ensuring high availability for the robot orchestration system.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

from .groq_client import GroqClient
from .gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class UnifiedLLMClient:
    """
    Unified LLM client with automatic fallback capability.
    
    Provides high availability by automatically falling back from Groq to Gemini
    when connection issues occur, ensuring the robot orchestration system
    remains operational even when primary LLM services are unavailable.
    """
    
    def __init__(self):
        """Initialize both Groq and Gemini clients."""
        
        # Initialize primary client (Groq)
        try:
            self.groq_client = GroqClient()
            self.groq_available = self.groq_client.is_available
        except Exception as e:
            logger.warning(f"Failed to initialize Groq client: {e}")
            self.groq_client = None
            self.groq_available = False
        
        # Initialize fallback client (Gemini)
        try:
            self.gemini_client = GeminiClient()
            self.gemini_available = self.gemini_client.is_available
        except Exception as e:
            logger.warning(f"Failed to initialize Gemini client: {e}")
            self.gemini_client = None
            self.gemini_available = False
        
        # Track which client to prefer
        self.prefer_groq = True
        self.fallback_count = 0
        
        logger.info(f"Unified LLM Client initialized - Groq: {'✓' if self.groq_available else '✗'}, Gemini: {'✓' if self.gemini_available else '✗'}")
        
        if not (self.groq_available or self.gemini_available):
            logger.error("No LLM clients available! Check API keys.")
    
    @property
    def is_available(self) -> bool:
        """Check if any LLM client is available."""
        return self.groq_available or self.gemini_available
    
    async def generate_async(
        self,
        system_prompt: str,
        user_message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate response with automatic fallback capability.

        Args:
            system_prompt: System instruction for the model
            user_message: User's input message
            conversation_history: Previous conversation messages
            tools: Available tools for function calling
            temperature: Override default temperature
            max_tokens: Override default max tokens

        Returns:
            Dict containing response, usage stats, and metadata
        """
        
        # Track attempts for debugging
        attempts = []
        
        # Try primary client first (Groq if preferred and available)
        if self.prefer_groq and self.groq_available and self.groq_client:
            try:
                logger.debug("Attempting Groq LLM call...")
                result = await self.groq_client.generate_async(
                    system_prompt=system_prompt,
                    user_message=user_message,
                    conversation_history=conversation_history,
                    tools=tools,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                
                # Add metadata about which client was used
                result["llm_client"] = "groq"
                result["fallback_used"] = False
                
                logger.debug("✅ Groq LLM call successful")
                return result
                
            except Exception as e:
                logger.warning(f"Groq LLM call failed: {e}")
                attempts.append(f"Groq failed: {e}")
                self.fallback_count += 1
        
        # Try fallback client (Gemini)
        if self.gemini_available and self.gemini_client:
            try:
                logger.info("🔄 Falling back to Gemini LLM...")
                result = await self.gemini_client.generate_async(
                    system_prompt=system_prompt,
                    user_message=user_message,
                    conversation_history=conversation_history,
                    tools=tools,  # Will be ignored by Gemini but that's ok
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                
                # Add metadata about fallback usage
                result["llm_client"] = "gemini"
                result["fallback_used"] = True
                result["fallback_reason"] = attempts[-1] if attempts else "Primary unavailable"
                
                logger.info("✅ Gemini fallback successful")
                return result
                
            except Exception as e:
                logger.error(f"Gemini fallback also failed: {e}")
                attempts.append(f"Gemini failed: {e}")
        
        # If both clients fail, return a structured error response
        logger.error("🚫 All LLM clients failed!")
        return self._get_error_response(user_message, attempts)
    
    def _get_error_response(self, user_message: str, attempts: List[str]) -> Dict[str, Any]:
        """Generate error response when all clients fail."""
        return {
            "response": f"I apologize, but I'm currently unable to process your request: '{user_message[:100]}...' due to connectivity issues. Please try again in a moment.",
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            },
            "finish_reason": "error",
            "model": "error",
            "timestamp": datetime.utcnow(),
            "tool_calls": [],
            "llm_client": "none",
            "fallback_used": True,
            "error": "All LLM clients failed",
            "attempts": attempts
        }
    
    def get_status(self) -> Dict[str, Any]:
        """Get detailed status of all LLM clients."""
        return {
            "groq": {
                "available": self.groq_available,
                "client": "initialized" if self.groq_client else "failed"
            },
            "gemini": {
                "available": self.gemini_available,
                "client": "initialized" if self.gemini_client else "failed"
            },
            "unified": {
                "available": self.is_available,
                "prefer_groq": self.prefer_groq,
                "fallback_count": self.fallback_count
            }
        }
    
    def reset_preference(self):
        """Reset client preference to default (Groq first)."""
        self.prefer_groq = True
        logger.info("Reset LLM client preference to Groq")
    
    def prefer_gemini(self):
        """Switch to prefer Gemini over Groq."""
        self.prefer_groq = False
        logger.info("Switched LLM client preference to Gemini")


# Global instance for easy import and use
unified_llm_client = UnifiedLLMClient()


# Convenience functions that use the unified client
async def generate_response(
    system_prompt: str,
    user_message: str,
    conversation_history: Optional[List[Dict[str, str]]] = None,
    tools: Optional[List[Dict[str, Any]]] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None
) -> Dict[str, Any]:
    """
    Generate LLM response using unified client with automatic fallback.
    
    This is the main function that should be used throughout the codebase
    instead of calling Groq or Gemini clients directly.
    """
    return await unified_llm_client.generate_async(
        system_prompt=system_prompt,
        user_message=user_message,
        conversation_history=conversation_history,
        tools=tools,
        temperature=temperature,
        max_tokens=max_tokens
    )


async def parse_intent_unified(
    user_instruction: str,
    context: Dict[str, Any]
) -> Dict[str, Any]:
    """Parse user intent using unified LLM with fallback."""
    
    system_prompt = """You are the Main Orchestrator Agent for a robot fleet management system.

Your role:
- Parse user instructions into structured intents
- Coordinate the workflow between specialized agents
- Make high-level decisions about task execution
- Handle edge cases and clarifying questions

Context: You have access to a heterogeneous robot fleet (humanoid, cobots, mobile robots) in a warehouse setting. Parse the user's instruction and create a structured plan.

Guidelines:
- Be precise and specific in your analysis
- Always consider safety constraints
- Identify any ambiguities that need clarification
- Structure your response as JSON when appropriate"""
    
    user_prompt = f"""
    Parse this user instruction: "{user_instruction}"
    
    Context: {context}
    
    Extract and return a JSON object with:
    - intent: main goal/action
    - objects: items mentioned
    - locations: places referenced
    - constraints: any limitations or requirements
    - urgency: low/medium/high
    - confidence: your confidence in this parsing (0.0-1.0)
    """
    
    result = await generate_response(system_prompt, user_prompt)
    
    try:
        import json
        # Try to parse JSON from response
        intent_data = json.loads(result["response"])
        intent_data["raw_instruction"] = user_instruction
        intent_data["llm_client"] = result.get("llm_client", "unknown")
        return intent_data
    except json.JSONDecodeError:
        # Fallback if response isn't valid JSON
        return {
            "intent": "unknown",
            "raw_instruction": user_instruction,
            "raw_response": result["response"],
            "confidence": 0.5,
            "llm_client": result.get("llm_client", "unknown")
        }


# Export main classes and functions
__all__ = [
    "UnifiedLLMClient",
    "unified_llm_client",
    "generate_response",
    "parse_intent_unified"
]