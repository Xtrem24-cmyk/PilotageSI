"""Configuration centralisée de PilotageSI."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _ensure_secret_key() -> str:
    """Clé secrète persistée hors base (fichier local, permissions restreintes)."""
    env_key = os.environ.get("PILOTAGESI_SECRET_KEY")
    if env_key:
        return env_key
    path = Path(os.environ.get("PILOTAGESI_SECRET_FILE", ".secret_key"))
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(48)
    path.write_text(key, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return key


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PILOTAGESI_", env_file=".env", extra="ignore")

    app_name: str = "PilotageSI"
    version: str = "1.0.0"
    env: str = "local"  # local | serveur

    host: str = "127.0.0.1"
    port: int = 8420

    database_url: str = "sqlite+aiosqlite:///./database/pilotagesi.db"
    storage_dir: Path = Path("./storage")
    database_dir: Path = Path("./database")

    secret_key: str = _ensure_secret_key()
    algorithm: str = "HS256"
    access_token_minutes: int = 60
    refresh_token_days: int = 7

    max_upload_mb: int = 50
    allowed_extensions: str = (
        "pdf,xlsx,xls,csv,docx,doc,pptx,txt,md,png,jpg,jpeg,gif,webp,zip,msg,eml,xml,json"
    )

    first_admin_email: str = "admin@local"
    first_admin_password: str = "ChangeMe!2025"

    login_max_attempts: int = 5
    login_lock_minutes: int = 15

    cors_origins: str = "http://127.0.0.1:8420,http://localhost:8420,http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_extension_list(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_extensions.split(",") if e.strip()}


settings = Settings()

for _d in (
    settings.storage_dir,
    settings.storage_dir / "documents",
    settings.storage_dir / "preuves",
    settings.storage_dir / "cartographies",
    settings.storage_dir / "audits",
    settings.storage_dir / "exports",
    settings.storage_dir / "backups",
    settings.database_dir,
):
    _d.mkdir(parents=True, exist_ok=True)
