"""Ollama client for local LLM inference."""

import json
import logging
import asyncio
from typing import AsyncGenerator, Optional

import aiohttp

logger = logging.getLogger(__name__)


class OllamaClient:
    """Async client for Ollama API."""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url.rstrip("/")
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create the HTTP session."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=300)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def check_connection(self) -> bool:
        """Check if Ollama is running and reachable."""
        try:
            session = await self._get_session()
            async with session.get(f"{self.base_url}/api/tags") as resp:
                return resp.status == 200
        except Exception as e:
            logger.warning("Ollama connection check failed: %s", e)
            return False

    async def list_models(self) -> list[dict]:
        """List available models."""
        try:
            session = await self._get_session()
            async with session.get(f"{self.base_url}/api/tags") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("models", [])
                return []
        except Exception as e:
            logger.error("Failed to list models: %s", e)
            return []

    async def generate(
        self,
        prompt: str,
        model: str = "llama3.2",
        system: str | None = None,
        images: list[str] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """Generate a response from the LLM."""
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})

            return await self.chat(messages, model, images, temperature, max_tokens)
        except Exception as e:
            logger.error("Generation failed: %s", e)
            return f"Error: {e}"

    async def chat(
        self,
        messages: list[dict],
        model: str = "llama3.2",
        images: list[str] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """Chat completion with Ollama."""
        try:
            session = await self._get_session()

            payload = {
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }

            # Add images to the last user message if provided
            if images:
                for msg in reversed(messages):
                    if msg["role"] == "user":
                        msg["images"] = images
                        break

            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("message", {}).get("content", "")
                else:
                    text = await resp.text()
                    logger.error("Ollama chat error %d: %s", resp.status, text)
                    return f"Error: HTTP {resp.status}"
        except Exception as e:
            logger.error("Chat request failed: %s", e)
            return f"Error: {e}"

    async def chat_stream(
        self,
        messages: list[dict],
        model: str = "llama3.2",
        images: list[str] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        """Stream a chat response from Ollama."""
        try:
            session = await self._get_session()

            payload = {
                "model": model,
                "messages": messages,
                "stream": True,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }

            if images:
                for msg in reversed(messages):
                    if msg["role"] == "user":
                        msg["images"] = images
                        break

            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    logger.error("Ollama stream error %d: %s", resp.status, text)
                    yield f"Error: HTTP {resp.status}"
                    return

                async for line in resp.content:
                    line_str = line.decode("utf-8").strip()
                    if not line_str:
                        continue
                    try:
                        chunk = json.loads(line_str)
                        content = chunk.get("message", {}).get("content", "")
                        if content:
                            yield content
                        if chunk.get("done", False):
                            return
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            logger.error("Stream request failed: %s", e)
            yield f"Error: {e}"

    async def vision(
        self,
        messages: list[dict],
        model: str = "llava",
        images: list[str] = [],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """Send a request with images to a vision model."""
        for msg in messages:
            if msg["role"] == "user":
                msg["images"] = images
                break
        return await self.chat(messages, model, temperature=temperature, max_tokens=max_tokens)

    async def close(self) -> None:
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
