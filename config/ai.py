import os
from typing import Optional
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")


class APIKeys:
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")


class Chat:
    PROVIDER: str = os.getenv("CHAT_PROVIDER", "anthropic")

    @staticmethod
    def validate_provider() -> bool:
        valid = ["openai", "anthropic", "gemini"]
        if Chat.PROVIDER not in valid:
            raise ValueError(f"CHAT_PROVIDER must be one of {valid}")
        return True


def get_openai_key() -> Optional[str]:
    return APIKeys.OPENAI_API_KEY


def get_anthropic_key() -> Optional[str]:
    return APIKeys.ANTHROPIC_API_KEY


def get_gemini_key() -> Optional[str]:
    return APIKeys.GEMINI_API_KEY


def get_chat_provider() -> str:
    return Chat.PROVIDER
