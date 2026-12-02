"""Rotas de autenticação e conta única (/api/auth)."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_db, now_iso
from app.schemas import AuthResponse, UserLoginRequest, UserOut, UserRegisterRequest
from app.security import (
    create_access_token,
    fetch_user_with_profile_flag,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Cadastra nova conta única e retorna token JWT."""
    email = payload.email.strip().lower()
    existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta cadastrada com este e-mail.",
        )

    password_hash = hash_password(payload.password)
    cursor = conn.execute(
        "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (payload.name.strip(), email, password_hash, now_iso()),
    )
    conn.commit()
    user_id = int(cursor.lastrowid)
    user = fetch_user_with_profile_flag(conn, user_id)
    assert user is not None

    token = create_access_token(user_id=user["id"], email=user["email"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/login", response_model=AuthResponse)
def login(
    payload: UserLoginRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Autentica usuário por e-mail e senha."""
    email = payload.email.strip().lower()
    row = conn.execute(
        "SELECT id, email, password_hash FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    if row is None or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha incorretos.",
        )

    user = fetch_user_with_profile_flag(conn, int(row["id"]))
    assert user is not None
    token = create_access_token(user_id=user["id"], email=user["email"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me", response_model=UserOut)
def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Retorna os dados da conta autenticada atual."""
    return current_user
