"""Konfigurasi aplikasi yang dibaca dari environment variable."""

import os


class Settings:
    def __init__(self) -> None:
        self.database_path = os.getenv("DATABASE_PATH", "data/inventory.db")


def get_settings() -> Settings:
    return Settings()
