"""Keamanan: hashing password dengan bcrypt dan pembuatan token JWT."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.errors import UnauthorizedError

ALGORITHM = "HS256"
# Jumlah putaran bcrypt. Semakin tinggi semakin aman tetapi lebih lambat. Tes menurunkannya.
BCRYPT_ROUNDS = 12


def hash_password(password: str) -> str:
    """Mengubah password menjadi hash. Password asli tidak pernah disimpan."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(username: str, role: str, secret_key: str, expire_minutes: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=expire_minutes),
    }
    return jwt.encode(payload, secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str, secret_key: str) -> dict:
    try:
        return jwt.decode(token, secret_key, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Sesi sudah berakhir. Silakan login kembali.") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Token tidak valid.") from exc
