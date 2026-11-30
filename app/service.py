"""Lapisan logika bisnis. Memisahkan aturan aplikasi dari HTTP dan dari database."""

from typing import Dict, List

from app.errors import ConflictError, NotFoundError, ValidationError
from app.models import Product
from app.repository import ProductRepository


class InventoryService:
    def __init__(self, repository: ProductRepository):
        self._repo = repository

    # ---------- Produk ----------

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
        # Validasi ulang seluruh data lewat konstruktor, lalu salin hasilnya.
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

    def adjust_stock(self, product_id: int, change: int) -> Product:
        """change positif = stok masuk, negatif = stok keluar."""
        if isinstance(change, bool) or not isinstance(change, int) or change == 0:
            raise ValidationError("Perubahan stok harus bilangan bulat dan tidak boleh nol.")
        product = self.get_product(product_id)
        if change > 0:
            product.add_stock(change)
        else:
            product.reduce_stock(-change)
        self._repo.update(product)
        return product

    def categories(self) -> List[str]:
        return self._repo.categories()

    def check_database(self) -> bool:
        return self._repo.ping()

    # ---------- Ringkasan ----------

    def summary(self) -> Dict[str, int]:
        products = self._repo.list()
        return {
            "total_products": len(products),
            "total_stock": sum(p.stock for p in products),
            "total_value": sum(p.stock_value for p in products),
            "low_stock_count": sum(1 for p in products if p.is_low_stock),
        }

    # ---------- Helper ----------

    def _ensure_sku_available(self, sku: str) -> None:
        if self._repo.get_by_sku(sku) is not None:
            raise ConflictError(f"SKU '{sku}' sudah digunakan.")
