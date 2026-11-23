# Data Intelligence Dashboard

A beginner-friendly Python project for collecting information from GitHub,
Hacker News, YouTube, and newsletters, storing it in SQLite, and exploring it in a
Streamlit dashboard.

The project is being built incrementally. This foundation defines a shared
record format and initializes the SQLite database; source collectors and the
dashboard will be added in later steps.

## Project structure

```text
data-intelligence-dashboard/
├── app.py                         # Future Streamlit dashboard entry point
├── config.py                      # Project settings and paths
├── requirements.txt               # Python dependencies
├── README.md                      # Setup and usage guide
├── .env.example                   # Documented environment variable template
├── .gitignore                     # Excludes local and generated files
├── data/                          # Local SQLite database directory
├── src/data_intelligence/         # Reusable application package
│   ├── __init__.py
│   ├── models.py                  # Shared normalized record model
│   ├── database.py                # SQLite initialization and access
│   ├── queries.py                 # Future dashboard read queries
│   ├── collectors/                # Future source-specific collectors
│   └── services/                   # Future ingestion coordination
└── tests/                         # Future automated tests
```

## Requirements

- Python 3.10 or newer
- Git

## Setup

From the project root, create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, activate it with:

```powershell
.venv\Scripts\Activate.ps1
```

Install the project dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` when local credentials or overrides are needed.
Never commit `.env` or real API credentials. This initial step does not require
credentials.

## Initialize and verify the database

Run the following from the project root. It creates `data/intelligence.db` and
the required tables if they do not already exist:

```bash
python -c "from src.data_intelligence.database import initialize_database; print(initialize_database())"
```

Verify the database and table names with SQLite:

```bash
python -c "import sqlite3; connection = sqlite3.connect('data/intelligence.db'); print(connection.execute(\"SELECT name FROM sqlite_master WHERE type='table' ORDER BY name\").fetchall()); connection.close()"
```

The initial schema contains `content_items`, which stores normalized source
records, and `collection_runs`, which records the status and timing of future
collector executions.

## Run the dashboard

The Streamlit entry point will be added in a later step. Once it exists, launch
it from the project root with:

```bash
streamlit run app.py
```

## Development notes

- Collectors will map source-specific fields into the shared `ContentItem`
  model before records reach SQLite.
- The database uses Python's built-in `sqlite3`, so no database server or ORM is
  needed for this project stage.
- `data/intelligence.db` is local generated data and is intentionally excluded
  from version control.
