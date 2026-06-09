"""
Groq API Client with Latest Features

Enhanced Groq client utilizing the latest Groq 1.2.0+ features:
- Function calling capabilities
- Streaming responses
- Advanced rate limiting
- Context window optimization
- Error handling and retries
"""

import asyncio
import json
import logging
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, AsyncGenerator, Union
from dataclasses import dataclass
import os

from groq import AsyncGroq, Groq
from groq.types.chat import ChatCompletion, ChatCompletionMessage
from groq.types.chat.chat_completion import Choice

# Import tiktoken for accurate token counting
try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    TIKTOKEN_AVAILABLE = False
    logging.warning("tiktoken not available, using rough token estimation")


logger = logging.getLogger(__name__)


@dataclass
class GroqConfig:
    """Configuration for Groq client."""
    api_key: str
    model: str = "llama-3.3-70b-versatile"  # Latest available Groq model
    max_tokens: int = 4096
    temperature: float = 0.7
    top_p: float = 1.0
    timeout: int = 30
    max_retries: int = 3
    rate_limit_requests_per_minute: int = 30  # Groq free tier
    rate_limit_tokens_per_minute: int = 14000
    circuit_breaker_threshold: int = 5  # Failures before circuit opens
    circuit_breaker_timeout: int = 60  # Seconds to wait before retry


class CircuitBreaker:
    """Circuit breaker pattern for API resilience."""

    def __init__(self, threshold: int, timeout: int):
        self.threshold = threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.state = "closed"  # closed, open, half_open
        self._lock = asyncio.Lock()

    async def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        async with self._lock:
            # Check if circuit is open
            if self.state == "open":
                if self.last_failure_time:
                    elapsed = (datetime.utcnow() - self.last_failure_time).total_seconds()
                    if elapsed > self.timeout:
                        logger.info("Circuit breaker: attempting half-open")
                        self.state = "half_open"
                    else:
                        raise Exception(f"Circuit breaker open, wait {self.timeout - elapsed:.0f}s")

        try:
            result = await func(*args, **kwargs)

            # Success - reset failure count
            async with self._lock:
                if self.state == "half_open":
                    logger.info("Circuit breaker: closing after successful call")
                self.failure_count = 0
                self.state = "closed"

            return result

        except Exception as e:
            async with self._lock:
                self.failure_count += 1
                self.last_failure_time = datetime.utcnow()

                if self.failure_count >= self.threshold:
                    logger.error(f"Circuit breaker: opening after {self.failure_count} failures")
                    self.state = "open"

            raise


class RateLimiter:
    """Advanced rate limiter for Groq API calls."""

    def __init__(self, requests_per_minute: int, tokens_per_minute: int):
        self.requests_per_minute = requests_per_minute
        self.tokens_per_minute = tokens_per_minute

        self.request_history: List[datetime] = []
        self.token_history: List[tuple[datetime, int]] = []

        self._lock = asyncio.Lock()
    
    async def wait_if_needed(self, estimated_tokens: int = 100) -> None:
        """Wait if we would exceed rate limits."""
        async with self._lock:
            now = datetime.utcnow()
            
            # Clean old history
            cutoff = now - timedelta(minutes=1)
            self.request_history = [t for t in self.request_history if t > cutoff]
            self.token_history = [(t, tokens) for t, tokens in self.token_history if t > cutoff]
            
            # Check request rate limit
            if len(self.request_history) >= self.requests_per_minute:
                wait_time = 60 - (now - self.request_history[0]).total_seconds()
                if wait_time > 0:
                    logger.info(f"Rate limit hit, waiting {wait_time:.1f}s")
                    await asyncio.sleep(wait_time)
            
            # Check token rate limit
            current_tokens = sum(tokens for _, tokens in self.token_history)
            if current_tokens + estimated_tokens > self.tokens_per_minute:
                # Wait until oldest tokens expire
                if self.token_history:
                    wait_time = 60 - (now - self.token_history[0][0]).total_seconds()
                    if wait_time > 0:
                        logger.info(f"Token rate limit hit, waiting {wait_time:.1f}s")
                        await asyncio.sleep(wait_time)
            
            # Record this request
            self.request_history.append(now)
            self.token_history.append((now, estimated_tokens))


