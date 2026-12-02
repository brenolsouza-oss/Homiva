"""Rotas de anúncios e busca por compatibilidade (/api/services, /api/my/services)."""

import sqlite3
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.database import get_db, now_iso
from app.routers.profile import fetch_provider_stats
from app.schemas import ServiceCreateRequest, ServiceUpdateRequest
from app.security import get_current_user

router = APIRouter(tags=["Serviços"])

SortOption = Literal["compatibility", "rating", "price_asc", "price_desc", "recent"]


def _compute_compatibility(
    item: dict[str, Any],
    q: str | None,
    city: str | None,
    min_price: float | None,
    max_price: float | None,
) -> int:
    """Calcula pontuação determinística de compatibilidade (0–100)."""
    score = 45.0

    # Reputação e volume de avaliações
    avg_rating = float(item["avg_rating"])
    review_count = int(item["review_count"])
    if review_count > 0:
        score += (avg_rating / 5.0) * 25.0 + min(review_count, 5) * 1.5
    else:
        score += 12.0

    # Correspondência textual ponderada (título > descrição/categoria > especialidades)
    if q:
        term = q.strip().lower()
        title_l = item["title"].lower()
        spec_l = (item.get("provider_specialties") or "").lower()
        desc_l = item["description"].lower()
        cat_l = item["category_name"].lower()
        if term in title_l:
            score += 22.0
        elif term in desc_l or term in cat_l:
            score += 12.0
        if term in spec_l:
            score += 6.0

    # Correspondência geográfica
    if city:
        city_term = city.strip().lower()
        if city_term == item["city"].lower():
            score += 10.0
        elif city_term in item["city"].lower() or city_term in item["neighborhood"].lower():
            score += 7.0

    # Adequação à faixa de preço informada
    price = float(item["base_price"])
    if max_price is not None and price <= max_price:
        score += 5.0
    if min_price is not None and price >= min_price:
        score += 2.0

    return min(100, int(round(score)))


def _require_active_professional(conn: sqlite3.Connection, user_id: int) -> None:
    profile = conn.execute(
        "SELECT is_active FROM professional_profiles WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if profile is None or not profile["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ative seu perfil profissional antes de anunciar serviços.",
        )


def _fetch_owned_service(
    conn: sqlite3.Connection,
    service_id: int,
    user_id: int,
) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Serviço não encontrado.",
        )
    if int(row["provider_id"]) != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para alterar este anúncio.",
        )
    return row


def _validate_category(conn: sqlite3.Connection, category_id: int) -> None:
    cat = conn.execute("SELECT id FROM categories WHERE id = ?", (category_id,)).fetchone()
    if cat is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Categoria não encontrada.",
        )


