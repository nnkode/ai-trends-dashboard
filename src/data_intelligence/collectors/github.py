"""Collect repository results from GitHub's official REST API."""

import argparse
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from config import GITHUB_DEFAULT_LIMIT, GITHUB_SEARCH_TOPIC, GITHUB_TOKEN
from ..database import initialize_database, save_content_items
from ..models import ContentItem


API_URL = "https://api.github.com/search/repositories"
API_VERSION = "2022-11-28"
DEFAULT_LIMIT = GITHUB_DEFAULT_LIMIT
MAX_RESULTS = 1000  # GitHub repository search exposes at most 1,000 results.
REQUEST_TIMEOUT_SECONDS = 20


def _repository_to_item(repository: Dict[str, Any]) -> ContentItem:
    """Map one GitHub repository response into the shared record model."""
    owner = repository.get("owner") or {}
    updated_at = repository.get("updated_at")
    published_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00")) if updated_at else None

    # Keep source-specific fields in metadata_json so the common SQLite schema
    # remains useful for all sources without adding GitHub-only columns.
    metadata = {
        "owner": owner.get("login"),
        "programming_language": repository.get("language"),
        "star_count": repository.get("stargazers_count", 0),
        "fork_count": repository.get("forks_count", 0),
    }
    return ContentItem(
        source="github",
        source_id=str(repository["id"]),
        title=repository["name"],
        url=repository["html_url"],
        published_at=published_at,
        author=owner.get("login"),
        summary=repository.get("description"),
        metadata_json=json.dumps(metadata, sort_keys=True),
    )


def collect_github_repositories(
    topic: str = GITHUB_SEARCH_TOPIC,
    limit: int = DEFAULT_LIMIT,
    token: Optional[str] = None,
    database_path: Optional[str] = None,
) -> int:
    """Search GitHub repositories and save up to ``limit`` normalized items.

    Public repository search can run without a token. Providing a Personal
    Access Token raises the available authenticated API rate limit. The
    collector caps results at GitHub's search endpoint maximum.
    """
    if not topic.strip():
        raise ValueError("topic must not be empty")
    if limit < 1:
        raise ValueError("limit must be at least 1")

    result_limit = min(limit, MAX_RESULTS)
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "data-intelligence-dashboard",
    }
    access_token = GITHUB_TOKEN if token is None else token
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"

    collected: List[ContentItem] = []
    page = 1
    with requests.Session() as session:
        while len(collected) < result_limit:
            page_size = min(100, result_limit - len(collected))
            response = session.get(
                API_URL,
                headers=headers,
                params={"q": topic, "per_page": page_size, "page": page},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            repositories = payload.get("items", [])
            if not repositories:
                break

            collected.extend(_repository_to_item(repo) for repo in repositories)
            page += 1

            # Stop if the API returned fewer results than requested; there is
            # no next full page to fetch in that case.
            if len(repositories) < page_size:
                break

    # Ensure first-run setup works even if the caller has not initialized DB.
    initialize_database(database_path)
    return save_content_items(collected[:result_limit], database_path)


def main() -> None:
    """Command-line entry point for collecting repository search results."""
    parser = argparse.ArgumentParser(
        description="Search GitHub repositories and save results to SQLite."
    )
    parser.add_argument(
        "--topic",
        default=GITHUB_SEARCH_TOPIC,
        help=f"Repository search topic (default: {GITHUB_SEARCH_TOPIC!r})",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"Maximum repositories to save (default: {DEFAULT_LIMIT})",
    )
    args = parser.parse_args()
    count = collect_github_repositories(topic=args.topic, limit=args.limit)
    print(f"Saved or updated {count} GitHub repositories for topic: {args.topic}")


if __name__ == "__main__":
    main()
