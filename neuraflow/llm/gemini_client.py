"""
Google Gemini API Client with Latest Vision Capabilities

Enhanced Gemini client utilizing the latest Google Generative AI features:
- Gemini Pro Vision for multimodal analysis
- Advanced safety filters
- Structured output generation
- Real-time image analysis
"""

import asyncio
import json
import logging
import os
import random
import base64
from io import BytesIO
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from datetime import datetime

import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
from PIL import Image


logger = logging.getLogger(__name__)


@dataclass
class GeminiConfig:
    """Configuration for Gemini client."""
    api_key: str
    model: str = "gemini-2.5-flash"  # Use latest available Gemini model
    max_output_tokens: int = 2048
    temperature: float = 0.7
    top_p: float = 0.8
    top_k: int = 40
    safety_threshold: HarmBlockThreshold = HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
    max_retries: int = 3
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: int = 60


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


class GeminiClient:
    """Enhanced Gemini client with vision capabilities."""
    
    def __init__(self, config: Optional[GeminiConfig] = None):
        # Load environment variables
        from dotenv import load_dotenv
        load_dotenv()
        
        self.config = config or GeminiConfig(
            api_key=os.getenv("GEMINI_API_KEY", "")
        )
        
        self.is_available = bool(self.config.api_key)
        
        if not self.is_available:
            logger.warning("GEMINI_API_KEY not configured - Gemini client will use fallback mode")
            self.model = None
            return
        
        try:
            # Configure the client
            genai.configure(api_key=self.config.api_key)
            
            # Initialize model
            self.model = genai.GenerativeModel(
                model_name=self.config.model,
                generation_config=genai.GenerationConfig(
                    max_output_tokens=self.config.max_output_tokens,
                    temperature=self.config.temperature,
                    top_p=self.config.top_p,
                    top_k=self.config.top_k
                ),
                safety_settings={
                    HarmCategory.HARM_CATEGORY_HARASSMENT: self.config.safety_threshold,
                    HarmCategory.HARM_CATEGORY_HATE_SPEECH: self.config.safety_threshold,
                    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: self.config.safety_threshold,
                    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: self.config.safety_threshold,
                }
            )
            
            # Circuit breaker
            self.circuit_breaker = CircuitBreaker(
                threshold=self.config.circuit_breaker_threshold,
                timeout=self.config.circuit_breaker_timeout
            )

            logger.info(f"Initialized Gemini client with model: {self.config.model}")
        except Exception as e:
            logger.warning(f"Failed to initialize Gemini client: {e}")
            self.is_available = False
            self.model = None

    async def _retry_with_backoff(self, func, *args, **kwargs):
        """Execute function with exponential backoff and jitter."""
        max_attempts = self.config.max_retries
        base_delay = 1.0

        for attempt in range(max_attempts):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if attempt == max_attempts - 1:
                    raise

                # Exponential backoff with jitter
                delay = base_delay * (2 ** attempt)
                jitter = random.uniform(0, delay * 0.1)
                total_delay = delay + jitter

                logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {total_delay:.2f}s")
                await asyncio.sleep(total_delay)

    async def analyze_image(
        self,
        image: Union[str, bytes, Image.Image],
        prompt: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Analyze image using Gemini Vision with enhanced prompts for robotics.

        Args:
            image: Image as file path, bytes, or PIL Image
            prompt: Analysis prompt
            context: Additional context for analysis

        Returns:
            Analysis results with structured data
        """
        async def _analyze():
            # Prepare image
            if isinstance(image, str):
                # File path
                pil_image = Image.open(image)
            elif isinstance(image, bytes):
                # Bytes data
                pil_image = Image.open(BytesIO(image))
            else:
                # Already PIL Image
                pil_image = image

            # Enhanced prompt for robotics context
            enhanced_prompt = self._enhance_robotics_prompt(prompt, context)

            # Generate content
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.model.generate_content([enhanced_prompt, pil_image])
            )

            return {
                "analysis": response.text,
                "model": self.config.model,
                "timestamp": datetime.utcnow(),
                "prompt_tokens": response.usage_metadata.prompt_token_count if response.usage_metadata else 0,
                "completion_tokens": response.usage_metadata.candidates_token_count if response.usage_metadata else 0,
                "safety_ratings": [
                    {
                        "category": rating.category.name,
                        "probability": rating.probability.name
                    }
                    for rating in response.candidates[0].safety_ratings
                ] if response.candidates else []
            }

        try:
            # Execute with circuit breaker and retry logic
            return await self.circuit_breaker.call(
                self._retry_with_backoff,
                _analyze
            )

        except Exception as e:
            logger.error(f"Gemini vision analysis failed after all retries: {e}")
            raise
    
    def _enhance_robotics_prompt(self, base_prompt: str, context: Optional[Dict[str, Any]]) -> str:
        """Enhance prompt with robotics-specific context."""
        robotics_context = """
        You are analyzing images for a robotic warehouse system. Focus on:
        - Object detection and identification
        - Spatial relationships and distances
        - Safety hazards or obstacles
        - Machine/equipment status indicators
        - Human presence and activities
        - Environmental conditions
        
        Provide structured, actionable information for robot navigation and task execution.
        """
        
        enhanced = f"{robotics_context}\n\n{base_prompt}"
        
        if context:
            enhanced += f"\n\nAdditional Context: {json.dumps(context, indent=2)}"
        
        return enhanced
    
    def _get_fallback_response(self, user_message: str) -> Dict[str, Any]:
        """Provide fallback response when Gemini API is not available."""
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
        Generate response asynchronously compatible with Groq client interface.

        Args:
            system_prompt: System instruction for the model
            user_message: User's input message
            conversation_history: Previous conversation messages
            tools: Available tools (not currently supported by Gemini)
            temperature: Override default temperature
            max_tokens: Override default max tokens

        Returns:
            Dict containing response, usage stats, and tool calls if any
        """
        # Return fallback if not available
        if not self.is_available:
            return self._get_fallback_response(user_message)

        async def _make_api_call():
            # Prepare the conversation
            conversation = system_prompt + "\n\n"
            
            # Add conversation history if provided
            if conversation_history:
                for msg in conversation_history:
                    role = msg.get("role", "user")
                    content = msg.get("content", "")
                    conversation += f"{role.title()}: {content}\n"
            
            # Add current user message
            conversation += f"User: {user_message}\nAssistant:"
            
            # Generate response
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.model.generate_content(
                    conversation,
                    generation_config=genai.GenerationConfig(
                        max_output_tokens=max_tokens or self.config.max_output_tokens,
                        temperature=temperature or self.config.temperature,
                        top_p=self.config.top_p,
                        top_k=self.config.top_k
                    )
                )
            )

            result = {
                "response": response.text,
                "usage": {
                    "prompt_tokens": response.usage_metadata.prompt_token_count if response.usage_metadata else 0,
                    "completion_tokens": response.usage_metadata.candidates_token_count if response.usage_metadata else 0,
                    "total_tokens": (response.usage_metadata.prompt_token_count + response.usage_metadata.candidates_token_count) if response.usage_metadata else 0
                },
                "finish_reason": "stop",
                "model": self.config.model,
                "timestamp": datetime.utcnow(),
                "tool_calls": []  # Gemini doesn't support tool calls in the same way
            }

            logger.debug(f"Gemini API call successful: {result['usage']['total_tokens']} tokens")
            return result

        try:
            # Execute with circuit breaker and retry logic
            return await self.circuit_breaker.call(
                self._retry_with_backoff,
                _make_api_call
            )

        except Exception as e:
            logger.error(f"Gemini API call failed after all retries: {e}")
            raise


