"""Configuração segura da ETL Pesca ICRJ Analytics."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

MONOREPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_PATH = MONOREPO_ROOT / ".env"


class Settings(BaseModel):
    """Parâmetros de ambiente da Meta Graph API v27.0.

    O token é encapsulado em ``SecretStr`` com ``repr=False`` para evitar
    qualquer exposição em ``repr()``, ``str()`` ou logs.
    """

    model_config = ConfigDict(frozen=True)

    meta_api_version: str = Field(default="v27.0")
    ig_user_id: str = Field(..., min_length=1)
    ig_access_token: SecretStr = Field(..., repr=False)

    @field_validator("meta_api_version")
    @classmethod
    def _validate_api_version(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            return "v27.0"
        if not cleaned.startswith("v"):
            cleaned = f"v{cleaned}"
        return cleaned

    @field_validator("ig_user_id")
    @classmethod
    def _validate_ig_user_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("IG_USER_ID não pode estar vazio.")
        return cleaned

    @field_validator("ig_access_token")
    @classmethod
    def _validate_ig_access_token(cls, value: SecretStr) -> SecretStr:
        cleaned = value.get_secret_value().strip()
        if not cleaned:
            raise ValueError("IG_ACCESS_TOKEN não pode estar vazio.")
        return SecretStr(cleaned)

    @property
    def graph_api_base_url(self) -> str:
        return f"https://graph.facebook.com/{self.meta_api_version}"


def load_settings(env_path: Path | None = None) -> Settings:
    """Carrega variáveis do arquivo ``.env`` na raiz do monorepo sem expor segredos."""
    target_env = env_path or DEFAULT_ENV_PATH
    load_dotenv(dotenv_path=target_env, override=False)

    missing = [
        var_name
        for var_name in ("IG_USER_ID", "IG_ACCESS_TOKEN")
        if not os.getenv(var_name, "").strip()
    ]
    if missing:
        missing_str = ", ".join(missing)
        raise RuntimeError(
            f"Variáveis obrigatórias ausentes no ambiente/.env: {missing_str}"
        )

    return Settings(
        meta_api_version=os.getenv("META_API_VERSION", "v27.0"),
        ig_user_id=os.environ["IG_USER_ID"],
        ig_access_token=SecretStr(os.environ["IG_ACCESS_TOKEN"]),
    )
