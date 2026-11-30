"""Lapisan penyimpanan data. Repository abstrak diimplementasikan oleh SQLite (polymorphism)."""

import os
import sqlite3
from abc import ABC, abstractmethod
from typing import List, Optional

from app.errors import ConflictError
from app.models import Product


class ProductRepository(ABC):
    """Kontrak yang harus dipenuhi setiap penyimpanan produk."""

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
    def ping(self) -> bool: ...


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
"""


class SQLiteProductRepository(ProductRepository):
    def __init__(self, database_path: str):
        self._path = database_path
        directory = os.path.dirname(database_path)
        if directory:
            os.makedirs(directory, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    # ---------- Konversi baris <-> objek ----------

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

    # ---------- Operasi CRUD ----------

    def add(self, product: Product) -> Product:
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "INSERT INTO products (name, sku, price, stock, category, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        product.name,
                        product.sku,
                        product.price,
                        product.stock,
                        product.category,
                        product.created_at,
                    ),
                )
                product.id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"SKU '{product.sku}' sudah digunakan.") from exc
        return product

    def get(self, product_id: int) -> Optional[Product]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return self._to_product(row) if row else None

    def get_by_sku(self, sku: str) -> Optional[Product]:
        with self._connect() as conn:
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
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._to_product(row) for row in rows]

    def update(self, product: Product) -> None:
        try:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE products SET name = ?, sku = ?, price = ?, stock = ?, category = ? "
                    "WHERE id = ?",
                    (
                        product.name,
                        product.sku,
                        product.price,
                        product.stock,
                        product.category,
                        product.id,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"SKU '{product.sku}' sudah digunakan.") from exc

    def delete(self, product_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return cursor.rowcount > 0

    def categories(self) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT category FROM products ORDER BY category COLLATE NOCASE"
            ).fetchall()
        return [row["category"] for row in rows]

    def ping(self) -> bool:
        """Mengembalikan True jika database bisa diakses dan dibaca."""
        try:
            with self._connect() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False
