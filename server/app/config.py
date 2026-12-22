import hashlib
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
    upload_storage: str = "disk"  # "disk" or "mongo" (serverless hosts, see app/storage.py)
    max_upload_mb: int = 20

    # Public demo: keep a sample dataset (refreshed every DEMO_RESET_HOURS) and offer
    # one-click demo logins. Only allowed on a database whose name ends in "_demo".
    demo_mode: bool = False
    demo_reset_hours: float = 6

    # Failed password logins allowed per email before a cool-down (tracked in Redis).
    login_max_attempts: int = 5
    login_lockout_minutes: int = 15

    @model_validator(mode="after")
    def _safe_secret(self):
        # Demo without a configured secret: derive one from the (secret) database URI, so
        # every server instance, including serverless ones, signs tokens with the same key.
        if self.demo_mode and self.jwt_secret == "change-me":
            self.jwt_secret = hashlib.sha256(f"fyp-portal-jwt:{self.mongo_uri}".encode()).hexdigest()
        # Tokens signed with a guessable secret can be forged, so never run like that in production.
        if self.production and (self.jwt_secret == "change-me" or len(self.jwt_secret) < 32):
            raise ValueError("Set JWT_SECRET to a random string of at least 32 characters in production")
        if self.demo_mode and not self.mongo_db.endswith("_demo"):
            raise ValueError("DEMO_MODE wipes the database, so MONGO_DB must end in '_demo'")
        if self.upload_storage not in ("disk", "mongo"):
            raise ValueError("UPLOAD_STORAGE must be 'disk' or 'mongo'")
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
