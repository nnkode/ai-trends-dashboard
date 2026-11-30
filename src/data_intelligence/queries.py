"""Read-only query functions for dashboard and analysis code.

All SQL used to read collected content lives in this module. Results are
returned as ordinary Python dictionaries and lists so callers can use them
without depending on a particular UI or dataframe library.
"""

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from .database import get_connection


DatabasePath = Union[str, Path]
ContentRow = Dict[str, Any]


def _validate_limit(limit: Optional[int]) -> None:
    """Reject invalid limits before they are passed into a SQL query."""
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least 1")


def _add_limit(
    sql: str, params: Tuple[Any, ...], limit: Optional[int]
) -> Tuple[str, Tuple[Any, ...]]:
    """Append a parameterized LIMIT clause when one was requested."""
    _validate_limit(limit)
    if limit is None:
        return sql, params
    return f"{sql} LIMIT ?", params + (limit,)


def _decode_rows(rows: Iterable[Any]) -> List[ContentRow]:
    """Turn SQLite rows into dictionaries and decode source metadata JSON."""
    content: List[ContentRow] = []
    for row in rows:
        item = dict(row)
        raw_metadata = item.pop("metadata_json", "{}")
        try:
            metadata = json.loads(raw_metadata or "{}")
        except (TypeError, json.JSONDecodeError):
            metadata = {}
        # Always give consumers an object, even if stored metadata is malformed
        # or valid JSON of a type other than an object.
        item["metadata"] = metadata if isinstance(metadata, dict) else {}
        content.append(item)
    return content


def _fetch_content(
    sql: str,
    params: Tuple[Any, ...] = (),
    database_path: Optional[DatabasePath] = None,
) -> List[ContentRow]:
    """Execute one content query and return decoded Python dictionaries."""
    with get_connection(database_path) as connection:
        rows = connection.execute(sql, params).fetchall()
    return _decode_rows(rows)


def get_all_content(
    limit: Optional[int] = None,
    database_path: Optional[DatabasePath] = None,
) -> List[ContentRow]:
    """Retrieve all content, newest publication dates first.

    Pass ``limit`` to restrict the number of returned records. Items without a
    publication date sort after dated items, with database ID as a stable tie
    breaker.
    """
    sql = """
        SELECT *
        FROM content_items
        ORDER BY published_at IS NULL ASC, published_at DESC, id DESC
    """
    sql, params = _add_limit(sql, (), limit)
    return _fetch_content(sql, params, database_path)


def get_content_by_source(
    source: str,
    limit: Optional[int] = None,
    database_path: Optional[DatabasePath] = None,
) -> List[ContentRow]:
    """Retrieve records from GitHub or Hacker News.

    ``source`` accepts ``"github"`` or ``"hackernews"`` (case-insensitive).
    """
    normalized_source = source.strip().lower()
    if normalized_source not in {"github", "hackernews"}:
        raise ValueError("source must be 'github' or 'hackernews'")

    sql = """
        SELECT *
        FROM content_items
        WHERE source = ?
        ORDER BY published_at IS NULL ASC, published_at DESC, id DESC
    """
    sql, params = _add_limit(sql, (normalized_source,), limit)
    return _fetch_content(sql, params, database_path)


def search_content(
    keyword: str,
    limit: Optional[int] = None,
    database_path: Optional[DatabasePath] = None,
) -> List[ContentRow]:
    """Find records containing ``keyword`` in title, summary, or content.

    Matching is case-insensitive for ordinary ASCII text and treats keyword
    characters literally rather than interpreting them as SQL wildcards.
    """
    term = keyword.strip()
    if not term:
        raise ValueError("keyword must not be empty")

    sql = """
        SELECT *
        FROM content_items
        WHERE instr(lower(COALESCE(title, '')), lower(?)) > 0
           OR instr(lower(COALESCE(summary, '')), lower(?)) > 0
           OR instr(lower(COALESCE(content, '')), lower(?)) > 0
        ORDER BY published_at IS NULL ASC, published_at DESC, id DESC
    """
    sql, params = _add_limit(sql, (term, term, term), limit)
    return _fetch_content(sql, params, database_path)


def get_newest_content(
    limit: int = 20,
    database_path: Optional[DatabasePath] = None,
) -> List[ContentRow]:
    """Retrieve the newest published records across all sources."""
    return get_all_content(limit=limit, database_path=database_path)


def count_records_by_source(
    database_path: Optional[DatabasePath] = None,
) -> Dict[str, int]:
    """Return a mapping from source name to record count."""
    sql = """
        SELECT source, COUNT(*) AS record_count
        FROM content_items
        GROUP BY source
        ORDER BY source
    """
    with get_connection(database_path) as connection:
        rows = connection.execute(sql).fetchall()
    return {row["source"]: row["record_count"] for row in rows}


def get_top_github_repositories(
    limit: int = 10,
    database_path: Optional[DatabasePath] = None,
) -> List[ContentRow]:
    """Retrieve GitHub repositories ordered by star count, highest first."""
    _validate_limit(limit)
    sql = """
        SELECT *
        FROM content_items
        WHERE source = 'github'
        ORDER BY
            CAST(
                CASE
                    WHEN json_valid(metadata_json)
                    THEN COALESCE(json_extract(metadata_json, '$.star_count'), 0)
                    ELSE 0
                END AS INTEGER
            ) DESC,
            id DESC
        LIMIT ?
    """
    return _fetch_content(sql, (limit,), database_path)


def get_top_hackernews_stories(
    limit: int = 10,
    database_path: Optional[DatabasePath] = None,
) -> List[ContentRow]:
    """Retrieve Hacker News stories ordered by score, highest first."""
    _validate_limit(limit)
    sql = """
        SELECT *
        FROM content_items
        WHERE source = 'hackernews'
        ORDER BY
            CAST(
                CASE
                    WHEN json_valid(metadata_json)
                    THEN COALESCE(json_extract(metadata_json, '$.score'), 0)
                    ELSE 0
                END AS INTEGER
            ) DESC,
            id DESC
        LIMIT ?
    """
    return _fetch_content(sql, (limit,), database_path)


def get_summary_statistics(
    database_path: Optional[DatabasePath] = None,
) -> Dict[str, Any]:
    """Summarize total records, per-source counts, and publication date range."""
    totals_sql = """
        SELECT
            COUNT(*) AS total_records,
            MIN(published_at) AS earliest_publication_date,
            MAX(published_at) AS latest_publication_date
        FROM content_items
    """
    counts_sql = """
        SELECT source, COUNT(*) AS record_count
        FROM content_items
        GROUP BY source
        ORDER BY source
    """
    with get_connection(database_path) as connection:
        totals = connection.execute(totals_sql).fetchone()
        counts = connection.execute(counts_sql).fetchall()

    return {
        "total_records": totals["total_records"],
        "records_per_source": {
            row["source"]: row["record_count"] for row in counts
        },
        "earliest_publication_date": totals["earliest_publication_date"],
        "latest_publication_date": totals["latest_publication_date"],
    }
