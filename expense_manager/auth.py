"""Account registration and password authentication."""
import re
import secrets
import sqlite3

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from email_validator import EmailNotValidError, validate_email

from .database import connect


class AuthService:
    def __init__(self, database_url):
        self.database_url = database_url
        self._hasher = PasswordHasher()
        self._dummy_hash = self._hasher.hash(secrets.token_urlsafe(32))
        if database_url.startswith(("postgresql://", "postgres://")):
            connection = connect(database_url, check_same_thread=False)
            connection.close()
        else:
            self._initialize_sqlite_users()

    def _initialize_sqlite_users(self):
        connection = connect(self.database_url, check_same_thread=False)
        try:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS users (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       full_name TEXT NOT NULL,
                       email TEXT NOT NULL UNIQUE,
                       password_hash TEXT NOT NULL,
                       created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                   )"""
            )
            connection.commit()
        finally:
            connection.close()

    @staticmethod
    def _normalize_email(email):
        if not isinstance(email, str):
            raise ValueError("Enter a valid email address.")
        try:
            return validate_email(email.strip(), check_deliverability=False).normalized.lower()
        except EmailNotValidError as error:
            raise ValueError("Enter a valid email address.") from error

    @classmethod
    def _validate_registration(cls, full_name, email, password):
        if not isinstance(full_name, str):
            raise ValueError("Enter your full name.")
        name = re.sub(r"\s+", " ", full_name).strip()
        if len(name) < 2 or len(name) > 100 or any(ord(char) < 32 for char in name):
            raise ValueError("Full name must be between 2 and 100 characters.")
        normalized_email = cls._normalize_email(email)
        if not isinstance(password, str) or not 12 <= len(password) <= 128:
            raise ValueError("Password must be between 12 and 128 characters.")
        return name, normalized_email

    def register(self, full_name, email, password):
        name, normalized_email = self._validate_registration(full_name, email, password)
        connection = connect(
            self.database_url,
            check_same_thread=False,
            initialize_schema=not self.database_url.startswith(("postgresql://", "postgres://")),
        )
        try:
            existing = connection.execute(
                "SELECT id FROM users WHERE email=?", (normalized_email,)
            ).fetchone()
            if existing is not None:
                raise ValueError("An account with that email already exists.")
            password_hash = self._hasher.hash(password)
            try:
                cursor = connection.execute(
                    "INSERT INTO users (full_name, email, password_hash) VALUES (?,?,?)",
                    (name, normalized_email, password_hash),
                )
                connection.commit()
            except sqlite3.IntegrityError as error:
                raise ValueError("An account with that email already exists.") from error
            except psycopg.errors.UniqueViolation as error:
                raise ValueError("An account with that email already exists.") from error
            return {"id": cursor.lastrowid, "full_name": name, "email": normalized_email}
        finally:
            connection.close()

    def authenticate(self, email, password):
        if not isinstance(password, str) or not password or len(password) > 128:
            return None
        try:
            normalized_email = self._normalize_email(email)
        except ValueError:
            normalized_email = None

        connection = connect(
            self.database_url,
            check_same_thread=False,
            initialize_schema=not self.database_url.startswith(("postgresql://", "postgres://")),
        )
        try:
            user = None
            if normalized_email is not None:
                user = connection.execute(
                    "SELECT id, full_name, email, password_hash FROM users WHERE email=?",
                    (normalized_email,),
                ).fetchone()
            encoded = user["password_hash"] if user is not None else self._dummy_hash
            try:
                self._hasher.verify(encoded, password)
            except VerificationError:
                return None
            if user is None:
                return None
            if self._hasher.check_needs_rehash(encoded):
                connection.execute(
                    "UPDATE users SET password_hash=? WHERE id=?",
                    (self._hasher.hash(password), user["id"]),
                )
                connection.commit()
            return {"id": user["id"], "full_name": user["full_name"], "email": user["email"]}
        finally:
            connection.close()
