"""Rotas do ciclo de solicitação e proposta de orçamento (/api/quotes)."""

import sqlite3
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.database import get_db, now_iso
from app.schemas import QuoteCreateRequest, QuoteProposalRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/quotes", tags=["Orçamentos"])

QuoteRole = Literal["client", "provider"]

# Mapeamento uniforme de transições permitidas por ação e papel.
TRANSITION_RULES: dict[str, dict[str, tuple[set[str], str]]] = {
    "accept": {
        "client": ({"proposta_enviada"}, "aceito"),
    },
    "reject": {
        "provider": ({"pendente"}, "recusado"),
        "client": ({"proposta_enviada"}, "recusado"),
    },
    "complete": {
        "client": ({"aceito"}, "concluido"),
        "provider": ({"aceito"}, "concluido"),
    },
    "cancel": {
        "client": ({"pendente", "proposta_enviada", "aceito"}, "cancelado"),
        "provider": ({"pendente", "proposta_enviada", "aceito"}, "cancelado"),
    },
}


def _fetch_quote_enriched(conn: sqlite3.Connection, quote_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT
            q.*,
            s.title AS service_title,
            s.base_price AS service_base_price,
            s.price_unit AS service_price_unit,
            c.name AS category_name,
            cu.name AS client_name,
            COALESCE(p.display_name, pu.name) AS provider_name,
            EXISTS(SELECT 1 FROM reviews r WHERE r.quote_id = q.id) AS has_review
        FROM quotes q
        JOIN services s ON s.id = q.service_id
        JOIN categories c ON c.id = s.category_id
        JOIN users cu ON cu.id = q.client_id
        JOIN users pu ON pu.id = q.provider_id
        LEFT JOIN professional_profiles p ON p.user_id = q.provider_id
        WHERE q.id = ?
        """,
        (quote_id,),
    ).fetchone()
    if row is None:
        return None
    item = dict(row)
    item["has_review"] = bool(item["has_review"])
    return item


def _get_participant_role(quote: dict[str, Any], user_id: int) -> str:
    if int(quote["client_id"]) == user_id:
        return "client"
    if int(quote["provider_id"]) == user_id:
        return "provider"
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Você não participa deste orçamento.",
    )


def _apply_quote_transition(
    conn: sqlite3.Connection,
    quote_id: int,
    user_id: int,
    action: str,
) -> dict[str, Any]:
    quote = _fetch_quote_enriched(conn, quote_id)
    if quote is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orçamento não encontrado.",
        )

    role = _get_participant_role(quote, user_id)
    role_rules = TRANSITION_RULES[action]
    if role not in role_rules:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seu papel neste orçamento não permite esta ação.",
        )

    allowed_from, target_status = role_rules[role]
    if quote["status"] not in allowed_from:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transição inválida a partir do status '{quote['status']}'.",
        )

    conn.execute(
        "UPDATE quotes SET status = ?, updated_at = ? WHERE id = ?",
        (target_status, now_iso(), quote_id),
    )
    conn.commit()
    updated = _fetch_quote_enriched(conn, quote_id)
    assert updated is not None
    return {"quote": updated}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_quote(
    payload: QuoteCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Cria nova solicitação de orçamento para um serviço ativo."""
    service = conn.execute(
        "SELECT id, provider_id, is_active FROM services WHERE id = ?",
        (payload.service_id,),
    ).fetchone()
    if service is None or not service["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Serviço não encontrado ou indisponível.",
        )

    if int(service["provider_id"]) == current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Você não pode solicitar orçamento para um serviço próprio.",
        )

    ts = now_iso()
    cursor = conn.execute(
        """
        INSERT INTO quotes (
            service_id, client_id, provider_id, description, preferred_date,
            location, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'pendente', ?, ?)
        """,
        (
            payload.service_id,
            current_user["id"],
            int(service["provider_id"]),
            payload.description.strip(),
            payload.preferred_date.strip(),
            payload.location.strip(),
            ts,
            ts,
        ),
    )
    conn.commit()
    quote = _fetch_quote_enriched(conn, int(cursor.lastrowid))
    assert quote is not None
    return {"quote": quote}


@router.get("")
def list_quotes(
    role: QuoteRole = Query(default="client"),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Lista orçamentos do usuário como cliente ou como profissional."""
    column = "q.client_id" if role == "client" else "q.provider_id"
    clauses = [f"{column} = ?"]
    params: list[Any] = [current_user["id"]]

    if status_filter:
        clauses.append("q.status = ?")
        params.append(status_filter)

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"""
        SELECT
            q.*,
            s.title AS service_title,
            s.base_price AS service_base_price,
            s.price_unit AS service_price_unit,
            c.name AS category_name,
            cu.name AS client_name,
            COALESCE(p.display_name, pu.name) AS provider_name,
            EXISTS(SELECT 1 FROM reviews r WHERE r.quote_id = q.id) AS has_review
        FROM quotes q
        JOIN services s ON s.id = q.service_id
        JOIN categories c ON c.id = s.category_id
        JOIN users cu ON cu.id = q.client_id
        JOIN users pu ON pu.id = q.provider_id
        LEFT JOIN professional_profiles p ON p.user_id = q.provider_id
        WHERE {where_sql}
        ORDER BY q.id DESC
        """,
        params,
    ).fetchall()
    quotes = []
    for row in rows:
        item = dict(row)
        item["has_review"] = bool(item["has_review"])
        quotes.append(item)
    return {"quotes": quotes}


@router.post("/{quote_id}/proposal")
def send_proposal(
    quote_id: int,
    payload: QuoteProposalRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Profissional envia proposta com valor e prazo para solicitação pendente."""
    quote = _fetch_quote_enriched(conn, quote_id)
    if quote is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orçamento não encontrado.",
        )

    role = _get_participant_role(quote, current_user["id"])
    if role != "provider":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o profissional anunciado pode enviar proposta.",
        )

    if quote["status"] != "pendente":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Só é possível enviar proposta para solicitações pendentes.",
        )

    conn.execute(
        """
        UPDATE quotes
        SET status = 'proposta_enviada',
            proposed_price = ?,
            proposal_notes = ?,
            estimated_duration = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (
            payload.proposed_price,
            payload.proposal_notes.strip(),
            payload.estimated_duration.strip(),
            now_iso(),
            quote_id,
        ),
    )
    conn.commit()
    updated = _fetch_quote_enriched(conn, quote_id)
    assert updated is not None
    return {"quote": updated}


@router.post("/{quote_id}/accept")
def accept_quote(
    quote_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Cliente aceita a proposta enviada pelo profissional."""
    return _apply_quote_transition(conn, quote_id, current_user["id"], "accept")


@router.post("/{quote_id}/reject")
def reject_quote(
    quote_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Profissional recusa solicitação pendente ou cliente recusa proposta enviada."""
    return _apply_quote_transition(conn, quote_id, current_user["id"], "reject")


@router.post("/{quote_id}/complete")
def complete_quote(
    quote_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Marca orçamento aceito como concluído."""
    return _apply_quote_transition(conn, quote_id, current_user["id"], "complete")


@router.post("/{quote_id}/cancel")
def cancel_quote(
    quote_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Cancela orçamento antes da conclusão."""
    return _apply_quote_transition(conn, quote_id, current_user["id"], "cancel")
