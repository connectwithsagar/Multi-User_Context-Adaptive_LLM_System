"""Read deployment settings on startup, not while importing test modules."""
import os
from dataclasses import dataclass
from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    mongo_uri: str
    google_api_key: str
    model: str
    accounts_json: str
    host: str
    port: int


def load_settings():
    load_dotenv()
    required = ["MONGO_URI", "GOOGLE_API_KEY", "APP_USERS_JSON"]
    missing = [key for key in required if not os.getenv(key, "").strip()]
    if missing:
        raise ValueError("Set these environment variables before launch: " + ", ".join(missing))
    return Settings(
        mongo_uri=os.environ["MONGO_URI"],
        google_api_key=os.environ["GOOGLE_API_KEY"],
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        accounts_json=os.environ["APP_USERS_JSON"],
        host=os.getenv("GRADIO_SERVER_NAME", "127.0.0.1"),
        port=int(os.getenv("GRADIO_SERVER_PORT", "7860")),
    )
