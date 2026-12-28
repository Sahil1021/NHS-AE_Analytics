import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from sqlalchemy import URL, create_engine

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
RAW_FOLDER = PROJECT_FOLDER / "data" / "raw"
REFERENCE_FOLDER = PROJECT_FOLDER / "data" / "reference"
SQL_FOLDER = PROJECT_FOLDER / "sql"
OUTPUT_FOLDER = PROJECT_FOLDER / "outputs"

load_dotenv(PROJECT_FOLDER / ".env")


def get_setting(name):
    """Read one value from .env and stop with a clear message if it is blank."""
    value = os.getenv(name)
    if not value:
        raise ValueError(f"{name} is blank. Fill it in inside the .env file.")
    return value


def get_raw_collection():
    """Connect to MongoDB and return the collection of raw rows."""
    client = MongoClient(get_setting("MONGO_URI"), serverSelectionTimeoutMS=15000)
    return client[get_setting("MONGO_DB")]["raw_ae"]


def get_engine(database=None):
    """Return a PostgreSQL connection engine."""
    url = URL.create(
        "postgresql+psycopg2",
        username=get_setting("PG_USER"),
        password=get_setting("PG_PASSWORD"),
        host=get_setting("PG_HOST"),
        port=int(get_setting("PG_PORT")),
        database=database or get_setting("PG_DB"),
    )
    return create_engine(url)
