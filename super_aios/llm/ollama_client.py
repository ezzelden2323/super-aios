"""Ollama LLM client for Llama-3 integration."""

from __future__ import annotations

import logging
from typing import Any, Optional

import httpx
from pydantic import BaseModel

logger = logging.getLogger(__name__)

DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "llama3"


class LLMResponse(BaseModel):
    """Response from the LLM."""

    text: str
    model: str
    done: bool = True
    total_duration_ns: int = 0
    prompt_eval_count: int = 0
    eval_count: int = 0


class ConversationMessage(BaseModel):
    """A single message in a conversation."""

    role: str  # "system", "user", "assistant"
    content: str


class OllamaClient:
    """Client for interacting with the Ollama API to run Llama-3 locally.

    Provides text generation, chat, and embedding capabilities
    via a locally-running Ollama server.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_OLLAMA_URL,
        model: str = DEFAULT_MODEL,
        timeout: float = 120.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._system_prompt: Optional[str] = None

    @property
    def model(self) -> str:
        """Return the current model name."""
        return self._model

    def set_system_prompt(self, prompt: str) -> None:
        """Set the system prompt for conversations."""
        self._system_prompt = prompt

    async def generate(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        """Generate a text completion.

        Args:
            prompt: The input prompt.
            temperature: Sampling temperature (0.0-1.0).
            max_tokens: Maximum tokens to generate.

        Returns:
            LLMResponse with the generated text.
        """
        payload: dict[str, Any] = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if self._system_prompt:
            payload["system"] = self._system_prompt

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self._base_url}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()

        return LLMResponse(
            text=data.get("response", ""),
            model=data.get("model", self._model),
            done=data.get("done", True),
            total_duration_ns=data.get("total_duration", 0),
            prompt_eval_count=data.get("prompt_eval_count", 0),
            eval_count=data.get("eval_count", 0),
        )

    async def chat(
        self,
        messages: list[ConversationMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        """Send a multi-turn chat conversation to the model.

        Args:
            messages: List of conversation messages.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens to generate.

        Returns:
            LLMResponse with the assistant's reply.
        """
        msg_dicts = [{"role": m.role, "content": m.content} for m in messages]

        if self._system_prompt and (not msg_dicts or msg_dicts[0]["role"] != "system"):
            msg_dicts.insert(0, {"role": "system", "content": self._system_prompt})

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": msg_dicts,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self._base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()

        message_content = data.get("message", {}).get("content", "")
        return LLMResponse(
            text=message_content,
            model=data.get("model", self._model),
            done=data.get("done", True),
            total_duration_ns=data.get("total_duration", 0),
            prompt_eval_count=data.get("prompt_eval_count", 0),
            eval_count=data.get("eval_count", 0),
        )

    async def embed(self, text: str) -> list[float]:
        """Generate an embedding vector for the given text.

        Args:
            text: The text to embed.

        Returns:
            List of floats representing the embedding vector.
        """
        payload = {
            "model": self._model,
            "prompt": text,
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self._base_url}/api/embeddings", json=payload)
            resp.raise_for_status()
            data = resp.json()

        embedding: list[float] = data.get("embedding", [])
        return embedding

    async def list_models(self) -> list[dict[str, Any]]:
        """List all models available on the Ollama server.

        Returns:
            List of model info dictionaries.
        """
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(f"{self._base_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()

        models: list[dict[str, Any]] = data.get("models", [])
        return models

    async def is_available(self) -> bool:
        """Check if the Ollama server is reachable.

        Returns:
            True if the server responds, False otherwise.
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self._base_url}/api/tags")
                return resp.status_code == 200
        except (httpx.ConnectError, httpx.TimeoutException):
            return False

    async def pull_model(self, model_name: Optional[str] = None) -> bool:
        """Pull a model from the Ollama registry.

        Args:
            model_name: Model to pull. Defaults to the configured model.

        Returns:
            True if pull succeeded.
        """
        name = model_name or self._model
        payload = {"name": name, "stream": False}

        try:
            async with httpx.AsyncClient(timeout=600.0) as client:
                resp = await client.post(f"{self._base_url}/api/pull", json=payload)
                resp.raise_for_status()
                return True
        except (httpx.HTTPStatusError, httpx.ConnectError) as e:
            logger.error("Failed to pull model %s: %s", name, e)
            return False


class SilviaLLM:
    """High-level LLM interface for Silvia agent.

    Wraps OllamaClient with Silvia-specific system prompts and
    conversation management.
    """

    SYSTEM_PROMPT = (
        "You are Silvia, the core AI agent of Super AIOS. "
        "You are an intelligent operating system assistant that can control "
        "system processes, manage files, analyze screen content, and help users "
        "with their computing tasks. You have access to semantic memory, vision, "
        "speech recognition, and OS control capabilities. "
        "Be helpful, precise, and proactive. When the user describes a problem, "
        "suggest concrete actions you can take."
    )

    def __init__(
        self,
        base_url: str = DEFAULT_OLLAMA_URL,
        model: str = DEFAULT_MODEL,
    ) -> None:
        self._client = OllamaClient(base_url=base_url, model=model)
        self._client.set_system_prompt(self.SYSTEM_PROMPT)
        self._history: list[ConversationMessage] = []

    @property
    def client(self) -> OllamaClient:
        """Access the underlying Ollama client."""
        return self._client

    async def think(self, user_input: str, context: str = "") -> str:
        """Process user input through the LLM with optional context.

        Args:
            user_input: The user's message.
            context: Additional context from memory/vision/system.

        Returns:
            The LLM's response text.
        """
        prompt = user_input
        if context:
            prompt = f"Context:\n{context}\n\nUser: {user_input}"

        self._history.append(ConversationMessage(role="user", content=prompt))

        response = await self._client.chat(self._history)
        self._history.append(
            ConversationMessage(role="assistant", content=response.text)
        )

        return response.text

    async def analyze_with_context(
        self,
        query: str,
        memory_results: list[dict[str, Any]],
        system_info: Optional[dict[str, Any]] = None,
    ) -> str:
        """Analyze a query using memory context and system info.

        Args:
            query: The user's question or command.
            memory_results: Relevant results from semantic memory.
            system_info: Optional current system state.

        Returns:
            The LLM's analysis.
        """
        context_parts: list[str] = []

        if memory_results:
            mem_text = "\n".join(
                f"- {r.get('content', '')}" for r in memory_results
            )
            context_parts.append(f"Relevant memories:\n{mem_text}")

        if system_info:
            context_parts.append(f"System state: {system_info}")

        context = "\n\n".join(context_parts)
        return await self.think(query, context=context)

    def clear_history(self) -> None:
        """Clear the conversation history."""
        self._history.clear()

    def get_history(self) -> list[ConversationMessage]:
        """Return the conversation history."""
        return list(self._history)