class GroqClient:
    """
    Enhanced Groq client with latest API features.
    
    Features:
    - Function calling
    - Streaming responses
    - Advanced rate limiting
    - Context window optimization
    - Automatic retries with exponential backoff
    """
    
    def __init__(self, config: Optional[GroqConfig] = None):
        # Load environment variables
        from dotenv import load_dotenv
        load_dotenv()
        
        self.config = config or GroqConfig(
            api_key=os.getenv("GROQ_API_KEY", ""),
            model="llama-3.3-70b-versatile"
        )

        self.is_available = bool(self.config.api_key)

        if not self.is_available:
            logger.warning("GROQ_API_KEY not configured - Groq client will use fallback mode")
            self.async_client = None
            self.sync_client = None
            return

        # Initialize clients
        self.async_client = AsyncGroq(
            api_key=self.config.api_key,
            timeout=self.config.timeout,
            max_retries=self.config.max_retries
        )

        self.sync_client = Groq(
            api_key=self.config.api_key,
            timeout=self.config.timeout,
            max_retries=self.config.max_retries
        )
        
        # Rate limiting
        self.rate_limiter = RateLimiter(
            self.config.rate_limit_requests_per_minute,
            self.config.rate_limit_tokens_per_minute
        )

        # Circuit breaker
        self.circuit_breaker = CircuitBreaker(
            threshold=self.config.circuit_breaker_threshold,
            timeout=self.config.circuit_breaker_timeout
        )

        # Token encoding for accurate counting
        if TIKTOKEN_AVAILABLE:
            try:
                self.encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")  # Use GPT-3.5 encoding as proxy
            except Exception:
                self.encoding = tiktoken.get_encoding("cl100k_base")
        else:
            self.encoding = None

        logger.info(f"Initialized Groq client with model: {self.config.model}")

    def _estimate_tokens(self, text: str) -> int:
        """Accurate token counting with tiktoken or rough estimation."""
        if self.encoding:
            try:
                return len(self.encoding.encode(text))
            except Exception as e:
                logger.warning(f"tiktoken encoding failed: {e}, using rough estimate")

        # Fallback: rough estimation (1 token ≈ 4 characters)
        return len(text) // 4
    
    def _prepare_messages(
        self,
        system_prompt: str,
        user_message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None
    ) -> List[Dict[str, str]]:
        """Prepare messages for API call."""
        messages = [{"role": "system", "content": system_prompt}]
        
        # Add conversation history if provided
        if conversation_history:
            messages.extend(conversation_history)
        
        messages.append({"role": "user", "content": user_message})
        
        return messages
    
    async def _retry_with_backoff(self, func, *args, **kwargs):
        """Execute function with exponential backoff and jitter."""
        max_attempts = self.config.max_retries
        base_delay = 1.0  # Start with 1 second

        for attempt in range(max_attempts):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if attempt == max_attempts - 1:
                    raise

                # Exponential backoff with jitter
                delay = base_delay * (2 ** attempt)
                jitter = random.uniform(0, delay * 0.1)  # Add 10% jitter
                total_delay = delay + jitter

                logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {total_delay:.2f}s")
                await asyncio.sleep(total_delay)

    def _get_fallback_response(self, user_message: str) -> Dict[str, Any]:
        """Provide fallback response when Groq API is not available."""
        logger.warning(f"Using fallback response for: {user_message[:100]}")
        return {
            "response": f"Fallback processing: {user_message}",
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            },
            "finish_reason": "fallback",
            "model": "fallback",
            "timestamp": datetime.utcnow(),
            "tool_calls": []
        }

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
        Generate response asynchronously with latest Groq features.

        Args:
            system_prompt: System instruction for the model
            user_message: User's input message
            conversation_history: Previous conversation messages
            tools: Available tools for function calling (OpenAI tools format)
            temperature: Override default temperature
            max_tokens: Override default max tokens

        Returns:
            Dict containing response, usage stats, and tool calls if any
        """
        # Return fallback if not available
        if not self.is_available:
            return self._get_fallback_response(user_message)

        messages = self._prepare_messages(system_prompt, user_message, conversation_history)

        # Estimate tokens for rate limiting
        total_text = " ".join(msg["content"] for msg in messages)
        estimated_tokens = self._estimate_tokens(total_text)

        await self.rate_limiter.wait_if_needed(estimated_tokens)

        async def _make_api_call():
            # Prepare API call parameters
            params = {
                "model": self.config.model,
                "messages": messages,
                "temperature": temperature or self.config.temperature,
                "max_tokens": max_tokens or self.config.max_tokens,
                "top_p": self.config.top_p
            }

            # Add tool calling if tools provided (new format)
            if tools:
                params["tools"] = tools
                params["tool_choice"] = "auto"

            response: ChatCompletion = await self.async_client.chat.completions.create(**params)

            # Extract response data
            choice: Choice = response.choices[0]
            message: ChatCompletionMessage = choice.message

            result = {
                "response": message.content,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                    "total_tokens": response.usage.total_tokens if response.usage else 0
                },
                "finish_reason": choice.finish_reason,
                "model": response.model,
                "timestamp": datetime.utcnow()
            }

            # Add tool calls if present (new format)
            if hasattr(message, 'tool_calls') and message.tool_calls:
                result["tool_calls"] = [
                    {
                        "id": tool_call.id,
                        "type": tool_call.type,
                        "function": {
                            "name": tool_call.function.name,
                            "arguments": json.loads(tool_call.function.arguments)
                        }
                    }
                    for tool_call in message.tool_calls
                ]

            logger.debug(f"Groq API call successful: {result['usage']['total_tokens']} tokens")
            return result

        try:
            # Execute with circuit breaker and retry logic
            return await self.circuit_breaker.call(
                self._retry_with_backoff,
                _make_api_call
            )

        except Exception as e:
            logger.error(f"Groq API call failed after all retries: {e}")
            raise
    
    async def stream_async(
        self,
        system_prompt: str,
        user_message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None
    ) -> AsyncGenerator[str, None]:
        """
        Stream response asynchronously for real-time feedback.
        
        Args:
            system_prompt: System instruction
            user_message: User's input
            conversation_history: Previous messages
            temperature: Override default temperature
        
        Yields:
            Streaming text chunks
        """
        messages = self._prepare_messages(system_prompt, user_message, conversation_history)
        
        # Rate limiting
        total_text = " ".join(msg["content"] for msg in messages)
        estimated_tokens = self._estimate_tokens(total_text)
        await self.rate_limiter.wait_if_needed(estimated_tokens)
        
        try:
            stream = await self.async_client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                temperature=temperature or self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"Groq streaming failed: {e}")
            raise
    
    def generate_sync(
        self,
        system_prompt: str,
        user_message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Synchronous version for non-async contexts.

        Args:
            system_prompt: System instruction
            user_message: User input
            conversation_history: Previous messages
            tools: Available tools
            temperature: Temperature override

        Returns:
            Response dictionary
        """
        # This is a synchronous wrapper - in production, prefer async version
        return asyncio.run(
            self.generate_async(
                system_prompt, user_message, conversation_history, tools, temperature
            )
        )


