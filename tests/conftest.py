"""Fixtures compartilhadas com banco SQLite temporário isolado por teste."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Inicializa app FastAPI com banco SQLite temporário e seed completo."""
    db_file = tmp_path / "test_homiva.db"
    monkeypatch.setenv("HOMIVA_DB_PATH", str(db_file))
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def register_user(client: TestClient, name: str, email: str, password: str = "senha123") -> dict:
    """Helper local para registrar usuário e retornar payload de autenticação."""
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def auth_headers(token: str) -> dict[str, str]:
    """Monta cabeçalho Bearer JWT."""
    return {"Authorization": f"Bearer {token}"}
