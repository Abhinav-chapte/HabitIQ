import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

REQUIRED_SETTINGS = ["DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"]


def get_engine():
    missing = [key for key in REQUIRED_SETTINGS if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Missing settings in .env: {', '.join(missing)}")
    url = URL.create(
        "postgresql+psycopg",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        database=os.environ["DB_NAME"],
    )
    return create_engine(url, pool_pre_ping=True)


def check_connection():
    engine = get_engine()
    try:
        with engine.connect() as conn:
            return conn.execute(
                text("SELECT current_database(), current_user, version()")
            ).one()
    except OperationalError as exc:
        raise ConnectionError(
            "Could not connect to PostgreSQL. Check that the service is running "
            "and that the values in .env are correct."
        ) from exc
    