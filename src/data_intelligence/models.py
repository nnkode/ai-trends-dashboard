"""Shared data models used across all source integrations.

Each collector should translate its source-specific response into a
``ContentItem``. That gives the database and dashboard one consistent shape
for GitHub, Hacker News, YouTube, and newsletter content.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass(frozen=True)
class ContentItem:
    """One normalized piece of content collected from an online source.

    ``source_id`` is the stable identifier assigned by the source when
    available. Together with ``source`` it prevents duplicate records during
    repeated collection runs.
    """

    source: str
    source_id: str
    title: str
    url: str
    published_at: Optional[datetime] = None
    author: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None
    metadata_json: str = "{}"
    collected_at: datetime = datetime.min.replace(tzinfo=timezone.utc)

    def __post_init__(self) -> None:
        """Validate required values and fill the collection timestamp."""
        if not self.source.strip():
            raise ValueError("source must not be empty")
        if not self.source_id.strip():
            raise ValueError("source_id must not be empty")
        if not self.title.strip():
            raise ValueError("title must not be empty")
        if not self.url.strip():
            raise ValueError("url must not be empty")

        # A sentinel default allows each instance to receive its own timestamp
        # at construction time rather than sharing a module-import timestamp.
        if self.collected_at == datetime.min.replace(tzinfo=timezone.utc):
            object.__setattr__(self, "collected_at", datetime.now(timezone.utc))

        # Store timestamps consistently as UTC. Naive source timestamps are
        # interpreted as UTC; collectors can preserve offsets when provided.
        if self.published_at is not None and self.published_at.tzinfo is None:
            object.__setattr__(
                self, "published_at", self.published_at.replace(tzinfo=timezone.utc)
            )
        if self.collected_at.tzinfo is None:
            object.__setattr__(
                self, "collected_at", self.collected_at.replace(tzinfo=timezone.utc)
            )