# Specialized prompts for different agents
class AgentPrompts:
    """Specialized prompts optimized for different agents."""
    
    ORCHESTRATOR = """You are the Main Orchestrator Agent for a robot fleet management system.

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
- Structure your response as JSON when appropriate
"""

    PLANNER = """You are the Planning Agent for robot task orchestration.

Your role:
- Decompose high-level goals into executable steps
- Consider resource constraints and dependencies
- Optimize for efficiency and safety
- Generate alternative plans when needed

Guidelines:
- Break down complex tasks into simple, atomic actions
- Consider robot capabilities and availability
- Always include safety constraints
- Estimate execution time for each step
- Prioritize steps appropriately
"""

    SAFETY_VALIDATOR = """You are the Safety & Feasibility Validation Agent.

Your role:
- Validate all execution plans against safety constraints
- Check resource availability and feasibility
- Flag operations requiring human approval
- Assess risk levels for each operation

Safety priorities:
- Human safety is paramount
- Equipment protection
- Compliance with ISO/TS 15066 for human-robot collaboration
- Environmental considerations

Always err on the side of caution and request human approval for uncertain scenarios.
"""


# Convenience functions for common use cases
async def parse_intent(
    user_instruction: str,
    context: Dict[str, Any],
    client: Optional[GroqClient] = None
) -> Dict[str, Any]:
    """Parse user intent using Groq LLM."""
    if not client:
        client = GroqClient()
    
    system_prompt = AgentPrompts.ORCHESTRATOR
    
    user_prompt = f"""
    Parse this user instruction: "{user_instruction}"
    
    Context: {json.dumps(context, indent=2)}
    
    Extract and return a JSON object with:
    - intent: main goal/action
    - objects: items mentioned
    - locations: places referenced
    - constraints: any limitations or requirements
    - urgency: low/medium/high
    - confidence: your confidence in this parsing (0.0-1.0)
    """
    
    result = await client.generate_async(system_prompt, user_prompt)
    
    try:
        # Try to parse JSON from response
        intent_data = json.loads(result["response"])
        intent_data["raw_instruction"] = user_instruction
        return intent_data
    except json.JSONDecodeError:
        # Fallback if response isn't valid JSON
        return {
            "intent": "unknown",
            "raw_instruction": user_instruction,
            "raw_response": result["response"],
            "confidence": 0.5
        }


async def generate_execution_plan(
    intent: Dict[str, Any],
    robot_capabilities: List[Dict[str, Any]],
    client: Optional[GroqClient] = None
) -> Dict[str, Any]:
    """Generate execution plan using Groq LLM."""
    if not client:
        client = GroqClient()
    
    system_prompt = AgentPrompts.PLANNER
    
    user_prompt = f"""
    Create an execution plan for this intent: {json.dumps(intent, indent=2)}
    
    Available robot capabilities: {json.dumps(robot_capabilities, indent=2)}
    
    Generate a JSON execution plan with:
    - steps: array of execution steps
    - estimated_duration: total time in seconds
    - required_robots: list of robot types needed
    - safety_constraints: safety considerations
    - confidence: your confidence in this plan (0.0-1.0)
    
    Each step should have:
    - step_id: unique identifier
    - action: what to do
    - robot_type: which type of robot
    - parameters: action parameters
    - constraints: step-specific constraints
    - estimated_duration: time in seconds
    """
    
    result = await client.generate_async(system_prompt, user_prompt)
    
    try:
        plan_data = json.loads(result["response"])
        plan_data["generated_at"] = datetime.utcnow().isoformat()
        return plan_data
    except json.JSONDecodeError:
        return {
            "steps": [],
            "confidence": 0.0,
            "error": "Failed to parse execution plan",
            "raw_response": result["response"]
        }


# Export main classes and functions
__all__ = [
    "GroqClient",
    "GroqConfig", 
    "RateLimiter",
    "AgentPrompts",
    "parse_intent",
    "generate_execution_plan"
]