import os
from typing import Optional
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")


class Server:
    HOST: str = os.getenv("SERVER_HOST", "0.0.0.0")
    PORT: int = int(os.getenv("SERVER_PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1", "yes")
    ENV: str = os.getenv("ENVIRONMENT", "development")


class Database:
    URL: Optional[str] = os.getenv("DATABASE_URL")
    DEBUG_LOGS: bool = os.getenv("DB_DEBUG_LOGS", "False").lower() in ("true", "1", "yes")


class Logging:
    LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def is_debug() -> bool:
    return Server.DEBUG


def is_production() -> bool:
    return Server.ENV == "production"
