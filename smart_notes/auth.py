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
USERNAME_RULE = "Username must be 3-30 characters: letters, numbers or _ (no spaces)."
MIN_PASSWORD = 8
MAX_DISPLAY_NAME = 50

# (check, message) pairs. The web page shows the same rules as a live checklist.
PASSWORD_RULES = [
    (lambda p: len(p) >= MIN_PASSWORD, f"at least {MIN_PASSWORD} characters"),
    (lambda p: any(c.isupper() for c in p), "one capital letter (A-Z)"),
    (lambda p: any(c.islower() for c in p), "one small letter (a-z)"),
    (lambda p: any(c.isdigit() for c in p), "one number (0-9)"),
    (lambda p: any(not c.isalnum() and not c.isspace() for c in p), "one special character (e.g. ! @ # $ %)"),
]


def password_problems(password: str) -> list[str]:
    """The rules this password does not meet (empty list = strong enough)."""
    return [message for check, message in PASSWORD_RULES if not check(password)]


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

    def register(self, username: str, password: str, display_name: str = "") -> dict:
        if not USERNAME_RE.match(username):
            raise ValueError(USERNAME_RULE)
        missing = password_problems(password)
        if missing:
            raise ValueError("Password needs " + ", ".join(missing) + ".")
        display_name = " ".join(display_name.split())  # trim and collapse spaces
        if len(display_name) > MAX_DISPLAY_NAME:
            raise ValueError(f"Name must be at most {MAX_DISPLAY_NAME} characters.")
        try:
            with self.db.transaction() as con:
                cur = con.execute(
                    "INSERT INTO users (username, password_hash, display_name, created_at) VALUES (?, ?, ?, ?)",
                    (username, hash_password(password), display_name, _now().isoformat(timespec="seconds")))
                return {"id": cur.lastrowid, "username": username, "display_name": display_name}
        except sqlite3.IntegrityError as e:  # the UNIQUE constraint on username
            raise UsernameTaken(username) from e

    def get_by_username(self, username: str) -> dict | None:
        with self.db.connect() as con:
            row = con.execute("SELECT id, username FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None

    def profile(self, user_id: int) -> dict:
        with self.db.connect() as con:
            row = con.execute("SELECT username, display_name, created_at FROM users WHERE id = ?",
                              (user_id,)).fetchone()
            sessions = con.execute("SELECT COUNT(*) FROM sessions WHERE user_id = ? AND expires_at > ?",
                                   (user_id, _now().isoformat(timespec="seconds"))).fetchone()[0]
        return {**dict(row), "active_sessions": sessions}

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
