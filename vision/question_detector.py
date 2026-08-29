"""Question detection from OCR text."""

import re
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class DetectedQuestion:
    """A detected question from text."""
    text: str
    confidence: float
    source: str = "screen"
    pattern_type: str = ""


class QuestionDetector:
    """Detects questions in screen text using pattern matching."""

    # Common question starters
    QUESTION_STARTERS = [
        "what", "why", "how", "which", "when", "where", "who", "whose",
        "explain", "define", "calculate", "find", "determine", "compare",
        "describe", "discuss", "analyze", "evaluate", "identify", "list",
        "name", "give", "state", "write", "show", "prove", "solve",
        "what is", "what are", "what was", "what were", "what does",
        "why is", "why are", "why do", "why does",
        "how does", "how do", "how is", "how are", "how to",
        "which of", "which one",
        "can you", "could you", "would you", "should we",
        "is there", "are there", "do we", "does the",
    ]

    # Numbered question patterns
    NUMBERED_PATTERNS = [
        r"^Question\s*\d+\s*[:.]",
        r"^Q\d+\s*[:.)]",
        r"^\d+\s*[.)]\s*(?:What|Why|How|Which|When|Where|Who|Explain|Define)",
        r"^Problem\s*\d+\s*[:.]",
    ]

    # Multiple choice patterns
    MC_PATTERN = re.compile(
        r"(?:^|\n)\s*([A-D])\s*[.)]\s*.+",
        re.MULTILINE,
    )

    def detect(self, text: str) -> list[DetectedQuestion]:
        """Detect questions in the given text."""
        if not text or not text.strip():
            return []

        questions = []

        # Check for multiple choice FIRST (before individual question detection)
        mc_context = self._detect_multiple_choice_context(text)
        if mc_context:
            questions.extend(mc_context)

        # Check for direct question marks
        question_mark_qs = self._detect_question_marks(text)
        questions.extend(question_mark_qs)

        # Check for question starters
        starter_qs = self._detect_question_starters(text)
        questions.extend(starter_qs)

        # Check for numbered questions
        numbered_qs = self._detect_numbered_questions(text)
        questions.extend(numbered_qs)

        # Deduplicate
        seen = set()
        unique_questions = []
        for q in questions:
            normalized = q.text.strip().lower()
            if normalized not in seen:
                seen.add(normalized)
                unique_questions.append(q)

        return unique_questions

    def _detect_question_marks(self, text: str) -> list[DetectedQuestion]:
        """Detect sentences ending with question marks."""
        questions = []
        # Use regex to find phrases ending with ?
        for match in re.finditer(r'[^.!?\n]+\?', text):
            sentence = match.group(0).strip()
            if len(sentence) > 5:
                confidence = min(0.95, 0.7 + len(sentence) * 0.002)
                questions.append(DetectedQuestion(
                    text=sentence,
                    confidence=confidence,
                    pattern_type="question_mark",
                ))
        return questions

    def _detect_question_starters(self, text: str) -> list[DetectedQuestion]:
        """Detect sentences starting with question words."""
        questions = []
        lines = text.split('\n')

        for line in lines:
            line_lower = line.strip().lower()
            for starter in self.QUESTION_STARTERS:
                if line_lower.startswith(starter):
                    confidence = min(0.9, 0.5 + len(starter) * 0.02)
                    questions.append(DetectedQuestion(
                        text=line.strip(),
                        confidence=confidence,
                        pattern_type="starter",
                    ))
                    break

        return questions

    def _detect_numbered_questions(self, text: str) -> list[DetectedQuestion]:
        """Detect numbered/labeled questions."""
        questions = []
        for pattern in self.NUMBERED_PATTERNS:
            matches = re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE)
            for match in matches:
                # Get the rest of the line
                start = match.start()
                end = text.find('\n', start)
                if end == -1:
                    end = len(text)
                question_text = text[start:end].strip()

                questions.append(DetectedQuestion(
                    text=question_text,
                    confidence=0.85,
                    pattern_type="numbered",
                ))

        return questions

    def _detect_multiple_choice_context(self, text: str) -> list[DetectedQuestion]:
        """Detect multiple-choice question context."""
        mc_matches = list(self.MC_PATTERN.finditer(text))
        if len(mc_matches) >= 2:  # At least 2 options suggest a question
            # Find the text before the options (likely the question)
            first_option_start = mc_matches[0].start()
            preceding = text[:first_option_start].strip()
            # Get the last non-empty line before options
            lines = preceding.split('\n')
            question_line = ""
            for line in reversed(lines):
                line = line.strip()
                if line and not line.isspace():
                    question_line = line
                    break

            if question_line:
                options = [m.group(1) for m in mc_matches]
                return [DetectedQuestion(
                    text=f"{question_line} [{'/'.join(options)}]",
                    confidence=0.8,
                    pattern_type="multiple_choice",
                )]

        return []

    def has_high_confidence_question(self, text: str, threshold: float = 0.7) -> bool:
        """Quick check if there's a high-confidence question."""
        questions = self.detect(text)
        return any(q.confidence >= threshold for q in questions)
