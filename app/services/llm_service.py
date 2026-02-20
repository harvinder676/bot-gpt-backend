"""
LLM integration service for BOT GPT.
Supports multiple LLM providers: Groq, OpenAI, Ollama.
"""

import time
from abc import ABC, abstractmethod
from typing import Any, List, Optional

import httpx
import google.generativeai as genai
from groq import AsyncGroq
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas import MessageInContext

logger = get_logger(__name__)
settings = get_settings()


class LLMException(Exception):
    """Base exception for LLM errors."""

    def __init__(self, message: str, code: str = "LLM_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class TokenLimitExceeded(LLMException):
    """Exception raised when token limit is exceeded."""

    def __init__(self, message: str):
        super().__init__(message, code="TOKEN_LIMIT_EXCEEDED")


class LLMTimeoutError(LLMException):
    """Exception raised when LLM request times out."""

    def __init__(self, message: str):
        super().__init__(message, code="LLM_TIMEOUT")


class LLMRateLimitError(LLMException):
    """Exception raised when LLM rate limit is hit."""

    def __init__(self, message: str):
        super().__init__(message, code="RATE_LIMIT_EXCEEDED")


class LLMResponse:
    """Response from LLM provider."""

    def __init__(
        self,
        content: str,
        model: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        latency_ms: int = 0,
    ):
        self.content = content
        self.model = model
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.total_tokens = total_tokens
        self.latency_ms = latency_ms


class BaseLLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        messages: List[MessageInContext],
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Generate a response from the LLM."""
        pass

    @abstractmethod
    async def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if provider is healthy."""
        pass


class GroqProvider(BaseLLMProvider):
    """Groq LLM provider implementation."""

    def __init__(self):
        self.client = AsyncGroq(api_key=settings.groq_api_key)
        self.model = settings.groq_model
        self.max_tokens = settings.max_response_tokens

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def generate(
        self,
        messages: List[MessageInContext],
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Generate a response using Groq API."""
        start_time = time.time()

        try:
            # Build messages list
            api_messages = []
            if system_prompt:
                api_messages.append({"role": "system", "content": system_prompt})
            
            for msg in messages:
                api_messages.append({"role": msg.role, "content": msg.content})

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=api_messages,
                max_tokens=max_tokens or self.max_tokens,
                temperature=temperature,
            )

            latency_ms = int((time.time() - start_time) * 1000)

            return LLMResponse(
                content=response.choices[0].message.content,
                model=response.model,
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens,
                latency_ms=latency_ms,
            )

        except Exception as e:
            logger.error("Groq API error", error=str(e))
            if "rate_limit" in str(e).lower():
                raise LLMRateLimitError(f"Groq rate limit exceeded: {e}")
            if "timeout" in str(e).lower():
                raise LLMTimeoutError(f"Groq request timed out: {e}")
            raise LLMException(f"Groq API error: {e}")

    async def count_tokens(self, text: str) -> int:
        """Approximate token count for Groq (using rough estimate)."""
        # Rough estimate: ~4 characters per token
        return len(text) // 4

    async def health_check(self) -> bool:
        """Check if Groq API is accessible."""
        try:
            await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )
            return True
        except Exception as e:
            logger.error("Groq health check failed", error=str(e))
            return False


class OpenAIProvider(BaseLLMProvider):
    """OpenAI LLM provider implementation."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self.max_tokens = settings.max_response_tokens

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def generate(
        self,
        messages: List[MessageInContext],
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Generate a response using OpenAI API."""
        start_time = time.time()

        try:
            # Build messages list
            api_messages = []
            if system_prompt:
                api_messages.append({"role": "system", "content": system_prompt})
            
            for msg in messages:
                api_messages.append({"role": msg.role, "content": msg.content})

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=api_messages,
                max_tokens=max_tokens or self.max_tokens,
                temperature=temperature,
            )

            latency_ms = int((time.time() - start_time) * 1000)

            return LLMResponse(
                content=response.choices[0].message.content,
                model=response.model,
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens,
                latency_ms=latency_ms,
            )

        except Exception as e:
            logger.error("OpenAI API error", error=str(e))
            if "rate_limit" in str(e).lower():
                raise LLMRateLimitError(f"OpenAI rate limit exceeded: {e}")
            if "timeout" in str(e).lower():
                raise LLMTimeoutError(f"OpenAI request timed out: {e}")
            raise LLMException(f"OpenAI API error: {e}")

    async def count_tokens(self, text: str) -> int:
        """Count tokens using tiktoken."""
        try:
            import tiktoken
            encoding = tiktoken.encoding_for_model(self.model)
            return len(encoding.encode(text))
        except Exception:
            # Fallback to rough estimate
            return len(text) // 4

    async def health_check(self) -> bool:
        """Check if OpenAI API is accessible."""
        try:
            await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )
            return True
        except Exception as e:
            logger.error("OpenAI health check failed", error=str(e))
            return False


class OllamaProvider(BaseLLMProvider):
    """Ollama (local) LLM provider implementation."""

    def __init__(self):
        self.base_url = "http://localhost:11434"
        self.model = "llama3"  # Default Ollama model
        self.max_tokens = settings.max_response_tokens
        self.client = httpx.AsyncClient(timeout=120.0)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def generate(
        self,
        messages: List[MessageInContext],
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Generate a response using Ollama API."""
        start_time = time.time()

        try:
            # Build messages list
            api_messages = []
            if system_prompt:
                api_messages.append({"role": "system", "content": system_prompt})
            
            for msg in messages:
                api_messages.append({"role": msg.role, "content": msg.content})

            response = await self.client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": api_messages,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens or self.max_tokens,
                    },
                },
            )
            response.raise_for_status()
            data = response.json()

            latency_ms = int((time.time() - start_time) * 1000)

            # Ollama doesn't provide token counts in the same format
            content = data.get("message", {}).get("content", "")
            
            return LLMResponse(
                content=content,
                model=self.model,
                prompt_tokens=data.get("prompt_eval_count", 0),
                completion_tokens=data.get("eval_count", 0),
                total_tokens=data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
                latency_ms=latency_ms,
            )

        except httpx.TimeoutException:
            raise LLMTimeoutError("Ollama request timed out")
        except Exception as e:
            logger.error("Ollama API error", error=str(e))
            raise LLMException(f"Ollama API error: {e}")

    async def count_tokens(self, text: str) -> int:
        """Approximate token count for Ollama."""
        return len(text) // 4

    async def health_check(self) -> bool:
        """Check if Ollama is running."""
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            return response.status_code == 200
        except Exception as e:
            logger.error("Ollama health check failed", error=str(e))
            return False


