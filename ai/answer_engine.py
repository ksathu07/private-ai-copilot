"""Answer engine that coordinates context and AI for responses."""

import logging
import time
from dataclasses import dataclass
from typing import AsyncGenerator, Optional

from .ollama_client import OllamaClient
from .prompt_manager import PromptManager

logger = logging.getLogger(__name__)


@dataclass
class AnswerResult:
    """Result of an answer generation."""
    answer: str
    model_used: str
    response_time_ms: int
    had_screen_context: bool
    had_transcript: bool


class AnswerEngine:
    """Generates answers by combining context and AI."""

    def __init__(self, ollama: OllamaClient, prompt_manager: PromptManager):
        self._ollama = ollama
        self._prompts = prompt_manager

    async def answer(
        self,
        question: str,
        screen_context: str = "",
        transcript_context: str = "",
        image_base64: str | None = None,
        application: str = "unknown",
        model: str = "llama3.2",
        temperature: float = 0.7,
    ) -> AnswerResult:
        """Generate an answer to a question with context."""
        start_time = time.time()

        messages = self._prompts.build_messages(
            user_message=question,
            screen_context=screen_context,
            transcript=transcript_context,
            application=application,
        )

        if image_base64:
            response = await self._ollama.vision(
                messages=messages,
                model=model,
                images=[image_base64],
                temperature=temperature,
            )
        else:
            response = await self._ollama.chat(
                messages=messages,
                model=model,
                temperature=temperature,
            )

        elapsed_ms = int((time.time() - start_time) * 1000)

        return AnswerResult(
            answer=response,
            model_used=model,
            response_time_ms=elapsed_ms,
            had_screen_context=bool(screen_context),
            had_transcript=bool(transcript_context),
        )

    async def answer_stream(
        self,
        question: str,
        screen_context: str = "",
        transcript_context: str = "",
        image_base64: str | None = None,
        application: str = "unknown",
        model: str = "llama3.2",
        temperature: float = 0.7,
    ) -> AsyncGenerator[str, None]:
        """Stream an answer to a question."""
        messages = self._prompts.build_messages(
            user_message=question,
            screen_context=screen_context,
            transcript=transcript_context,
            application=application,
        )

        async for chunk in self._ollama.chat_stream(
            messages=messages,
            model=model,
            images=[image_base64] if image_base64 else None,
            temperature=temperature,
        ):
            yield chunk

    async def answer_question(
        self,
        detected_question: str,
        screen_ocr: str = "",
        application: str = "unknown",
        model: str = "llama3.2",
    ) -> str:
        """Answer a detected question from the screen."""
        prompt = self._prompts.get_question_answer_prompt(
            question=detected_question,
            application=application,
            ocr_text=screen_ocr,
        )

        messages = [
            {"role": "system", "content": self._prompts.get_system_prompt()},
            {"role": "user", "content": prompt},
        ]

        return await self._ollama.chat(messages=messages, model=model)
