"""Rotas de avaliações pós-conclusão (/api/reviews, /api/professionals/{id}/reviews)."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_db, now_iso
from app.schemas import ReviewCreateRequest
from app.security import get_current_user

router = APIRouter(tags=["Avaliações"])


@router.post("/api/reviews", status_code=status.HTTP_201_CREATED)
def create_review(
    payload: ReviewCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Cria avaliação do cliente para um orçamento concluído."""
    quote = conn.execute(
        "SELECT id, service_id, client_id, provider_id, status FROM quotes WHERE id = ?",
        (payload.quote_id,),
    ).fetchone()
    if quote is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orçamento não encontrado.",
        )

    if int(quote["client_id"]) != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o cliente contratante pode avaliar este serviço.",
        )

    if quote["status"] != "concluido":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A avaliação só pode ser enviada após a conclusão do serviço.",
        )

    already_reviewed = conn.execute(
        "SELECT id FROM reviews WHERE quote_id = ?",
        (payload.quote_id,),
    ).fetchone()
    if already_reviewed is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este serviço já foi avaliado.",
        )

    ts = now_iso()
    cursor = conn.execute(
        """
        INSERT INTO reviews (
            quote_id, service_id, client_id, provider_id, rating, comment, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            quote["id"],
            quote["service_id"],
            current_user["id"],
            quote["provider_id"],
            payload.rating,
            payload.comment.strip(),
            ts,
        ),
    )
    conn.commit()
    review = conn.execute(
        """
        SELECT r.*, u.name AS client_name
        FROM reviews r
        JOIN users u ON u.id = r.client_id
        WHERE r.id = ?
        """,
        (cursor.lastrowid,),
    ).fetchone()
    assert review is not None
    return {"review": dict(review)}


@router.get("/api/professionals/{user_id}/reviews")
def list_professional_reviews(
    user_id: int,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Lista avaliações públicas recebidas por um profissional."""
    rows = conn.execute(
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
    return {"reviews": [dict(r) for r in rows]}
