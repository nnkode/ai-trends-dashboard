"""Streamlit dashboard for browsing collected intelligence."""

import streamlit as st

from src.data_intelligence.queries import (
    get_content_by_source,
    get_newest_content,
    get_summary_statistics,
    get_top_github_repositories,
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


def _build_repository_rows(repositories):
    """Select and label the GitHub fields shown in the ranking table."""
    return [
        {
            "Repository Name": repository["title"],
            "Owner": repository["metadata"].get("owner")
            or repository.get("author")
            or "Unknown",
            "Programming Language": repository["metadata"].get("programming_language")
            or "Unknown",
            "Star Count": repository["metadata"].get("star_count", 0),
            "Repository URL": repository["url"],
        }
        for repository in repositories
    ]


def main() -> None:
    """Render the project title, source metrics, and newest content table."""
    # Use the available width for the overview metrics and content table.
    st.set_page_config(page_title="Data Intelligence Dashboard", layout="wide")
    # Hide developer toolbar options such as Deploy and developer links.
    st.set_option("client.toolbarMode", "minimal")

    st.title("Data Intelligence Dashboard", anchor=False)
    st.subheader("About this Dashboard", anchor=False)
    st.write(
        "This dashboard brings together AI- and software engineering-related "
        "content collected from the GitHub REST API and the official Hacker News API. "
        "The collected records are normalized into a shared format and stored in a "
        "SQLite database. Use the sidebar filters to explore the dataset, review recent "
        "content, and find top GitHub repositories. Its scope is intentionally focused "
        "on AI, machine learning, developer tools, and software engineering topics."
    )
    st.divider()

    # Read summary counts through the query layer; the UI does not access SQL.
    summary = get_summary_statistics()
    records_per_source = summary["records_per_source"]

    st.subheader("Summary Statistics", anchor=False)
    total_column, github_column, hackernews_column = st.columns(3)
    total_column.metric("Total Items", summary["total_records"])
    github_column.metric(
        "[GitHub](https://github.com)", records_per_source.get("github", 0)
    )
    hackernews_column.metric(
        "[Hacker News](https://news.ycombinator.com)",
        records_per_source.get("hackernews", 0),
    )
    st.divider()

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

    st.subheader("Latest Content")
    if table_rows:
        st.dataframe(table_rows, hide_index=True)
    else:
        st.info("No records match the selected filters.")
    st.divider()

    # This ranking is independent of the sidebar filters and always shows the
    # ten most-starred repositories returned by the query layer.
    st.subheader("Top GitHub Repositories")
    top_repositories = get_top_github_repositories(limit=10)
    repository_rows = _build_repository_rows(top_repositories)
    if repository_rows:
        st.dataframe(
            repository_rows,
            hide_index=True,
            column_config={
                "Repository URL": st.column_config.LinkColumn(
                    "Repository URL", display_text="Open repository"
                )
            },
        )
    else:
        st.info("No GitHub repositories are available yet.")


if __name__ == "__main__":
    main()
