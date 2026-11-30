"""Collect relevant stories from the official Hacker News Firebase API."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

import requests

from config import HACKERNEWS_DEFAULT_LIMIT
from ..database import initialize_database, save_content_items
from ..models import ContentItem


API_BASE_URL = "https://hacker-news.firebaseio.com/v0"
COLLECTION_MODES = ("top", "new")
DEFAULT_MODE = "top"
DEFAULT_LIMIT = HACKERNEWS_DEFAULT_LIMIT
REQUEST_TIMEOUT_SECONDS = 20
MAX_WORKERS = 8
BATCH_SIZE = 24

# Search for common terms across AI, developer tools, and software engineering.
DEFAULT_KEYWORDS = (
    "ai",
    "artificial intelligence",
    "machine learning",
    "deep learning",
    "llm",
    "large language model",
    "agent",
    "developer tool",
    "developer tools",
    "dev tool",
    "programming",
    "software engineering",
    "software development",
    "coding",
    "code editor",
)


def _fetch_json(url: str) -> Any:
    """Fetch and decode one JSON response from the public Firebase API."""
    response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def _story_to_item(story: Dict[str, Any]) -> ContentItem:
    """Convert one Hacker News story payload into the shared data model."""
    story_id = int(story["id"])
    story_url = story.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
    publication_date = datetime.fromtimestamp(story["time"], tz=timezone.utc)

    # Preserve fields specific to Hacker News in metadata instead of adding
    # source-specific columns to the shared SQLite table.
    metadata = {
        "story_id": story_id,
        "score": story.get("score", 0),
        "comment_count": story.get("descendants", 0),
        "story_type": story.get("type", "story"),
        "hn_permalink": f"https://news.ycombinator.com/item?id={story_id}",
    }
    story_text = story.get("text")
    return ContentItem(
        source="hackernews",
        source_id=str(story_id),
        title=story["title"],
        url=story_url,
        published_at=publication_date,
        author=story.get("by"),
        summary=story_text,
        content=story_text,
        metadata_json=json.dumps(metadata, sort_keys=True),
    )


def _matches_keywords(story: Dict[str, Any], keywords: Iterable[str]) -> bool:
    """Check whether a story's title or text matches any configured term."""
    searchable_text = " ".join(
        value for value in (story.get("title", ""), story.get("text", "")) if value
    ).casefold()
    for keyword in keywords:
        normalized_keyword = keyword.casefold()
        if normalized_keyword == "ai":
            # Match AI as a standalone term; a raw substring would also match
            # unrelated words such as "email".
            if re.search(r"\bai\b", searchable_text):
                return True
        elif normalized_keyword in searchable_text:
            return True
    return False


def _fetch_story(story_id: int) -> Optional[Dict[str, Any]]:
    """Fetch a story item; missing/deleted items may return a JSON null."""
    url = f"{API_BASE_URL}/item/{story_id}.json"
    story = _fetch_json(url)
    return story if isinstance(story, dict) else None


def collect_hackernews_stories(
    mode: str = DEFAULT_MODE,
    limit: int = DEFAULT_LIMIT,
    keywords: Optional[Iterable[str]] = None,
    database_path: Optional[str] = None,
) -> int:
    """Fetch relevant top or newest stories and save them to SQLite.

    Hacker News returns story IDs from its list endpoints, so item details are
    fetched in small concurrent batches until enough keyword matches are found
    or the list is exhausted. No authentication or scraping is used.
    """
    if mode not in COLLECTION_MODES:
        raise ValueError(f"mode must be one of: {', '.join(COLLECTION_MODES)}")
    if limit < 1:
        raise ValueError("limit must be at least 1")

    search_terms = tuple(keywords if keywords is not None else DEFAULT_KEYWORDS)
    if not search_terms or any(not term.strip() for term in search_terms):
        raise ValueError("provide one or more non-empty keywords")

    # The API list contains ranked IDs; each ID must be resolved to an item.
    story_ids = _fetch_json(f"{API_BASE_URL}/{mode}stories.json")
    if not isinstance(story_ids, list):
        raise ValueError(f"Hacker News returned an invalid {mode} story list")

    matching_items: List[ContentItem] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Fetch bounded batches to avoid requesting all 500 possible records
        # when enough relevant stories have already been collected.
        for start in range(0, len(story_ids), BATCH_SIZE):
            batch_ids = story_ids[start : start + BATCH_SIZE]
            for story in executor.map(_fetch_story, batch_ids):
                if not story or story.get("deleted") or story.get("dead"):
                    continue
                if story.get("type") != "story" or not story.get("title"):
                    continue
                if _matches_keywords(story, search_terms):
                    matching_items.append(_story_to_item(story))
                    if len(matching_items) >= limit:
                        break
            if len(matching_items) >= limit:
                break

    # Reuse shared initialization and upsert logic so repeated collections do
    # not create duplicate rows for the same Hacker News story ID.
    initialize_database(database_path)
    return save_content_items(matching_items, database_path)


def main() -> None:
    """Command-line entry point for fetching Hacker News stories."""
    parser = argparse.ArgumentParser(
        description="Collect relevant stories through the Hacker News Firebase API."
    )
    parser.add_argument(
        "--mode",
        choices=COLLECTION_MODES,
        default=DEFAULT_MODE,
        help=f"Story list to collect from (default: {DEFAULT_MODE})",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"Maximum matching stories to save (default: {DEFAULT_LIMIT})",
    )
    parser.add_argument(
        "--keywords",
        nargs="+",
        default=list(DEFAULT_KEYWORDS),
        help="Terms to match against story titles and text",
    )
    args = parser.parse_args()
    count = collect_hackernews_stories(
        mode=args.mode,
        limit=args.limit,
        keywords=args.keywords,
    )
    print(f"Saved or updated {count} Hacker News stories from {args.mode!r} list.")


if __name__ == "__main__":
    main()
