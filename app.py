"""First Streamlit dashboard milestone for collected intelligence."""

import streamlit as st

from src.data_intelligence.queries import get_newest_content, get_summary_statistics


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

    # Display only the fields requested for this first dashboard milestone.
    newest_items = get_newest_content(limit=5)
    table_rows = [
        {
            "Source": "GitHub" if item["source"] == "github" else "Hacker News",
            "Title": item["title"],
            "Author": item["author"] or "Unknown",
            "Published date": item["published_at"] or "Unknown",
        }
        for item in newest_items
    ]

    st.subheader("5 Newest Records")
    if table_rows:
        st.dataframe(table_rows, hide_index=True)
    else:
        st.info("No content is available yet. Run the collectors to populate the database.")


if __name__ == "__main__":
    main()