async def analyze_warehouse_scene(
    image: Union[str, bytes, Image.Image],
    client: Optional[GeminiClient] = None
) -> Dict[str, Any]:
    """Specialized warehouse scene analysis."""
    if not client:
        client = GeminiClient()

    prompt = """
    Analyze this warehouse scene and provide a JSON response with:
    - detected_objects: list of objects with positions and confidence
    - safety_hazards: any safety concerns or obstacles
    - robot_navigability: assessment of paths and clearances
    - human_activity: any people present and their activities
    - equipment_status: status of any visible machinery
    - lighting_conditions: assessment of visibility
    - confidence: overall confidence in analysis (0.0-1.0)
    """

    return await client.analyze_image(image, prompt)


async def detect_label_damage(
    image: Union[str, bytes, Image.Image],
    part_id: str,
    client: Optional[GeminiClient] = None
) -> Dict[str, Any]:
    """Detect label damage for quality inspection."""
    if not client:
        client = GeminiClient()

    prompt = f"""
    Inspect this label on part {part_id} for damage or defects.

    Provide a JSON response with:
    - damage_detected: boolean
    - damage_types: list of damage types (torn, faded, peeling, obscured, etc.)
    - severity: low/medium/high
    - confidence: detection confidence (0.0-1.0)
    - readable: is the label still readable
    - recommendation: pass/fail/manual_inspection
    """

    return await client.analyze_image(image, prompt)


async def analyze_object_for_picking(
    image: Union[str, bytes, Image.Image],
    object_type: str,
    client: Optional[GeminiClient] = None
) -> Dict[str, Any]:
    """Analyze object for robotic picking."""
    if not client:
        client = GeminiClient()

    prompt = f"""
    Analyze this {object_type} for robotic picking.

    Provide a JSON response with:
    - object_detected: boolean
    - position: approximate position in image (x, y as percentage)
    - orientation: object orientation estimate
    - graspable_points: list of suggested grasp locations
    - obstacles: any nearby obstacles or hazards
    - pick_difficulty: easy/medium/hard
    - confidence: overall confidence (0.0-1.0)
    """

    return await client.analyze_image(image, prompt)


async def check_machine_status(
    image: Union[str, bytes, Image.Image],
    machine_type: str,
    client: Optional[GeminiClient] = None
) -> Dict[str, Any]:
    """Check machine status from camera image."""
    if not client:
        client = GeminiClient()

    prompt = f"""
    Analyze this {machine_type} machine to determine its status.

    Provide a JSON response with:
    - machine_running: boolean
    - status_indicators: list of visible indicators (lights, displays, etc.)
    - estimated_status: idle/running/error/maintenance
    - door_open: boolean if applicable
    - safety_ok: boolean indicating if safe to approach
    - confidence: overall confidence (0.0-1.0)
    """

    return await client.analyze_image(image, prompt)


# Export main classes and functions
__all__ = [
    "GeminiClient",
    "GeminiConfig",
    "CircuitBreaker",
    "analyze_warehouse_scene",
    "detect_label_damage",
    "analyze_object_for_picking",
    "check_machine_status"
]
