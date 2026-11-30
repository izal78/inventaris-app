"""Model domain. Menerapkan OOP: inheritance (Entity -> Product) dan encapsulation."""

from datetime import datetime, timezone
from typing import Optional

from app.errors import InsufficientStockError, ValidationError


class Entity:
    """Basis untuk semua objek yang punya identitas dan waktu pembuatan."""

    def __init__(self, entity_id: Optional[int] = None, created_at: Optional[str] = None):
        self._id = entity_id
        self._created_at = created_at or datetime.now(timezone.utc).isoformat()

    @property
    def id(self) -> Optional[int]:
        return self._id

    @id.setter
    def id(self, value: int) -> None:
        # ID hanya boleh diatur sekali, yaitu saat data disimpan ke database.
        if self._id is not None:
            raise ValueError("ID sudah ditetapkan dan tidak boleh diubah.")
        self._id = value

    @property
    def created_at(self) -> str:
        return self._created_at

    def to_dict(self) -> dict:
        return {"id": self._id, "created_at": self._created_at}


class Product(Entity):
    """Produk dengan data yang dijaga oleh validasi (encapsulation)."""

    MAX_NAME_LENGTH = 100
    MAX_SKU_LENGTH = 32
    MAX_CATEGORY_LENGTH = 50
    LOW_STOCK_THRESHOLD = 5

    def __init__(
        self,
        name: str,
        sku: str,
        price: int,
        stock: int,
        category: str = "Umum",
        entity_id: Optional[int] = None,
        created_at: Optional[str] = None,
    ):
        super().__init__(entity_id, created_at)
        # Semua atribut disimpan privat dan hanya diubah lewat property yang tervalidasi.
        self._name = ""
        self._sku = ""
        self._price = 0
        self._stock = 0
        self._category = ""
        self.name = name
        self.sku = sku
        self.price = price
        self.stock = stock
        self.category = category

    # ---------- Property dengan validasi ----------

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        value = self._clean_text(value, "Nama produk", self.MAX_NAME_LENGTH)
        self._name = value

    @property
    def sku(self) -> str:
        return self._sku

    @sku.setter
    def sku(self, value: str) -> None:
        value = self._clean_text(value, "Kode SKU", self.MAX_SKU_LENGTH).upper()
        self._sku = value

    @property
    def price(self) -> int:
        return self._price

    @price.setter
    def price(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError("Harga harus berupa bilangan bulat (Rupiah).")
        if value < 0:
            raise ValidationError("Harga tidak boleh negatif.")
        self._price = value

    @property
    def stock(self) -> int:
        return self._stock

    @stock.setter
    def stock(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError("Stok harus berupa bilangan bulat.")
        if value < 0:
            raise ValidationError("Stok tidak boleh negatif.")
        self._stock = value

    @property
    def category(self) -> str:
        return self._category

    @category.setter
    def category(self, value: str) -> None:
        value = self._clean_text(value, "Kategori", self.MAX_CATEGORY_LENGTH)
        self._category = value

    # ---------- Perilaku ----------

    @property
    def is_low_stock(self) -> bool:
        return self._stock <= self.LOW_STOCK_THRESHOLD

    @property
    def stock_value(self) -> int:
        """Nilai total stok produk ini dalam Rupiah."""
        return self._price * self._stock

    def add_stock(self, quantity: int) -> None:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValidationError("Jumlah penambahan stok harus bilangan bulat positif.")
        self._stock += quantity

    def reduce_stock(self, quantity: int) -> None:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValidationError("Jumlah pengurangan stok harus bilangan bulat positif.")
        if quantity > self._stock:
            raise InsufficientStockError(
                f"Stok '{self._name}' tidak cukup. Tersedia {self._stock}, diminta {quantity}."
            )
        self._stock -= quantity

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(
            {
                "name": self._name,
                "sku": self._sku,
                "price": self._price,
                "stock": self._stock,
                "category": self._category,
                "is_low_stock": self.is_low_stock,
                "stock_value": self.stock_value,
            }
        )
        return data

    # ---------- Helper internal ----------

    @staticmethod
    def _clean_text(value: str, label: str, max_length: int) -> str:
        if not isinstance(value, str):
            raise ValidationError(f"{label} harus berupa teks.")
        value = value.strip()
        if not value:
            raise ValidationError(f"{label} tidak boleh kosong.")
        if len(value) > max_length:
            raise ValidationError(f"{label} maksimal {max_length} karakter.")
        return value
