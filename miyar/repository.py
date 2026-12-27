"""Local SQLite repository; domain operations are isolated from Streamlit UI."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4


class Repository(ABC):
    """Persistence contract intended to allow a later PostgreSQL adapter."""

    @abstractmethod
    def create_user(self, email: str, password: str, display_name: str) -> dict[str, Any]: ...

    @abstractmethod
    def authenticate(self, email: str, password: str) -> Optional[dict[str, Any]]: ...

    @abstractmethod
    def ensure_first_admin(self, email: str, password: str) -> bool: ...

    @abstractmethod
    def create_plan(self, actor_id: str, name: str, price_lyd: float, description: str) -> str: ...

    @abstractmethod
    def list_plans(self, include_inactive: bool = False) -> list[dict[str, Any]]: ...

    @abstractmethod
    def create_payment_request(
        self, user_id: str, plan_id: str, file_path: str, original_name: str
    ) -> tuple[str, str]: ...

    @abstractmethod
    def list_user_payments(self, user_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def list_pending_receipts(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    def verify_receipt(self, actor_id: str, receipt_id: str, approve: bool, note: str = "") -> None: ...

    @abstractmethod
    def receipt_path_for_owner(
        self, user_id: str, receipt_id: str, is_admin: bool = False
    ) -> Optional[str]: ...

    @abstractmethod
    def list_users(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    def save_dataset(
        self, user_id: str, name: str, filename: str, content: bytes,
        mapping: dict[str, Optional[str]], row_count: int, columns: list[str],
    ) -> str: ...

    @abstractmethod
    def list_datasets(self, user_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def get_dataset(self, user_id: str, dataset_id: str) -> Optional[dict[str, Any]]: ...

    @abstractmethod
    def update_dataset_mapping(
        self, user_id: str, dataset_id: str, mapping: dict[str, Optional[str]]
    ) -> None: ...

    @abstractmethod
    def delete_dataset(self, user_id: str, dataset_id: str) -> bool: ...


class SQLiteRepository(Repository):
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL, password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS plans (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, price_lyd REAL NOT NULL,
                    description TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1,
                    created_by TEXT NOT NULL REFERENCES users(id),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS subscriptions (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
                    plan_id TEXT NOT NULL REFERENCES plans(id), status TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS receipts (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
                    subscription_id TEXT NOT NULL REFERENCES subscriptions(id),
                    file_path TEXT NOT NULL, original_name TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending', note TEXT NOT NULL DEFAULT '',
                    verified_by TEXT REFERENCES users(id),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    verified_at TEXT
                );
                CREATE TABLE IF NOT EXISTS datasets (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    name TEXT NOT NULL, filename TEXT NOT NULL, content BLOB NOT NULL,
                    mapping_json TEXT NOT NULL, row_count INTEGER NOT NULL,
                    columns_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)

    @staticmethod
    def _password_digest(password: str, salt: bytes) -> str:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000).hex()

    @staticmethod
    def _user_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {key: row[key] for key in ("id", "email", "display_name", "role")}

    def create_user(self, email: str, password: str, display_name: str) -> dict[str, Any]:
        email = email.strip().lower()
        if len(password) < 12:
            raise ValueError("Password must contain at least 12 characters.")
        if "@" not in email or len(email) > 254:
            raise ValueError("Enter a valid email address.")
        salt = secrets.token_bytes(16)
        user_id = str(uuid4())
        with self._connect() as db:
            db.execute(
                "INSERT INTO users (id,email,display_name,password_hash,salt) VALUES (?,?,?,?,?)",
                (user_id, email, display_name.strip()[:100] or email, self._password_digest(password, salt), salt.hex()),
            )
        return {"id": user_id, "email": email, "display_name": display_name, "role": "user"}

    def authenticate(self, email: str, password: str) -> Optional[dict[str, Any]]:
        with self._connect() as db:
            row = db.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
        if not row:
            return None
        try:
            salt = bytes.fromhex(row["salt"])
            actual = self._password_digest(password, salt)
        except (ValueError, TypeError):
            return None
        return self._user_dict(row) if hmac.compare_digest(actual, row["password_hash"]) else None

    def ensure_first_admin(self, email: str, password: str) -> bool:
        """Create an admin only if that email has never been registered."""
        email = email.strip().lower()
        with self._connect() as db:
            exists = db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
            if exists:
                return False
            salt = secrets.token_bytes(16)
            db.execute(
                "INSERT INTO users (id,email,display_name,password_hash,salt,role) VALUES (?,?,?,?,?,'admin')",
                (str(uuid4()), email, "Administrator", self._password_digest(password, salt), salt.hex()),
            )
        return True

    def create_plan(self, actor_id: str, name: str, price_lyd: float, description: str) -> str:
        self._require_admin(actor_id)
        if not name.strip() or price_lyd < 0:
            raise ValueError("Plan name is required and price must be zero or more LYD.")
        plan_id = str(uuid4())
        with self._connect() as db:
            db.execute(
                "INSERT INTO plans (id,name,price_lyd,description,created_by) VALUES (?,?,?,?,?)",
                (plan_id, name.strip()[:100], float(price_lyd), description.strip()[:500], actor_id),
            )
        return plan_id

    def list_plans(self, include_inactive: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM plans"
        if not include_inactive:
            query += " WHERE active = 1"
        query += " ORDER BY created_at DESC"
        with self._connect() as db:
            return [dict(row) for row in db.execute(query).fetchall()]

    def create_payment_request(
        self, user_id: str, plan_id: str, file_path: str, original_name: str
    ) -> tuple[str, str]:
        receipt_id, subscription_id = str(uuid4()), str(uuid4())
        with self._connect() as db:
            if not db.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone():
                raise ValueError("Account not found.")
            if not db.execute("SELECT 1 FROM plans WHERE id = ? AND active = 1", (plan_id,)).fetchone():
                raise ValueError("Selected plan is no longer available.")
            db.execute(
                "INSERT INTO subscriptions (id,user_id,plan_id,status) VALUES (?,?,?,'pending_review')",
                (subscription_id, user_id, plan_id),
            )
            db.execute(
                "INSERT INTO receipts (id,user_id,subscription_id,file_path,original_name) VALUES (?,?,?,?,?)",
                (receipt_id, user_id, subscription_id, file_path, Path(original_name).name[:255]),
            )
        return receipt_id, subscription_id

    def list_user_payments(self, user_id: str) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("""
                SELECT r.id AS receipt_id, r.original_name, r.status AS receipt_status,
                       r.note, r.created_at, s.status AS subscription_status,
                       p.name AS plan_name, p.price_lyd
                FROM receipts r
                JOIN subscriptions s ON s.id=r.subscription_id
                JOIN plans p ON p.id=s.plan_id
                WHERE r.user_id=? ORDER BY r.created_at DESC
            """, (user_id,)).fetchall()
        return [dict(row) for row in rows]

    def list_pending_receipts(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("""
                SELECT r.id AS receipt_id, r.user_id, r.subscription_id, r.file_path,
                       r.original_name, r.status, r.created_at, u.email,
                       u.display_name, p.name AS plan_name, p.price_lyd
                FROM receipts r JOIN users u ON u.id=r.user_id
                JOIN subscriptions s ON s.id=r.subscription_id
                JOIN plans p ON p.id=s.plan_id
                WHERE r.status='pending' ORDER BY r.created_at
            """).fetchall()
        return [dict(row) for row in rows]

    def verify_receipt(self, actor_id: str, receipt_id: str, approve: bool, note: str = "") -> None:
        self._require_admin(actor_id)
        status = "approved" if approve else "rejected"
        subscription_status = "active" if approve else "rejected"
        with self._connect() as db:
            row = db.execute(
                "SELECT subscription_id,status FROM receipts WHERE id=?", (receipt_id,)
            ).fetchone()
            if not row or row["status"] != "pending":
                raise ValueError("Receipt is missing or has already been reviewed.")
            db.execute(
                "UPDATE receipts SET status=?,note=?,verified_by=?,verified_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",
                (status, note.strip()[:500], actor_id, receipt_id),
            )
            db.execute(
                "UPDATE subscriptions SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (subscription_status, row["subscription_id"]),
            )

    def receipt_path_for_owner(self, user_id: str, receipt_id: str, is_admin: bool = False) -> Optional[str]:
        with self._connect() as db:
            query = "SELECT file_path FROM receipts WHERE id=?"
            args: tuple[str, ...] = (receipt_id,)
            if not is_admin:
                query += " AND user_id=?"
                args = (receipt_id, user_id)
            row = db.execute(query, args).fetchone()
        return str(row["file_path"]) if row else None

    def list_users(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,email,display_name,role,created_at FROM users ORDER BY created_at DESC"
            ).fetchall()]

    def save_dataset(
        self, user_id: str, name: str, filename: str, content: bytes,
        mapping: dict[str, Optional[str]], row_count: int, columns: list[str],
    ) -> str:
        if not content or row_count < 1 or not columns:
            raise ValueError("A dataset must contain data, rows, and columns.")
        dataset_id = str(uuid4())
        safe_filename = Path(filename).name[:255] or "dataset.csv"
        with self._connect() as db:
            if not db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone():
                raise ValueError("Account not found.")
            db.execute(
                """INSERT INTO datasets
                   (id,user_id,name,filename,content,mapping_json,row_count,columns_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    dataset_id, user_id, name.strip()[:100] or safe_filename,
                    safe_filename, sqlite3.Binary(content),
                    json.dumps(mapping, ensure_ascii=False), row_count,
                    json.dumps(columns, ensure_ascii=False),
                ),
            )
        return dataset_id

    def list_datasets(self, user_id: str) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                """SELECT id,name,filename,row_count,columns_json,created_at
                   FROM datasets WHERE user_id=? ORDER BY created_at DESC,id DESC""",
                (user_id,),
            ).fetchall()
        return [
            {**dict(row), "columns": json.loads(row["columns_json"])}
            for row in rows
        ]

    def get_dataset(self, user_id: str, dataset_id: str) -> Optional[dict[str, Any]]:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM datasets WHERE id=? AND user_id=?",
                (dataset_id, user_id),
            ).fetchone()
        if not row:
            return None
        result = dict(row)
        result["content"] = bytes(result["content"])
        result["mapping"] = json.loads(result.pop("mapping_json"))
        result["columns"] = json.loads(result.pop("columns_json"))
        return result

    def update_dataset_mapping(
        self, user_id: str, dataset_id: str, mapping: dict[str, Optional[str]]
    ) -> None:
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE datasets SET mapping_json=? WHERE id=? AND user_id=?",
                (json.dumps(mapping, ensure_ascii=False), dataset_id, user_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Dataset not found.")

    def delete_dataset(self, user_id: str, dataset_id: str) -> bool:
        with self._connect() as db:
            cursor = db.execute(
                "DELETE FROM datasets WHERE id=? AND user_id=?",
                (dataset_id, user_id),
            )
        return cursor.rowcount > 0

    def _require_admin(self, actor_id: str) -> None:
        with self._connect() as db:
            row = db.execute("SELECT role FROM users WHERE id=?", (actor_id,)).fetchone()
        if not row or row["role"] != "admin":
            raise PermissionError("Administrator privileges are required.")


def repository_from_environment() -> SQLiteRepository:
    directory = Path(os.environ.get("MIYAR_DATA_DIR", "data")).resolve()
    repo = SQLiteRepository(directory / "miyar.sqlite3")
    email = os.environ.get("MIYAR_ADMIN_EMAIL", "").strip()
    password = os.environ.get("MIYAR_ADMIN_PASSWORD", "")
    if email and password and len(password) >= 12 and "@" in email:
        repo.ensure_first_admin(email, password)
    return repo
