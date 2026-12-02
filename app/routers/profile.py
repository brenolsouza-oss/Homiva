"""Rotas de perfil profissional próprio e visualização pública (/api/profile, /api/professionals)."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_db, now_iso
from app.schemas import ProfessionalProfileUpsert
from app.security import get_current_user

router = APIRouter(tags=["Perfil Profissional"])


def fetch_provider_stats(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    """Calcula média de avaliação, total de reviews e serviços concluídos do prestador."""
    review_stats = conn.execute(
        """
        SELECT
            COALESCE(ROUND(AVG(rating), 2), 0.0) AS avg_rating,
            COUNT(*) AS review_count
        FROM reviews
        WHERE provider_id = ?
        """,
        (user_id,),
    ).fetchone()
    completed_count = conn.execute(
        "SELECT COUNT(*) FROM quotes WHERE provider_id = ? AND status = 'concluido'",
        (user_id,),
    ).fetchone()[0]
    return {
        "avg_rating": float(review_stats["avg_rating"]),
        "review_count": int(review_stats["review_count"]),
        "completed_jobs": int(completed_count),
    }


@router.get("/api/profile")
def get_my_profile(
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Retorna o perfil profissional do usuário autenticado (ou null se ainda não ativado)."""
    row = conn.execute(
        "SELECT * FROM professional_profiles WHERE user_id = ?",
        (current_user["id"],),
    ).fetchone()
    if row is None:
        return {"profile": None}
    profile = dict(row)
    profile["is_active"] = bool(profile["is_active"])
    return {"profile": profile}


@router.put("/api/profile")
def upsert_my_profile(
    payload: ProfessionalProfileUpsert,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Cria ou atualiza o perfil profissional na conta única do usuário."""
    ts = now_iso()
    conn.execute(
        """
        INSERT INTO professional_profiles (
            user_id, display_name, bio, city, neighborhoods, specialties, phone, is_active, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            display_name = excluded.display_name,
            bio = excluded.bio,
            city = excluded.city,
            neighborhoods = excluded.neighborhoods,
            specialties = excluded.specialties,
            phone = excluded.phone,
            is_active = excluded.is_active,
            updated_at = excluded.updated_at
        """,
        (
            current_user["id"],
            payload.display_name.strip(),
            payload.bio.strip(),
            payload.city.strip(),
            payload.neighborhoods.strip(),
            payload.specialties.strip(),
            payload.phone.strip(),
            int(payload.is_active),
            ts,
        ),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM professional_profiles WHERE user_id = ?",
        (current_user["id"],),
    ).fetchone()
    assert row is not None
    profile = dict(row)
    profile["is_active"] = bool(profile["is_active"])
    return {"profile": profile}


@router.get("/api/professionals/{user_id}")
def get_public_professional(
    user_id: int,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Retorna perfil público do profissional, anúncios ativos e avaliações."""
    row = conn.execute(
        """
        SELECT p.*, u.name AS account_name
        FROM professional_profiles p
        JOIN users u ON u.id = p.user_id
        WHERE p.user_id = ? AND p.is_active = 1
        """,
        (user_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Perfil profissional não encontrado ou inativo.",
        )

    profile = dict(row)
    profile["is_active"] = bool(profile["is_active"])
    stats = fetch_provider_stats(conn, user_id)

    services = [
        dict(s)
        for s in conn.execute(
            """
            SELECT s.*, c.name AS category_name, c.icon AS category_icon
            FROM services s
            JOIN categories c ON c.id = s.category_id
            WHERE s.provider_id = ? AND s.is_active = 1
            ORDER BY s.id DESC
            """,
            (user_id,),
        ).fetchall()
    ]
    for item in services:
        item["is_active"] = bool(item["is_active"])

    reviews = [
        dict(r)
        for r in conn.execute(
            """
            SELECT r.id, r.rating, r.comment, r.created_at, u.name AS client_name, s.title AS service_title
            FROM reviews r
            JOIN users u ON u.id = r.client_id
            JOIN services s ON s.id = r.service_id
            WHERE r.provider_id = ?
            ORDER BY r.id DESC
            """,
            (user_id,),
        ).fetchall()
    ]

    return {
        "professional": {**profile, **stats},
        "services": services,
        "reviews": reviews,
    }
