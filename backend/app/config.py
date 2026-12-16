import os
from dataclasses import dataclass, field
from pathlib import Path


def _bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    database_url: str = field(default_factory=lambda: os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://atelier:atelier@db:5432/atelier"))
    upload_dir: Path = field(default_factory=lambda: Path(os.environ.get("UPLOAD_DIR", "/data/uploads")))
    cookie_secure: bool = field(default_factory=lambda: _bool("COOKIE_SECURE"))
    session_ttl_days: int = 30
    ai_mock_delay_seconds: float = field(
        default_factory=lambda: float(os.environ.get("AI_MOCK_DELAY_SECONDS", "1.8")))
    admin_email: str | None = field(default_factory=lambda: os.environ.get("ADMIN_EMAIL") or None)
    admin_password: str | None = field(default_factory=lambda: os.environ.get("ADMIN_PASSWORD") or None)


settings = Settings()
