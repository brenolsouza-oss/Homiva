"""Testes de conta única, autenticação JWT e perfil profissional (RF03, RF04)."""

from tests.conftest import auth_headers, register_user


def test_register_login_and_duplicate_email(client):
    created = register_user(client, "Lucas Pereira", "lucas@example.com", "segredo123")
    assert created["user"]["email"] == "lucas@example.com"
    assert created["user"]["has_professional_profile"] is False

    # E-mail duplicado deve retornar 409
    dup = client.post(
        "/api/auth/register",
        json={"name": "Outro", "email": "lucas@example.com", "password": "segredo123"},
    )
    assert dup.status_code == 409

    # Senha incorreta deve retornar 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "lucas@example.com", "password": "errada"},
    )
    assert bad_login.status_code == 401

    # Login válido e /me
    login = client.post(
        "/api/auth/login",
        json={"email": "lucas@example.com", "password": "segredo123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "lucas@example.com"


def test_activate_and_view_professional_profile(client):
    auth = register_user(client, "Beatriz Rocha", "bia@example.com")
    headers = auth_headers(auth["access_token"])

    # Antes de ativar, profile é None
    empty_prof = client.get("/api/profile", headers=headers)
    assert empty_prof.status_code == 200
    assert empty_prof.json()["profile"] is None

    # Ativa perfil profissional na mesma conta única
    upsert = client.put(
        "/api/profile",
        headers=headers,
        json={
            "display_name": "Bia Reparos Residenciais",
            "bio": "Experiência em pequenos reparos, montagem e pintura interna.",
            "city": "Curitiba",
            "neighborhoods": "Batel, Água Verde",
            "specialties": "Montagem de móveis, Pintura",
            "phone": "(41) 99999-0000",
            "is_active": True,
        },
    )
    assert upsert.status_code == 200
    assert upsert.json()["profile"]["is_active"] is True

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["has_professional_profile"] is True

    # Perfil público acessível sem login
    user_id = auth["user"]["id"]
    public_prof = client.get(f"/api/professionals/{user_id}")
    assert public_prof.status_code == 200
    assert public_prof.json()["professional"]["display_name"] == "Bia Reparos Residenciais"
