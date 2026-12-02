"""Testes de anúncios, busca por compatibilidade e metas < 2s (RF02, RF05, RNF01, RNF02)."""

import time

from tests.conftest import auth_headers, register_user


def test_service_crud_and_ownership(client):
    owner = register_user(client, "Rafael Nunes", "rafael@example.com")
    other = register_user(client, "Paula Dias", "paula@example.com")
    owner_headers = auth_headers(owner["access_token"])
    other_headers = auth_headers(other["access_token"])

    cats = client.get("/api/categories").json()["categories"]
    cat_id = cats[0]["id"]

    # Sem perfil profissional ativo, não pode anunciar
    denied = client.post(
        "/api/services",
        headers=owner_headers,
        json={
            "category_id": cat_id,
            "title": "Limpeza expressa",
            "description": "Serviço completo de limpeza rápida para apartamentos.",
            "city": "São Paulo",
            "base_price": 180.0,
        },
    )
    assert denied.status_code == 403

    # Ativa perfil profissional
    client.put(
        "/api/profile",
        headers=owner_headers,
        json={
            "display_name": "Rafael Limpeza",
            "bio": "Limpeza residencial detalhada com agilidade.",
            "city": "São Paulo",
            "is_active": True,
        },
    )

    # Cria anúncio
    created = client.post(
        "/api/services",
        headers=owner_headers,
        json={
            "category_id": cat_id,
            "title": "Faxina completa em apartamento",
            "description": "Higienização de cozinha, banheiros e quartos.",
            "city": "São Paulo",
            "neighborhood": "Consolação",
            "base_price": 210.0,
            "price_unit": "diária",
            "availability": "Seg a Sex",
        },
    )
    assert created.status_code == 201
    svc_id = created.json()["service"]["id"]

    # Outro usuário não pode alterar ou remover
    forbidden_edit = client.patch(
        f"/api/services/{svc_id}",
        headers=other_headers,
        json={"base_price": 99.0},
    )
    assert forbidden_edit.status_code == 403

    # Dono pausa e depois remove
    paused = client.patch(
        f"/api/services/{svc_id}",
        headers=owner_headers,
        json={"is_active": False},
    )
    assert paused.status_code == 200
    assert paused.json()["service"]["is_active"] is False

    deleted = client.delete(f"/api/services/{svc_id}", headers=owner_headers)
    assert deleted.status_code == 200


def test_search_filters_and_latency_under_2s(client):
    # Verifica RNF01: carregamento da página inicial < 2s
    t0 = time.perf_counter()
    home = client.get("/")
    home_elapsed = time.perf_counter() - t0
    assert home.status_code == 200
    assert "HOMIVA" in home.text
    assert home_elapsed < 2.0

    # Verifica RNF02: busca de profissionais compatíveis < 2s
    t1 = time.perf_counter()
    search = client.get("/api/services", params={"q": "chuveiro", "city": "São Paulo"})
    search_elapsed = time.perf_counter() - t1
    assert search.status_code == 200
    assert search_elapsed < 2.0

    services = search.json()["services"]
    assert len(services) >= 1
    assert "Chuveiros" in services[0]["title"]
    assert services[0]["compatibility_score"] >= 70

    # Filtro por faixa de preço e ordenação
    price_filtered = client.get(
        "/api/services",
        params={"min_price": 100, "max_price": 200, "sort": "price_asc"},
    )
    assert price_filtered.status_code == 200
    items = price_filtered.json()["services"]
    assert all(100 <= item["base_price"] <= 200 for item in items)
    prices = [item["base_price"] for item in items]
    assert prices == sorted(prices)
