"""Konfigurasi aplikasi yang dibaca dari environment variable."""

import logging
import os
import secrets

logger = logging.getLogger("inventaris")


class Settings:
    def __init__(self) -> None:
        self.database_path = os.getenv("DATABASE_PATH", "data/inventory.db")
        self.token_expire_minutes = int(os.getenv("TOKEN_EXPIRE_MINUTES", "60"))
        self.admin_username = os.getenv("ADMIN_USERNAME", "admin")

        # SECRET_KEY wajib diatur di produksi. Jika kosong, dibuat acak setiap aplikasi
        # dinyalakan, sehingga semua token lama otomatis tidak berlaku lagi.
        self.secret_key = os.getenv("SECRET_KEY", "")
        if not self.secret_key:
            self.secret_key = secrets.token_urlsafe(32)
            logger.warning("SECRET_KEY belum diatur. Kunci sementara dibuat untuk sesi ini.")

        # ADMIN_PASSWORD hanya dipakai saat admin pertama dibuat.
        self.admin_password = os.getenv("ADMIN_PASSWORD", "")


def get_settings() -> Settings:
    return Settings()
