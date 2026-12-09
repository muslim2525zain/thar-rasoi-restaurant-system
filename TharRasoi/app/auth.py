"""Registration, login, password hashing and session handling."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from dataclasses import dataclass, field

from .config import IDLE_TIMEOUT_SECONDS, LOCKOUT_SECONDS, MAX_FAILED_LOGINS
from .database import Database, DatabaseError

PBKDF2_ITERATIONS = 240_000
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,20}$")


class AuthError(Exception):
    """A message that is safe to show to the person using the app."""


def hash_password(password: str, salt: bytes | None = None, iterations: int = PBKDF2_ITERATIONS):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return digest.hex(), salt.hex(), iterations


def verify_password(password: str, pw_hash: str, salt_hex: str, iterations: int) -> bool:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), iterations)
    return hmac.compare_digest(digest.hex(), pw_hash)


def validate_username(username: str) -> str | None:
    if not USERNAME_RE.match(username):
        return "Username must be 3-20 characters: letters, numbers, dot or underscore."
    return None


def validate_password(password: str) -> str | None:
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    return None


@dataclass
class Session:
    token: str
    user_id: int
    username: str
    full_name: str
    started: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)

    def touch(self) -> None:
        self.last_activity = time.time()

    def idle_seconds(self) -> float:
        return time.time() - self.last_activity

    def is_expired(self, timeout: float = IDLE_TIMEOUT_SECONDS) -> bool:
        return self.idle_seconds() > timeout

    @property
    def display_name(self) -> str:
        return self.full_name.split()[0] if self.full_name else self.username


class AuthService:
    def __init__(self, db: Database):
        self.db = db

    def register(self, username: str, full_name: str, password: str, confirm: str) -> None:
        username, full_name = username.strip(), " ".join(full_name.split())
        if len(full_name) < 2:
            raise AuthError("Enter your full name.")
        for problem in (validate_username(username), validate_password(password)):
            if problem:
                raise AuthError(problem)
        if password != confirm:
            raise AuthError("Passwords do not match.")
        pw_hash, salt, iterations = hash_password(password)
        try:
            self.db.create_user(username, full_name, pw_hash, salt, iterations)
        except DatabaseError as exc:
            raise AuthError(str(exc)) from exc

    def login(self, username: str, password: str) -> Session:
        username = username.strip()
        if not username or not password:
            raise AuthError("Enter your username and password.")
        user = self.db.get_user(username)
        if user is None:
            # Same work and same message as a wrong password, so usernames are not revealed.
            hash_password(password)
            raise AuthError("Incorrect username or password.")
        now = time.time()
        if user["locked_until"] > now:
            raise AuthError(f"Too many attempts. Try again in {int(user['locked_until'] - now) + 1} seconds.")
        if not verify_password(password, user["password_hash"], user["salt"], user["iterations"]):
            locked = self.db.record_login_failure(user["id"], MAX_FAILED_LOGINS, LOCKOUT_SECONDS, now)
            if locked:
                raise AuthError(f"Too many attempts. Locked for {LOCKOUT_SECONDS} seconds.")
            raise AuthError("Incorrect username or password.")
        self.db.record_login_success(user["id"])
        token = self.db.create_session(user["id"])
        return Session(token, user["id"], user["username"], user["full_name"])

    def logout(self, session: Session, reason: str = "logout") -> None:
        self.db.end_session(session.token, reason)

    def touch(self, session: Session) -> None:
        session.touch()
        self.db.touch_session(session.token)
