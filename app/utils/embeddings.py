"""Embedding generation utilities — local numerical vectors from performance data.

No external API needed. User similarity is computed from structured performance
metrics (accuracy, difficulty level, IQ score) rather than text embeddings.
This is actually more appropriate for this use case since we're comparing
structured aptitude profiles, not free-form text.
"""

from __future__ import annotations

import hashlib
import math

import numpy as np
import structlog

from app.config import settings

logger = structlog.get_logger()

LEVEL_MAP = {"easy": 0.0, "medium": 0.5, "hard": 1.0}


def _normalize(vec: np.ndarray) -> list[float]:
    """L2-normalize a vector so cosine similarity = dot product."""
    norm = np.linalg.norm(vec)
    if norm == 0:
        return vec.tolist()
    return (vec / norm).tolist()


def _topic_id_to_slot(topic_id: str, num_slots: int) -> int:
    """Deterministically map a topic UUID to a fixed slot index via hashing."""
    h = int(hashlib.sha256(topic_id.encode()).hexdigest(), 16)
    return h % num_slots


async def generate_user_profile_embedding(
    iq_score: float | None,
    topic_scores: dict[str, dict],
) -> list[float]:
    """Build a fixed-length numerical feature vector from a user's aptitude profile.

    Vector layout (dimensions = settings.embedding_dimensions):
      - Slot 0: normalized IQ score (0.0–1.0)
      - Remaining slots: pairs of (accuracy, level_numeric) per topic,
        hashed into fixed positions for cross-user comparability.
    """
    dim = settings.embedding_dimensions
    vec = np.zeros(dim, dtype=np.float64)

    # Slot 0: IQ score normalized to 0–1 range (IQ 70–130 mapped to 0–1)
    if iq_score is not None:
        vec[0] = max(0.0, min(1.0, (iq_score - 70) / 60))

    num_topic_slots = (dim - 1) // 2  # each topic gets 2 slots: accuracy + level

    for topic_id, scores in topic_scores.items():
        accuracy = scores.get("correct", 0) / max(scores.get("total", 1), 1)
        level = LEVEL_MAP.get(scores.get("level", "medium"), 0.5)

        slot = _topic_id_to_slot(topic_id, num_topic_slots)
        base_idx = 1 + slot * 2

        if base_idx + 1 < dim:
            vec[base_idx] = accuracy
            vec[base_idx + 1] = level

    return _normalize(vec)


async def generate_embedding(text: str) -> list[float]:
    """Fallback text-to-vector for any free-form text.

    Uses a simple hash-based projection (not semantic, but deterministic
    and sufficient for grouping similar numeric profiles).
    """
    dim = settings.embedding_dimensions
    vec = np.zeros(dim, dtype=np.float64)

    for i, char in enumerate(text):
        vec[i % dim] += ord(char) * (0.01 * (i + 1))

    return _normalize(vec)
