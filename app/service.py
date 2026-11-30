"""Lapisan logika bisnis: aturan produk, stok, dan autentikasi. Tidak tahu tentang HTTP."""

import logging
import secrets
from typing import Dict, List

from app.config import Settings
from app.errors import ConflictError, NotFoundError, UnauthorizedError, ValidationError
from app.models import Product, StockMovement, User
from app.repository import ProductRepository, UserRepository
from app.security import create_access_token, decode_access_token, hash_password, verify_password

logger = logging.getLogger("inventaris")

# Hash palsu untuk membuat waktu verifikasi tetap sama, walau username tidak ada.
_DUMMY_HASH = hash_password("password-palsu-untuk-timing")


class InventoryService:
    def __init__(self, repository: ProductRepository):
        self._repo = repository

    def create_product(self, data: dict) -> Product:
        product = Product(
            name=data.get("name", ""),
            sku=data.get("sku", ""),
            price=data.get("price", 0),
            stock=data.get("stock", 0),
            category=data.get("category", "Umum"),
        )
        self._ensure_sku_available(product.sku)
        return self._repo.add(product)

    def get_product(self, product_id: int) -> Product:
        product = self._repo.get(product_id)
        if product is None:
            raise NotFoundError(f"Produk dengan id {product_id} tidak ditemukan.")
        return product

    def list_products(self, search: str = "", category: str = "") -> List[Product]:
        return self._repo.list(search.strip(), category.strip())

    def update_product(self, product_id: int, data: dict) -> Product:
        existing = self.get_product(product_id)
        updated = Product(
            name=data.get("name", existing.name),
            sku=data.get("sku", existing.sku),
            price=data.get("price", existing.price),
            stock=data.get("stock", existing.stock),
            category=data.get("category", existing.category),
            entity_id=existing.id,
            created_at=existing.created_at,
        )
        if updated.sku != existing.sku:
            self._ensure_sku_available(updated.sku)
        self._repo.update(updated)
        return updated

    def delete_product(self, product_id: int) -> None:
        self.get_product(product_id)
        self._repo.delete(product_id)

    def adjust_stock(self, product_id: int, change: int, username: str) -> Product:
        """change positif = stok masuk, negatif = stok keluar. Setiap perubahan dicatat."""
        if isinstance(change, bool) or not isinstance(change, int) or change == 0:
            raise ValidationError("Perubahan stok harus bilangan bulat dan tidak boleh nol.")
        product = self.get_product(product_id)
        if change > 0:
            product.add_stock(change)
        else:
            product.reduce_stock(-change)
        self._repo.update(product)
        self._repo.record_movement(
            StockMovement(
                product_id=product.id,
                username=username,
                change=change,
                stock_after=product.stock,
            )
        )
        return product

    def list_movements(self, product_id: int) -> List[StockMovement]:
        self.get_product(product_id)
        return self._repo.list_movements(product_id)

    def categories(self) -> List[str]:
        return self._repo.categories()

    def summary(self) -> Dict[str, int]:
        products = self._repo.list()
        return {
            "total_products": len(products),
            "total_stock": sum(p.stock for p in products),
            "total_value": sum(p.stock_value for p in products),
            "low_stock_count": sum(1 for p in products if p.is_low_stock),
        }

    def check_database(self) -> bool:
        return self._repo.ping()

    def _ensure_sku_available(self, sku: str) -> None:
        if self._repo.get_by_sku(sku) is not None:
            raise ConflictError(f"SKU '{sku}' sudah digunakan.")


class AuthService:
    def __init__(self, users: UserRepository, settings: Settings):
        self._users = users
        self._settings = settings

    def ensure_admin(self) -> None:
        """Membuat akun admin pertama jika belum ada pengguna sama sekali."""
        if self._users.count() > 0:
            return
        password = self._settings.admin_password
        if not password:
            password = secrets.token_urlsafe(12)
            logger.warning(
                "ADMIN_PASSWORD belum diatur. Password admin sementara: %s "
                "(ganti dengan ADMIN_PASSWORD di lingkungan nyata).",
                password,
            )
        self._users.add(
            User.with_password(self._settings.admin_username, password, role="admin")
        )

    def login(self, username: str, password: str) -> User:
        user = self._users.get_by_username((username or "").strip())
        # Selalu menjalankan verifikasi, agar respons untuk username salah dan benar terasa sama.
        hash_to_check = user.password_hash if user else _DUMMY_HASH
        password_ok = verify_password(password or "", hash_to_check)
        if user is None or not password_ok:
            raise UnauthorizedError("Username atau password salah.")
        return user

    def issue_token(self, user: User) -> str:
        return create_access_token(
            username=user.username,
            role=user.role,
            secret_key=self._settings.secret_key,
            expire_minutes=self._settings.token_expire_minutes,
        )

    def user_from_token(self, token: str) -> User:
        payload = decode_access_token(token, self._settings.secret_key)
        user = self._users.get_by_username(payload.get("sub", ""))
        if user is None:
            raise UnauthorizedError("Akun tidak ditemukan. Silakan login kembali.")
        return user

    def create_user(self, username: str, password: str, role: str) -> User:
        if self._users.get_by_username(username) is not None:
            raise ConflictError(f"Username '{username}' sudah digunakan.")
        return self._users.add(User.with_password(username, password, role=role))

    def list_users(self) -> List[User]:
        return self._users.list()