@router.get("/api/services")
def search_services(
    q: str | None = Query(default=None, max_length=120),
    category_id: int | None = Query(default=None, gt=0),
    city: str | None = Query(default=None, max_length=80),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    sort: SortOption = Query(default="compatibility"),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Busca anúncios ativos e ordena por compatibilidade, avaliação ou preço."""
    clauses = ["s.is_active = 1", "p.is_active = 1"]
    params: list[Any] = []

    if category_id is not None:
        clauses.append("s.category_id = ?")
        params.append(category_id)
    if city:
        like_city = f"%{city.strip()}%"
        clauses.append("(LOWER(s.city) LIKE LOWER(?) OR LOWER(s.neighborhood) LIKE LOWER(?))")
        params.extend([like_city, like_city])
    if min_price is not None:
        clauses.append("s.base_price >= ?")
        params.append(min_price)
    if max_price is not None:
        clauses.append("s.base_price <= ?")
        params.append(max_price)
    if q:
        like_q = f"%{q.strip()}%"
        clauses.append(
            """(
                LOWER(s.title) LIKE LOWER(?)
                OR LOWER(s.description) LIKE LOWER(?)
                OR LOWER(c.name) LIKE LOWER(?)
                OR LOWER(p.display_name) LIKE LOWER(?)
                OR LOWER(p.specialties) LIKE LOWER(?)
            )"""
        )
        params.extend([like_q, like_q, like_q, like_q, like_q])

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"""
        SELECT
            s.*,
            c.name AS category_name,
            c.slug AS category_slug,
            c.icon AS category_icon,
            p.display_name AS provider_name,
            p.specialties AS provider_specialties,
            COALESCE(ROUND(AVG(r.rating), 2), 0.0) AS avg_rating,
            COUNT(r.id) AS review_count
        FROM services s
        JOIN categories c ON c.id = s.category_id
        JOIN professional_profiles p ON p.user_id = s.provider_id
        LEFT JOIN reviews r ON r.provider_id = s.provider_id
        WHERE {where_sql}
        GROUP BY s.id
        """,
        params,
    ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["is_active"] = bool(item["is_active"])
        item["avg_rating"] = float(item["avg_rating"])
        item["review_count"] = int(item["review_count"])
        if min_rating is not None and min_rating > 0 and item["avg_rating"] < min_rating:
            continue
        item["compatibility_score"] = _compute_compatibility(
            item, q=q, city=city, min_price=min_price, max_price=max_price
        )
        results.append(item)

    if sort == "compatibility":
        results.sort(key=lambda x: (x["compatibility_score"], x["avg_rating"], -x["base_price"]), reverse=True)
    elif sort == "rating":
        results.sort(key=lambda x: (x["avg_rating"], x["review_count"]), reverse=True)
    elif sort == "price_asc":
        results.sort(key=lambda x: x["base_price"])
    elif sort == "price_desc":
        results.sort(key=lambda x: x["base_price"], reverse=True)
    elif sort == "recent":
        results.sort(key=lambda x: x["id"], reverse=True)

    return {"services": results, "total": len(results)}


@router.get("/api/my/services")
def list_my_services(
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Lista todos os anúncios pertencentes ao usuário autenticado."""
    rows = conn.execute(
        """
        SELECT s.*, c.name AS category_name, c.icon AS category_icon
        FROM services s
        JOIN categories c ON c.id = s.category_id
        WHERE s.provider_id = ?
        ORDER BY s.id DESC
        """,
        (current_user["id"],),
    ).fetchall()
    services = []
    for row in rows:
        item = dict(row)
        item["is_active"] = bool(item["is_active"])
        services.append(item)
    return {"services": services}


@router.get("/api/services/{service_id}")
def get_service_detail(
    service_id: int,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Retorna detalhes completos de um serviço, perfil do profissional e avaliações."""
    row = conn.execute(
        """
        SELECT
            s.*,
            c.name AS category_name,
            c.icon AS category_icon,
            p.display_name AS provider_name,
            p.bio AS provider_bio,
            p.city AS provider_city,
            p.neighborhoods AS provider_neighborhoods,
            p.specialties AS provider_specialties
        FROM services s
        JOIN categories c ON c.id = s.category_id
        JOIN professional_profiles p ON p.user_id = s.provider_id
        WHERE s.id = ?
        """,
        (service_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Serviço não encontrado.",
        )

    service = dict(row)
    service["is_active"] = bool(service["is_active"])
    stats = fetch_provider_stats(conn, int(service["provider_id"]))

    reviews = [
        dict(r)
        for r in conn.execute(
            """
            SELECT r.id, r.rating, r.comment, r.created_at, u.name AS client_name
            FROM reviews r
            JOIN users u ON u.id = r.client_id
            WHERE r.provider_id = ?
            ORDER BY r.id DESC
            LIMIT 10
            """,
            (service["provider_id"],),
        ).fetchall()
    ]

    return {
        "service": {**service, **stats},
        "reviews": reviews,
    }


@router.post("/api/services", status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Cria novo anúncio de serviço para usuário com perfil profissional ativo."""
    _require_active_professional(conn, current_user["id"])
    _validate_category(conn, payload.category_id)

    cursor = conn.execute(
        """
        INSERT INTO services (
            provider_id, category_id, title, description, city, neighborhood,
            base_price, price_unit, availability, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (
            current_user["id"],
            payload.category_id,
            payload.title.strip(),
            payload.description.strip(),
            payload.city.strip(),
            payload.neighborhood.strip(),
            payload.base_price,
            payload.price_unit.strip(),
            payload.availability.strip(),
            now_iso(),
        ),
    )
    conn.commit()
    service_id = int(cursor.lastrowid)
    return get_service_detail(service_id, conn)


def _update_service_record(
    service_id: int,
    payload: ServiceUpdateRequest,
    current_user: dict[str, Any],
    conn: sqlite3.Connection,
) -> dict[str, Any]:
    _fetch_owned_service(conn, service_id, current_user["id"])
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return get_service_detail(service_id, conn)

    if "category_id" in updates and updates["category_id"] is not None:
        _validate_category(conn, updates["category_id"])

    column_values: list[tuple[str, Any]] = []
    for field, value in updates.items():
        if field == "is_active" and value is not None:
            column_values.append(("is_active", int(value)))
        elif isinstance(value, str):
            column_values.append((field, value.strip()))
        else:
            column_values.append((field, value))

    set_sql = ", ".join(f"{col} = ?" for col, _ in column_values)
    params = [val for _, val in column_values] + [service_id]
    conn.execute(f"UPDATE services SET {set_sql} WHERE id = ?", params)
    conn.commit()
    return get_service_detail(service_id, conn)


@router.put("/api/services/{service_id}")
def replace_service(
    service_id: int,
    payload: ServiceUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Atualiza anúncio de serviço pertencente ao usuário."""
    return _update_service_record(service_id, payload, current_user, conn)


@router.patch("/api/services/{service_id}")
def patch_service(
    service_id: int,
    payload: ServiceUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Atualiza parcialmente anúncio de serviço pertencente ao usuário."""
    return _update_service_record(service_id, payload, current_user, conn)


@router.delete("/api/services/{service_id}")
def delete_service(
    service_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Remove anúncio ou recusa remoção se houver orçamentos em andamento."""
    _fetch_owned_service(conn, service_id, current_user["id"])
    active_quotes = conn.execute(
        """
        SELECT COUNT(*) FROM quotes
        WHERE service_id = ? AND status IN ('pendente', 'proposta_enviada', 'aceito')
        """,
        (service_id,),
    ).fetchone()[0]
    if active_quotes > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pause o anúncio em vez de excluir enquanto houver orçamentos em andamento.",
        )

    conn.execute("DELETE FROM services WHERE id = ?", (service_id,))
    conn.commit()
    return {"deleted": True, "service_id": service_id}