class GeminiProvider(BaseLLMProvider):
    """Google Gemini LLM provider implementation."""

    def __init__(self):
        genai.configure(api_key=settings.gemini_api_key)
        self.model_name = settings.gemini_model
        self.model = genai.GenerativeModel(self.model_name)
        self.max_tokens = settings.max_response_tokens

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def generate(
        self,
        messages: List[MessageInContext],
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Generate a response using Google Gemini API."""
        import asyncio
        start_time = time.time()

        try:
            # Build conversation history for Gemini
            history = []
            for msg in messages[:-1]:  # All except the last message
                role = "user" if msg.role == "user" else "model"
                history.append({"role": role, "parts": [msg.content]})

            # Get the last user message
            last_message = messages[-1].content if messages else ""

            # Create chat with history
            chat = self.model.start_chat(history=history)

            # Configure generation
            generation_config = genai.types.GenerationConfig(
                max_output_tokens=max_tokens or self.max_tokens,
                temperature=temperature,
            )

            # Add system instruction if provided
            if system_prompt:
                last_message = f"{system_prompt}\n\n{last_message}"

            # Run synchronous call in thread pool
            response = await asyncio.to_thread(
                chat.send_message,
                last_message,
                generation_config=generation_config,
            )

            latency_ms = int((time.time() - start_time) * 1000)

            # Extract token counts if available
            prompt_tokens = 0
            completion_tokens = 0
            if hasattr(response, 'usage_metadata'):
                prompt_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0)
                completion_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0)

            return LLMResponse(
                content=response.text,
                model=self.model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                latency_ms=latency_ms,
            )

        except Exception as e:
            logger.error("Gemini API error", error=str(e))
            if "rate_limit" in str(e).lower() or "quota" in str(e).lower():
                raise LLMRateLimitError(f"Gemini rate limit exceeded: {e}")
            if "timeout" in str(e).lower():
                raise LLMTimeoutError(f"Gemini request timed out: {e}")
            raise LLMException(f"Gemini API error: {e}")

    async def count_tokens(self, text: str) -> int:
        """Approximate token count for Gemini."""
        # Rough estimate: ~4 characters per token
        return len(text) // 4

    async def health_check(self) -> bool:
        """Check if Gemini API is accessible."""
        import asyncio
        try:
            response = await asyncio.to_thread(
                self.model.generate_content,
                "ping",
                generation_config=genai.types.GenerationConfig(max_output_tokens=1),
            )
            return response.text is not None
        except Exception as e:
            logger.error("Gemini health check failed", error=str(e))
            return False


def get_llm_provider() -> BaseLLMProvider:
    """Get the configured LLM provider."""
    provider_map = {
        "groq": GroqProvider,
        "openai": OpenAIProvider,
        "ollama": OllamaProvider,
        "gemini": GeminiProvider,
    }
    
    provider_class = provider_map.get(settings.llm_provider.lower())
    if not provider_class:
        raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")
    
    return provider_class()
