"""Testes do ciclo de orçamento e avaliações (RF01, RNF04)."""

from tests.conftest import auth_headers, register_user


def _setup_provider_with_service(client):
    provider = register_user(client, "Marcos Prestador", "marcos@example.com")
    p_headers = auth_headers(provider["access_token"])
    client.put(
        "/api/profile",
        headers=p_headers,
        json={
            "display_name": "Marcos Hidráulica",
            "bio": "Encanador com atendimento emergencial e garantia.",
            "city": "Porto Alegre",
            "is_active": True,
        },
    )
    cats = client.get("/api/categories").json()["categories"]
    svc = client.post(
        "/api/services",
        headers=p_headers,
        json={
            "category_id": cats[2]["id"],
            "title": "Troca de torneira e sifão",
            "description": "Instalação completa com vedação garantida.",
            "city": "Porto Alegre",
            "base_price": 140.0,
        },
    ).json()["service"]
    return provider, p_headers, svc


def test_full_quote_lifecycle_and_review(client):
    provider, p_headers, svc = _setup_provider_with_service(client)
    customer = register_user(client, "Camila Cliente", "camila@example.com")
    c_headers = auth_headers(customer["access_token"])

    # Auto-contratação deve ser bloqueada
    self_quote = client.post(
        "/api/quotes",
        headers=p_headers,
        json={
            "service_id": svc["id"],
            "description": "Tentando contratar meu próprio anúncio.",
            "preferred_date": "2026-12-15 10:00",
            "location": "Porto Alegre - Centro",
        },
    )
    assert self_quote.status_code == 400

    # Cliente solicita orçamento
    created = client.post(
        "/api/quotes",
        headers=c_headers,
        json={
            "service_id": svc["id"],
            "description": "Torneira da cozinha pingando muito, preciso trocar.",
            "preferred_date": "2026-12-15 10:00",
            "location": "Porto Alegre - Moinhos de Vento",
        },
    )
    assert created.status_code == 201
    quote_id = created.json()["quote"]["id"]
    assert created.json()["quote"]["status"] == "pendente"

    # Cliente não pode aceitar antes da proposta
    early_accept = client.post(f"/api/quotes/{quote_id}/accept", headers=c_headers)
    assert early_accept.status_code == 409

    # Cliente não pode enviar proposta para si mesmo
    forbidden_prop = client.post(
        f"/api/quotes/{quote_id}/proposal",
        headers=c_headers,
        json={"proposed_price": 150.0, "proposal_notes": "Teste", "estimated_duration": "1h"},
    )
    assert forbidden_prop.status_code == 403

    # Profissional envia proposta
    proposed = client.post(
        f"/api/quotes/{quote_id}/proposal",
        headers=p_headers,
        json={
            "proposed_price": 165.0,
            "proposal_notes": "Inclui fita veda-rosca e teste de pressão.",
            "estimated_duration": "1 hora",
        },
    )
    assert proposed.status_code == 200
    assert proposed.json()["quote"]["status"] == "proposta_enviada"

    # Cliente aceita proposta
    accepted = client.post(f"/api/quotes/{quote_id}/accept", headers=c_headers)
    assert accepted.status_code == 200
    assert accepted.json()["quote"]["status"] == "aceito"

    # Não pode avaliar antes de concluir
    early_review = client.post(
        "/api/reviews",
        headers=c_headers,
        json={"quote_id": quote_id, "rating": 5, "comment": "Excelente!"},
    )
    assert early_review.status_code == 409

    # Marca como concluído
    completed = client.post(f"/api/quotes/{quote_id}/complete", headers=p_headers)
    assert completed.status_code == 200
    assert completed.json()["quote"]["status"] == "concluido"

    # Cliente envia avaliação
    review = client.post(
        "/api/reviews",
        headers=c_headers,
        json={"quote_id": quote_id, "rating": 5, "comment": "Serviço impecável e rápido."},
    )
    assert review.status_code == 201

    # Avaliação duplicada é bloqueada
    dup_review = client.post(
        "/api/reviews",
        headers=c_headers,
        json={"quote_id": quote_id, "rating": 4, "comment": "Tentando avaliar duas vezes."},
    )
    assert dup_review.status_code == 409

    # Média pública do profissional reflete a avaliação
    public_prof = client.get(f"/api/professionals/{provider['user']['id']}").json()
    assert public_prof["professional"]["avg_rating"] == 5.0
    assert public_prof["professional"]["review_count"] == 1
    assert public_prof["professional"]["completed_jobs"] == 1


def test_quote_reject_and_cancel_transitions(client):
    _provider, p_headers, svc = _setup_provider_with_service(client)
    customer = register_user(client, "Diego Cliente", "diego@example.com")
    c_headers = auth_headers(customer["access_token"])

    q1 = client.post(
        "/api/quotes",
        headers=c_headers,
        json={
            "service_id": svc["id"],
            "description": "Troca de sifão em pia de mármore.",
            "preferred_date": "2026-12-18 14:00",
            "location": "Porto Alegre - Petrópolis",
        },
    ).json()["quote"]["id"]

    # Profissional recusa solicitação pendente
    rejected = client.post(f"/api/quotes/{q1}/reject", headers=p_headers)
    assert rejected.status_code == 200
    assert rejected.json()["quote"]["status"] == "recusado"

    # Não pode cancelar após recusado
    cancel_after_reject = client.post(f"/api/quotes/{q1}/cancel", headers=c_headers)
    assert cancel_after_reject.status_code == 409

    # Nova solicitação cancelada pelo cliente
    q2 = client.post(
        "/api/quotes",
        headers=c_headers,
        json={
            "service_id": svc["id"],
            "description": "Reparo de vazamento leve.",
            "preferred_date": "2026-12-19 09:00",
            "location": "Porto Alegre - Centro",
        },
    ).json()["quote"]["id"]

    cancelled = client.post(f"/api/quotes/{q2}/cancel", headers=c_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["quote"]["status"] == "cancelado"
