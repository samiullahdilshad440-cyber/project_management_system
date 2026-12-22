import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "fyp_portal"
    # Leave empty (or unreachable) to fall back to an in-process Redis (fakeredis) for local dev.
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me"
    jwt_days: int = 7

    google_client_id: str = ""
    google_client_secret: str = ""
    google_callback_url: str = "http://localhost:5000/api/auth/callback/google"

    client_url: str = "http://localhost:5173"
    production: bool = False

    upload_dir: Path = BASE_DIR / "uploads"
    max_upload_mb: int = 20

    # Public demo: reset a sample dataset on every start and offer one-click demo logins.
    # Only allowed on a database whose name ends in "_demo", so real data is never wiped.
    demo_mode: bool = False

    # Failed password logins allowed per email before a cool-down (tracked in Redis).
    login_max_attempts: int = 5
    login_lockout_minutes: int = 15

    @model_validator(mode="after")
    def _safe_secret(self):
        # The public demo resets its data on every start anyway, so when no secret is
        # configured it signs sessions with a fresh random key (logins end on restart).
        if self.demo_mode and self.jwt_secret == "change-me":
            self.jwt_secret = secrets.token_urlsafe(48)
        # Tokens signed with a guessable secret can be forged, so never run like that in production.
        if self.production and (self.jwt_secret == "change-me" or len(self.jwt_secret) < 32):
            raise ValueError("Set JWT_SECRET to a random string of at least 32 characters in production")
        if self.demo_mode and not self.mongo_db.endswith("_demo"):
            raise ValueError("DEMO_MODE wipes the database, so MONGO_DB must end in '_demo'")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


DEPARTMENTS = [
    "Computer Science",
    "Artificial Intelligence",
    "Software Engineering",
    "Civil Engineering",
    "Mechanical Engineering",
    "Machine Learning",
]
