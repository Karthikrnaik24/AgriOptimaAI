"""Application configuration for AgriOptima AI backend (local & production)."""

import json
import os
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or defaults."""

    app_name: str = "AgriOptima AI API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    debug: bool = False

    environment: Literal["development", "production"] = "development"
    frontend_origins: str = ""
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    ws_heartbeat_seconds: int = 25
    default_max_evaluations: int = 2000
    default_seed: int = 42
    num_zones: int = 5

    model_config = SettingsConfigDict(
        env_prefix="AGRIOPTIMA_",
        env_file=".env",
        extra="ignore",
    )

    def get_allowed_origins(self) -> list[str]:
        """Return sanitized CORS origin list supporting FRONTEND_ORIGINS and dev defaults.

        Never allows unrestricted wildcard '*' in production mode.
        """
        raw_env_origins = (
            os.getenv("FRONTEND_ORIGINS", "") or self.frontend_origins or ""
        ).strip()
        parsed_env: list[str] = []

        if raw_env_origins:
            if raw_env_origins.startswith("["):
                try:
                    decoded = json.loads(raw_env_origins)
                    if isinstance(decoded, list):
                        parsed_env = [str(item) for item in decoded]
                except json.JSONDecodeError:
                    parsed_env = raw_env_origins.split(",")
            else:
                parsed_env = raw_env_origins.split(",")

        combined = list(parsed_env)
        if self.environment != "production":
            combined.extend(self.cors_origins)
        elif not combined:
            # Fallback to local Vite origins only if FRONTEND_ORIGINS not yet set
            combined.extend(self.cors_origins)

        cleaned: list[str] = []
        seen: set[str] = set()
        for origin in combined:
            normalized = origin.strip().rstrip("/")
            if not normalized:
                continue
            if self.environment == "production" and normalized == "*":
                continue
            if normalized not in seen:
                seen.add(normalized)
                cleaned.append(normalized)
        return cleaned


settings = Settings()
