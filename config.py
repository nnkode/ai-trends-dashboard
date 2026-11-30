"""Central configuration for the Data Intelligence Dashboard.

Keep paths and environment-backed settings in one place so that the rest of
the application does not need to know how local configuration is loaded.
"""

import os
from pathlib import Path

from dotenv import load_dotenv


# Resolve the project root from this file, so commands work from any directory.
PROJECT_ROOT = Path(__file__).resolve().parent

# Load optional local environment variables. Existing shell variables take
# precedence over values in .env, which is useful in deployment environments.
load_dotenv(PROJECT_ROOT / ".env")

# Keep generated data inside the project by default. DATABASE_PATH can be
# overridden for local development or deployment without changing code.
_database_path = os.getenv("DATABASE_PATH", "data/intelligence.db")
DATABASE_PATH = Path(_database_path)
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = PROJECT_ROOT / DATABASE_PATH

# Retain the value for reference by future collectors; credentials remain
# optional until the corresponding integrations are implemented.
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
GITHUB_SEARCH_TOPIC = os.getenv("GITHUB_SEARCH_TOPIC", "artificial intelligence")
GITHUB_DEFAULT_LIMIT = int(os.getenv("GITHUB_DEFAULT_LIMIT", "100"))
HACKERNEWS_DEFAULT_LIMIT = int(os.getenv("HACKERNEWS_DEFAULT_LIMIT", "100"))
