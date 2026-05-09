import os
from typing import Optional
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")


class R2:
    ACCOUNT_ID: Optional[str] = os.getenv("R2_ACCOUNT_ID")
    ACCESS_KEY_ID: Optional[str] = os.getenv("R2_ACCESS_KEY_ID")
    SECRET_ACCESS_KEY: Optional[str] = os.getenv("R2_SECRET_ACCESS_KEY")
    BUCKET: str = os.getenv("R2_BUCKET", "")
    VERIFY_SSL: bool = os.getenv("R2_VERIFY_SSL", "true").strip().lower() not in ("false", "0", "no")

    @classmethod
    def validate(cls) -> bool:
        missing = [k for k, v in {
            "R2_ACCOUNT_ID": cls.ACCOUNT_ID,
            "R2_ACCESS_KEY_ID": cls.ACCESS_KEY_ID,
            "R2_SECRET_ACCESS_KEY": cls.SECRET_ACCESS_KEY,
            "R2_BUCKET": cls.BUCKET,
        }.items() if not v]
        if missing:
            raise ValueError(f"Missing R2 config: {missing}")
        return True
