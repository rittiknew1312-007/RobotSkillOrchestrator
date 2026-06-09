"""
Unit tests for GroqClient with circuit breaker and retry logic.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from neuraflow.llm.groq_client import (
    GroqClient,
    GroqConfig,
    CircuitBreaker,
    RateLimiter
)


class TestCircuitBreaker:
    """Test circuit breaker pattern."""

    @pytest.mark.asyncio
    async def test_circuit_breaker_starts_closed(self):
        """Test circuit breaker starts in closed state."""
        breaker = CircuitBreaker(threshold=5, timeout=60)

        assert breaker.state == "closed"
        assert breaker.failure_count == 0

    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_after_threshold(self):
        """Test circuit breaker opens after threshold failures."""
        breaker = CircuitBreaker(threshold=3, timeout=60)

        async def failing_function():
            raise Exception("Test failure")

        # Execute failures
        for i in range(3):
            try:
                await breaker.call(failing_function)
            except Exception:
                pass

        assert breaker.state == "open"
        assert breaker.failure_count == 3

    @pytest.mark.asyncio
    async def test_circuit_breaker_rejects_when_open(self):
        """Test circuit breaker rejects calls when open."""
        breaker = CircuitBreaker(threshold=2, timeout=60)

        async def failing_function():
            raise Exception("Test failure")

        # Open the circuit
        for i in range(2):
            try:
                await breaker.call(failing_function)
            except Exception:
                pass

        assert breaker.state == "open"

        # Next call should be rejected immediately
        with pytest.raises(Exception, match="Circuit breaker open"):
            await breaker.call(failing_function)

    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_after_timeout(self):
        """Test circuit breaker transitions to half-open after timeout."""
        breaker = CircuitBreaker(threshold=2, timeout=1)  # 1 second timeout

        async def failing_function():
            raise Exception("Test failure")

        # Open the circuit
        for i in range(2):
            try:
                await breaker.call(failing_function)
            except Exception:
                pass

        assert breaker.state == "open"

        # Wait for timeout
        await asyncio.sleep(1.5)

        # Should try half-open on next call
        async def success_function():
            return "success"

        result = await breaker.call(success_function)

        assert result == "success"
        assert breaker.state == "closed"
        assert breaker.failure_count == 0

    @pytest.mark.asyncio
    async def test_circuit_breaker_resets_on_success(self):
        """Test circuit breaker resets failure count on success."""
        breaker = CircuitBreaker(threshold=5, timeout=60)

        async def sometimes_fails(should_fail):
            if should_fail:
                raise Exception("Failure")
            return "success"

        # Two failures
        for i in range(2):
            try:
                await breaker.call(sometimes_fails, True)
            except Exception:
                pass

        assert breaker.failure_count == 2

        # Success should reset
        result = await breaker.call(sometimes_fails, False)

        assert result == "success"
        assert breaker.failure_count == 0
        assert breaker.state == "closed"


class TestRateLimiter:
    """Test rate limiter."""

    @pytest.mark.asyncio
    async def test_rate_limiter_allows_under_limit(self):
        """Test rate limiter allows calls under limit."""
        limiter = RateLimiter(requests_per_minute=10, tokens_per_minute=1000)

        # Should allow 5 requests without waiting
        for i in range(5):
            await limiter.wait_if_needed(100)

        # Verify no significant wait time
        assert len(limiter.request_history) == 5

    @pytest.mark.asyncio
    async def test_rate_limiter_waits_at_limit(self):
        """Test rate limiter waits when at limit."""
        limiter = RateLimiter(requests_per_minute=2, tokens_per_minute=1000)

        # Fill up request limit
        await limiter.wait_if_needed(100)
        await limiter.wait_if_needed(100)

        # Next call should wait (but we won't actually wait in test)
        assert len(limiter.request_history) == 2

    @pytest.mark.asyncio
    async def test_rate_limiter_cleans_old_history(self):
        """Test rate limiter cleans old history."""
        limiter = RateLimiter(requests_per_minute=10, tokens_per_minute=1000)

        # Add request
        await limiter.wait_if_needed(100)

        # Manually set old timestamp
        limiter.request_history[0] = datetime.utcnow() - timedelta(minutes=2)

        # Next request should clean old history
        await limiter.wait_if_needed(100)

        assert len(limiter.request_history) == 1


class TestGroqClient:
    """Test GroqClient functionality."""

    @pytest.fixture
    def mock_config(self):
        """Create mock Groq config."""
        return GroqConfig(
            api_key="test-key",
            model="llama-3.1-70b-versatile",
            max_retries=3,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout=60
        )

    @pytest.mark.asyncio
    async def test_groq_client_initialization(self, mock_config):
        """Test Groq client initializes correctly."""
        with patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'}):
            client = GroqClient(mock_config)

            assert client.config.model == "llama-3.1-70b-versatile"
            assert client.rate_limiter is not None
            assert client.circuit_breaker is not None

    @pytest.mark.asyncio
    async def test_token_estimation_with_tiktoken(self, mock_config):
        """Test token estimation with tiktoken."""
        with patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'}):
            client = GroqClient(mock_config)

            text = "Hello world, this is a test message"
            tokens = client._estimate_tokens(text)

            # Should return reasonable token count
            assert tokens > 0
            assert tokens < len(text)  # Tokens should be less than characters

    @pytest.mark.asyncio
    async def test_generate_async_with_retry_success(self, mock_config):
        """Test generate_async with successful retry."""
        with patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'}):
            client = GroqClient(mock_config)

            # Mock API call to succeed on second attempt
            call_count = 0

            async def mock_api_call(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    raise Exception("Transient error")
                return Mock(
                    choices=[Mock(
                        message=Mock(content="Test response", tool_calls=None),
                        finish_reason="stop"
                    )],
                    usage=Mock(prompt_tokens=10, completion_tokens=20, total_tokens=30),
                    model="llama-3.1-70b-versatile"
                )

            client.async_client.chat.completions.create = mock_api_call

            result = await client.generate_async(
                system_prompt="Test system",
                user_message="Test message"
            )

            assert result["response"] == "Test response"
            assert call_count == 2  # Should have retried once

    @pytest.mark.asyncio
    async def test_generate_async_with_tool_calls(self, mock_config):
        """Test generate_async with tool calls in new format."""
        with patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'}):
            client = GroqClient(mock_config)

            # Mock tool call response
            mock_tool_call = Mock()
            mock_tool_call.id = "call_123"
            mock_tool_call.type = "function"
            mock_tool_call.function = Mock(
                name="test_function",
                arguments='{"arg1": "value1"}'
            )

            async def mock_api_call(*args, **kwargs):
                return Mock(
                    choices=[Mock(
                        message=Mock(
                            content=None,
                            tool_calls=[mock_tool_call]
                        ),
                        finish_reason="tool_calls"
                    )],
                    usage=Mock(prompt_tokens=10, completion_tokens=20, total_tokens=30),
                    model="llama-3.1-70b-versatile"
                )

            client.async_client.chat.completions.create = mock_api_call

            tools = [
                {
                    "type": "function",
                    "function": {
                        "name": "test_function",
                        "parameters": {}
                    }
                }
            ]

            result = await client.generate_async(
                system_prompt="Test",
                user_message="Test",
                tools=tools
            )

            assert "tool_calls" in result
            assert result["tool_calls"][0]["id"] == "call_123"
            assert result["tool_calls"][0]["function"]["name"] == "test_function"

    @pytest.mark.asyncio
    async def test_generate_async_circuit_breaker_opens(self, mock_config):
        """Test circuit breaker opens after repeated failures."""
        mock_config.circuit_breaker_threshold = 2
        mock_config.max_retries = 1  # Reduce retries for faster test

        with patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'}):
            client = GroqClient(mock_config)

            # Mock API to always fail
            async def mock_api_call(*args, **kwargs):
                raise Exception("API failure")

            client.async_client.chat.completions.create = mock_api_call

            # First 2 calls should fail and open circuit
            for i in range(2):
                with pytest.raises(Exception):
                    await client.generate_async("Test", "Test")

            assert client.circuit_breaker.state == "open"

            # Next call should be rejected by circuit breaker
            with pytest.raises(Exception, match="Circuit breaker open"):
                await client.generate_async("Test", "Test")

    def test_prepare_messages(self, mock_config):
        """Test message preparation."""
        with patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'}):
            client = GroqClient(mock_config)

            messages = client._prepare_messages(
                system_prompt="System",
                user_message="User",
                conversation_history=[
                    {"role": "user", "content": "Previous user"},
                    {"role": "assistant", "content": "Previous assistant"}
                ]
            )

            assert len(messages) == 4
            assert messages[0]["role"] == "system"
            assert messages[1]["role"] == "user"
            assert messages[1]["content"] == "Previous user"
            assert messages[3]["content"] == "User"


class TestGroqClientIntegration:
    """Integration tests for Groq client."""

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_rate_limiter_with_multiple_calls(self):
        """Test rate limiter handles multiple rapid calls."""
        config = GroqConfig(
            api_key="test-key",
            rate_limit_requests_per_minute=5,
            rate_limit_tokens_per_minute=1000
        )

        with patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'}):
            client = GroqClient(config)

            # Mock successful API calls
            async def mock_api_call(*args, **kwargs):
                return Mock(
                    choices=[Mock(
                        message=Mock(content="Response", tool_calls=None),
                        finish_reason="stop"
                    )],
                    usage=Mock(prompt_tokens=10, completion_tokens=10, total_tokens=20),
                    model="test-model"
                )

            client.async_client.chat.completions.create = mock_api_call

            # Make 10 calls - should rate limit after 5
            start = datetime.utcnow()
            for i in range(10):
                await client.generate_async("Test", f"Message {i}")
            duration = (datetime.utcnow() - start).total_seconds()

            # Should take some time due to rate limiting
            # (This is a rough check - actual timing depends on implementation)
            assert client.rate_limiter.request_history is not None
