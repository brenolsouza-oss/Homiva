"""Configurações centrais da aplicação HOMIVA."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

JWT_SECRET = os.getenv(
    "HOMIVA_JWT_SECRET",
    "homiva-dev-secret-key-with-at-least-32-bytes",
)
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60 * 24


def get_db_path() -> Path:
    """Retorna o caminho do banco SQLite configurado via ambiente ou padrão."""
    custom_path = os.getenv("HOMIVA_DB_PATH")
    if custom_path:
        return Path(custom_path)
    return BASE_DIR / "homiva.db"
