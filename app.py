"""Streamlit dashboard for browsing collected intelligence."""

import streamlit as st

from src.data_intelligence.queries import (
    get_content_by_source,
    get_newest_content,
    get_summary_statistics,
    search_content,
)


def _get_filtered_content(source_label: str, keyword: str, limit: int):
    """Use query-layer functions and combine filters in Python when needed."""
    source_value = {
        "GitHub": "github",
        "Hacker News": "hackernews",
    }.get(source_label)

    if keyword:
        # The existing search query returns newest-first matches. If a source
        # was also selected, intersect those results in Python without adding
        # SQL to the Streamlit app.
        items = search_content(keyword)
        if source_value:
            items = [item for item in items if item["source"] == source_value]
        return items[:limit]

    if source_value:
        return get_content_by_source(source_value, limit=limit)

    return get_newest_content(limit=limit)


def main() -> None:
    """Render the project title, source metrics, and newest content table."""
    # Use the available width for the overview metrics and content table.
    st.set_page_config(page_title="Data Intelligence Dashboard", layout="wide")
    st.title("Data Intelligence Dashboard")

    # Read summary counts through the query layer; the UI does not access SQL.
    summary = get_summary_statistics()
    records_per_source = summary["records_per_source"]

    total_column, github_column, hackernews_column = st.columns(3)
    total_column.metric("Total records", summary["total_records"])
    github_column.metric("GitHub records", records_per_source.get("github", 0))
    hackernews_column.metric(
        "Hacker News records", records_per_source.get("hackernews", 0)
    )

    # Sidebar controls affect the table only; the summary metrics stay global.
    st.sidebar.header("Filters")
    selected_source = st.sidebar.selectbox(
        "Source", options=["All", "GitHub", "Hacker News"]
    )
    keyword = st.sidebar.text_input(
        "Keyword search", placeholder="Search title, summary, or content"
    ).strip()
    record_limit = st.sidebar.slider(
        "Number of records", min_value=5, max_value=100, value=5, step=1
    )

    # Keep the table readable while allowing the selected limit to control its
    # row count. A source+keyword combination is filtered using both queries.
    visible_items = _get_filtered_content(selected_source, keyword, record_limit)
    table_rows = [
        {
            "Source": "GitHub" if item["source"] == "github" else "Hacker News",
            "Title": item["title"],
            "Author": item["author"] or "Unknown",
            "Published date": item["published_at"] or "Unknown",
        }
        for item in visible_items
    ]

    st.subheader(f"Records ({len(table_rows)} shown)")
    if table_rows:
        st.dataframe(table_rows, hide_index=True)
    else:
        st.info("No records match the selected filters.")


if __name__ == "__main__":
    main()
