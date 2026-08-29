"""Prompt management for AI interactions."""

import logging

logger = logging.getLogger(__name__)


class PromptManager:
    """Manages system prompts and templates."""

    SYSTEM_PROMPT = """You are a helpful AI assistant running locally on the user's computer.
You help answer questions about what's on their screen and what they're hearing.
You are concise, accurate, and helpful.

Rules:
- Be direct and concise
- If you see a question on screen, answer it clearly
- If the user asks "what does this mean?", refer to the current screen context
- If the user asks "what was said?", refer to recent transcripts
- Format code in markdown code blocks
- Never generate harmful content
- Never access files beyond what's shown on screen"""

    SCREEN_CONTEXT_TEMPLATE = """CURRENT SCREEN CONTEXT:
Application: {application}
Window Title: {title}
Screen Text (OCR):
{ocr_text}

RECENT TRANSCRIPT:
{transcript}

USER QUESTION: {question}

Please answer the question based on the available context."""

    QUESTION_ANSWER_TEMPLATE = """A question has been detected on the screen:

Question: {question}

Screen Context:
Application: {application}
Text visible on screen: {ocr_text}

Please provide a clear, helpful answer to this question."""

    def get_system_prompt(self) -> str:
        """Get the system prompt."""
        return self.SYSTEM_PROMPT

    def get_screen_query_prompt(
        self,
        question: str,
        application: str = "unknown",
        ocr_text: str = "",
        transcript: str = "",
    ) -> str:
        """Build a prompt for a screen-related query."""
        return self.SCREEN_CONTEXT_TEMPLATE.format(
            question=question,
            application=application,
            title="",
            ocr_text=ocr_text[:3000] if ocr_text else "(No text detected)",
            transcript=transcript[:1000] if transcript else "(No recent transcript)",
        )

    def get_question_answer_prompt(
        self,
        question: str,
        application: str = "unknown",
        ocr_text: str = "",
    ) -> str:
        """Build a prompt to answer a detected question."""
        return self.QUESTION_ANSWER_TEMPLATE.format(
            question=question,
            application=application,
            ocr_text=ocr_text[:3000] if ocr_text else "(No text detected)",
        )

    def build_messages(
        self,
        user_message: str,
        screen_context: str = "",
        transcript: str = "",
        application: str = "unknown",
    ) -> list[dict]:
        """Build a complete message list for Ollama."""
        context_parts = []
        if application and application != "unknown":
            context_parts.append(f"Current application: {application}")
        if screen_context:
            context_parts.append(f"Screen text: {screen_context[:2000]}")
        if transcript:
            context_parts.append(f"Recent transcript: {transcript[:1000]}")

        if context_parts:
            context_str = "\n".join(context_parts)
            user_content = f"Context:\n{context_str}\n\nQuestion: {user_message}"
        else:
            user_content = user_message

        return [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]
