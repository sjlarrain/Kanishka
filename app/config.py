"""Load config from environment."""
import os

# Directory for SQLite DB and optional config (mount volume in Docker)
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data"))
SQLITE_PATH = os.environ.get("SQLITE_PATH", os.path.join(DATA_DIR, "app.db"))

# Ensure data dir exists (for local runs)
os.makedirs(DATA_DIR, exist_ok=True)
