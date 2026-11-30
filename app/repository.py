"""Lapisan penyimpanan SQLite. Kontrak abstrak diimplementasikan oleh kelas SQLite (polymorphism)."""

import os
import sqlite3
from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Iterator, List, Optional

from app.errors import ConflictError
from app.models import Product, StockMovement, User

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    sku         TEXT    NOT NULL UNIQUE,
    price       INTEGER NOT NULL CHECK (price >= 0),
    stock       INTEGER NOT NULL CHECK (stock >= 0),
    category    TEXT    NOT NULL,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    role           TEXT    NOT NULL CHECK (role IN ('admin', 'staff')),
    password_hash  TEXT    NOT NULL,
    created_at     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS stock_movements (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id   INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    username     TEXT    NOT NULL,
    change       INTEGER NOT NULL,
    stock_after  INTEGER NOT NULL,
    created_at   TEXT    NOT NULL
);
"""


def _connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def _transaction(path: str) -> Iterator[sqlite3.Connection]:
    """Membuka koneksi, menjalankan transaksi, lalu selalu menutup koneksi."""
    conn = _connect(path)
    try:
        with conn:  # commit jika berhasil, rollback jika ada error
            yield conn
    finally:
        conn.close()


def init_database(path: str) -> None:
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with _transaction(path) as conn:
        conn.executescript(SCHEMA)


def ping_database(path: str) -> bool:
    try:
        with _transaction(path) as conn:
            conn.execute("SELECT 1").fetchone()
        return True
    except sqlite3.Error:
        return False


# ---------- Kontrak repository ----------

class ProductRepository(ABC):
    @abstractmethod
    def add(self, product: Product) -> Product: ...

    @abstractmethod
    def get(self, product_id: int) -> Optional[Product]: ...

    @abstractmethod
    def get_by_sku(self, sku: str) -> Optional[Product]: ...

    @abstractmethod
    def list(self, search: str = "", category: str = "") -> List[Product]: ...

    @abstractmethod
    def update(self, product: Product) -> None: ...

    @abstractmethod
    def delete(self, product_id: int) -> bool: ...

    @abstractmethod
    def categories(self) -> List[str]: ...

    @abstractmethod
    def record_movement(self, movement: StockMovement) -> None: ...

    @abstractmethod
    def list_movements(self, product_id: int) -> List[StockMovement]: ...


class UserRepository(ABC):
    @abstractmethod
    def add(self, user: User) -> User: ...

    @abstractmethod
    def get_by_username(self, username: str) -> Optional[User]: ...

    @abstractmethod
    def list(self) -> List[User]: ...

    @abstractmethod
    def count(self) -> int: ...


# ---------- Implementasi SQLite ----------

class SQLiteProductRepository(ProductRepository):
    def __init__(self, database_path: str):
        self._path = database_path

    def init_schema(self) -> None:
        init_database(self._path)

    def ping(self) -> bool:
        return ping_database(self._path)

    @staticmethod
    def _to_product(row: sqlite3.Row) -> Product:
        return Product(
            name=row["name"],
            sku=row["sku"],
            price=row["price"],
            stock=row["stock"],
            category=row["category"],
            entity_id=row["id"],
            created_at=row["created_at"],
        )

    def add(self, product: Product) -> Product:
        try:
            with _transaction(self._path) as conn:
                cursor = conn.execute(
                    "INSERT INTO products (name, sku, price, stock, category, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (product.name, product.sku, product.price, product.stock,
                     product.category, product.created_at),
                )
                product.id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"SKU '{product.sku}' sudah digunakan.") from exc
        return product

    def get(self, product_id: int) -> Optional[Product]:
        with _transaction(self._path) as conn:
            row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return self._to_product(row) if row else None

    def get_by_sku(self, sku: str) -> Optional[Product]:
        with _transaction(self._path) as conn:
            row = conn.execute("SELECT * FROM products WHERE sku = ?", (sku,)).fetchone()
        return self._to_product(row) if row else None

    def list(self, search: str = "", category: str = "") -> List[Product]:
        query = "SELECT * FROM products WHERE 1 = 1"
        params: list = []
        if search:
            query += " AND (name LIKE ? OR sku LIKE ?)"
            pattern = f"%{search}%"
            params.extend([pattern, pattern])
        if category:
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY name COLLATE NOCASE"
        with _transaction(self._path) as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._to_product(row) for row in rows]

    def update(self, product: Product) -> None:
        try:
            with _transaction(self._path) as conn:
                conn.execute(
                    "UPDATE products SET name = ?, sku = ?, price = ?, stock = ?, category = ? "
                    "WHERE id = ?",
                    (product.name, product.sku, product.price, product.stock,
                     product.category, product.id),
                )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"SKU '{product.sku}' sudah digunakan.") from exc

    def delete(self, product_id: int) -> bool:
        with _transaction(self._path) as conn:
            cursor = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return cursor.rowcount > 0

    def categories(self) -> List[str]:
        with _transaction(self._path) as conn:
            rows = conn.execute(
                "SELECT DISTINCT category FROM products ORDER BY category COLLATE NOCASE"
            ).fetchall()
        return [row["category"] for row in rows]

    def record_movement(self, movement: StockMovement) -> None:
        with _transaction(self._path) as conn:
            conn.execute(
                "INSERT INTO stock_movements (product_id, username, change, stock_after, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (movement.product_id, movement.username, movement.change,
                 movement.stock_after, movement.created_at),
            )

    def list_movements(self, product_id: int) -> List[StockMovement]:
        with _transaction(self._path) as conn:
            rows = conn.execute(
                "SELECT * FROM stock_movements WHERE product_id = ? ORDER BY id DESC",
                (product_id,),
            ).fetchall()
        return [
            StockMovement(
                product_id=row["product_id"],
                username=row["username"],
                change=row["change"],
                stock_after=row["stock_after"],
                entity_id=row["id"],
                created_at=row["created_at"],
            )
            for row in rows
        ]


class SQLiteUserRepository(UserRepository):
    def __init__(self, database_path: str):
        self._path = database_path

    @staticmethod
    def _to_user(row: sqlite3.Row) -> User:
        return User(
            username=row["username"],
            role=row["role"],
            password_hash=row["password_hash"],
            entity_id=row["id"],
            created_at=row["created_at"],
        )

    def add(self, user: User) -> User:
        try:
            with _transaction(self._path) as conn:
                cursor = conn.execute(
                    "INSERT INTO users (username, role, password_hash, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (user.username, user.role, user.password_hash, user.created_at),
                )
                user.id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Username '{user.username}' sudah digunakan.") from exc
        return user

    def get_by_username(self, username: str) -> Optional[User]:
        with _transaction(self._path) as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return self._to_user(row) if row else None

    def list(self) -> List[User]:
        with _transaction(self._path) as conn:
            rows = conn.execute("SELECT * FROM users ORDER BY username COLLATE NOCASE").fetchall()
        return [self._to_user(row) for row in rows]

    def count(self) -> int:
        with _transaction(self._path) as conn:
            return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
