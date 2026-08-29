"""Relevance detector for ranking context importance."""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class RelevanceScore:
    """Relevance score for a piece of context."""
    score: float  # 0.0 to 1.0
    reason: str


class RelevanceDetector:
    """Determines relevance of context pieces to the current query."""

    def __init__(self):
        pass

    def score_relevance(self, query: str, context_text: str) -> RelevanceScore:
        """Score how relevant context_text is to the query."""
        if not query or not context_text:
            return RelevanceScore(score=0.0, reason="Empty input")

        query_words = set(query.lower().split())
        context_words = set(context_text.lower().split())

        if not query_words:
            return RelevanceScore(score=0.0, reason="No query words")

        # Simple word overlap scoring
        overlap = query_words & context_words
        score = len(overlap) / len(query_words) if query_words else 0.0

        return RelevanceScore(
            score=min(1.0, score),
            reason=f"{len(overlap)} words overlap",
        )

    def rank_contexts(self, query: str, contexts: list[dict]) -> list[dict]:
        """Rank multiple context pieces by relevance."""
        scored = []
        for ctx in contexts:
            text = ctx.get("text", "")
            result = self.score_relevance(query, text)
            scored.append({**ctx, "relevance": result.score})

        return sorted(scored, key=lambda x: x["relevance"], reverse=True)
