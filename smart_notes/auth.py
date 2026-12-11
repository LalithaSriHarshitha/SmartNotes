"""User accounts and login sessions (Version 2).

- Passwords are never stored. We store a salted PBKDF2-SHA256 hash
  (Python standard library), so a copied database does not reveal passwords.
- Logging in returns a random token. The browser sends it in every request as
  `Authorization: Bearer <token>`. The database stores only the token's SHA-256
  hash, so a copied database cannot be used to log in either.
- Tokens expire after SESSION_DAYS.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from .db import Database

PBKDF2_ITERATIONS = 200_000
SESSION_DAYS = 7
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
MIN_PASSWORD = 8


class AuthError(Exception):
    """Wrong username/password, or invalid/expired token."""


class UsernameTaken(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    _, iterations, salt_hex, digest_hex = stored.split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
    return hmac.compare_digest(digest.hex(), digest_hex)  # constant-time comparison


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class UserStore:
    def __init__(self, db: Database):
        self.db = db

    def register(self, username: str, password: str) -> dict:
        if not USERNAME_RE.match(username):
            raise ValueError("Username must be 3-30 characters: letters, digits or _.")
        if len(password) < MIN_PASSWORD:
            raise ValueError(f"Password must be at least {MIN_PASSWORD} characters.")
        try:
            with self.db.transaction() as con:
                cur = con.execute("INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                                  (username, hash_password(password), _now().isoformat(timespec="seconds")))
                return {"id": cur.lastrowid, "username": username}
        except sqlite3.IntegrityError as e:  # the UNIQUE constraint on username
            raise UsernameTaken(username) from e

    def get_by_username(self, username: str) -> dict | None:
        with self.db.connect() as con:
            row = con.execute("SELECT id, username FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None

    def login(self, username: str, password: str) -> str:
        """Check the password and return a new session token."""
        with self.db.connect() as con:
            row = con.execute("SELECT id, password_hash FROM users WHERE username = ?", (username,)).fetchone()
        # Same error for "no such user" and "wrong password", so the response
        # does not reveal which usernames exist.
        if row is None or not verify_password(password, row["password_hash"]):
            raise AuthError("Wrong username or password.")
        token = secrets.token_urlsafe(32)
        expires = (_now() + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
        with self.db.transaction() as con:
            con.execute("DELETE FROM sessions WHERE expires_at < ?", (_now().isoformat(timespec="seconds"),))
            con.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                        (_token_hash(token), row["id"], expires))
        return token

    def user_for_token(self, token: str) -> dict:
        with self.db.connect() as con:
            row = con.execute(
                "SELECT u.id, u.username FROM sessions s JOIN users u ON u.id = s.user_id "
                "WHERE s.token_hash = ? AND s.expires_at > ?",
                (_token_hash(token), _now().isoformat(timespec="seconds"))).fetchone()
        if row is None:
            raise AuthError("Not logged in, or the session has expired.")
        return dict(row)

    def logout(self, token: str) -> None:
        with self.db.transaction() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))
