
import os
from pathlib import Path


# Backend base directory
BASE_DIR = Path(__file__).resolve().parents[1]


# Upload configuration
UPLOAD_DIR = (
    BASE_DIR / os.getenv("UPLOAD_DIR", "uploads")
).resolve()

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# Upload and extraction limits
MAX_UPLOAD_MB = int(
    os.getenv("MAX_UPLOAD_MB", "50")
)

MAX_ZIP_ENTRIES = int(
    os.getenv("MAX_ZIP_ENTRIES", "5000")
)

MAX_EXTRACTED_MB = int(
    os.getenv("MAX_EXTRACTED_MB", "200")
)


# Database configuration
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'repomind.db').as_posix()}"
)
