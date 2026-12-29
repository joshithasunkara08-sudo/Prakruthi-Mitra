import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

DB_PATH = os.getenv("AUTH_DB_PATH", "farmers.db")
AUTH_SECRET = os.getenv("AUTH_SECRET", "dev-secret-change-in-prod")
TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


def init_auth_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS farmers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL UNIQUE,
                village TEXT DEFAULT '',
                preferred_lang TEXT DEFAULT 'te-IN',
                password_hash TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt_hex: str | None = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, expected_hex = stored.split("$", 1)
    except ValueError:
        return False
    computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000)
    return hmac.compare_digest(computed.hex(), expected_hex)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_token(farmer_id: int, phone: str) -> str:
    payload = {"sub": farmer_id, "phone": phone, "exp": int(time.time()) + TOKEN_TTL_SECONDS}
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = _b64url_encode(hmac.new(AUTH_SECRET.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def decode_token(token: str) -> dict:
    try:
        body, sig = token.split(".", 1)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token format")
    expected_sig = _b64url_encode(
        hmac.new(AUTH_SECRET.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token signature")
    payload = json.loads(_b64url_decode(body).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    return payload


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=6, max_length=128)
    village: str = Field(default="", max_length=100)
    preferred_lang: str = Field(default="te-IN")


class LoginRequest(BaseModel):
    phone: str
    password: str


def register_farmer(req: RegisterRequest) -> dict:
    init_auth_db()
    phone = req.phone.strip()
    pw_hash = _hash_password(req.password)
    now = int(time.time())
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.execute(
                """
                INSERT INTO farmers (full_name, phone, village, preferred_lang, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (req.full_name.strip(), phone, req.village.strip(), req.preferred_lang, pw_hash, now),
            )
            conn.commit()
            farmer_id = cur.lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Phone number already registered")

    token = create_token(farmer_id, phone)
    return {
        "access_token": token,
        "token_type": "bearer",
        "farmer": {
            "id": farmer_id,
            "full_name": req.full_name.strip(),
            "phone": phone,
            "village": req.village.strip(),
            "preferred_lang": req.preferred_lang,
        },
    }


def login_farmer(req: LoginRequest) -> dict:
    init_auth_db()
    phone = req.phone.strip()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM farmers WHERE phone = ?", (phone,)).fetchone()

    if not row or not _verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid phone number or password")

    token = create_token(row["id"], row["phone"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "farmer": {
            "id": row["id"],
            "full_name": row["full_name"],
            "phone": row["phone"],
            "village": row["village"],
            "preferred_lang": row["preferred_lang"],
        },
    }


def get_current_farmer(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_token(token)

    init_auth_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, full_name, phone, village, preferred_lang FROM farmers WHERE id = ?",
            (payload["sub"],),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Farmer not found")
    return dict(row)