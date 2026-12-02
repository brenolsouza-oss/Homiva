"""Utilitários de hash de senha, JWT e dependências de autenticação."""

import hashlib
import hmac
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET

PBKDF2_ITERATIONS = 200_000
_bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Gera hash PBKDF2-HMAC-SHA256 com salt aleatório por usuário."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Valida senha em texto plano contra o hash armazenado."""
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return hmac.compare_digest(candidate, expected)


def create_access_token(user_id: int, email: str) -> str:
    """Cria um token JWT assinado para o usuário autenticado."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decodifica e valida assinatura/expiração do token JWT."""
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação inválido ou expirado.",
        ) from exc


def fetch_user_with_profile_flag(
    conn: sqlite3.Connection,
    user_id: int,
) -> dict[str, Any] | None:
    """Busca usuário e indica se possui perfil profissional ativo."""
    row = conn.execute(
        """
        SELECT
            u.id,
            u.name,
            u.email,
            u.created_at,
            COALESCE(p.is_active, 0) AS has_professional_profile
        FROM users u
        LEFT JOIN professional_profiles p ON p.user_id = u.id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["has_professional_profile"] = bool(data["has_professional_profile"])
    return data


def _resolve_user(
    credentials: HTTPAuthorizationCredentials | None,
    conn: sqlite3.Connection,
    required: bool,
) -> dict[str, Any] | None:
    if credentials is None:
        if required:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Autenticação necessária.",
            )
        return None

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido.",
        ) from exc

    user = fetch_user_with_profile_flag(conn, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado.",
        )
    return user


# Importação tardia para evitar ciclo com database.py na inicialização do módulo.
def get_db_dependency():
    from app.database import get_db

    yield from get_db()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    conn: sqlite3.Connection = Depends(get_db_dependency),
) -> dict[str, Any]:
    """Dependência FastAPI que exige usuário autenticado."""
    user = _resolve_user(credentials, conn, required=True)
    assert user is not None
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    conn: sqlite3.Connection = Depends(get_db_dependency),
) -> dict[str, Any] | None:
    """Dependência FastAPI que retorna o usuário autenticado se o token for enviado."""
    return _resolve_user(credentials, conn, required=False)
