"""Rotas de categorias de serviços residenciais (/api/categories)."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends

from app.database import get_db

router = APIRouter(prefix="/api/categories", tags=["Categorias"])


@router.get("")
def list_categories(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Lista todas as categorias com contagem de serviços ativos."""
    rows = conn.execute(
        """
        SELECT
            c.id,
            c.slug,
            c.name,
            c.description,
            c.icon,
            COUNT(s.id) AS active_services_count
        FROM categories c
        LEFT JOIN services s
            ON s.category_id = c.id AND s.is_active = 1
        GROUP BY c.id
        ORDER BY c.id
        """
    ).fetchall()
    return {"categories": [dict(row) for row in rows]}
