import pytest
from fastapi.testclient import TestClient

import app.security as security
from app.config import Settings
from app.main import create_app

# Hash bcrypt dibuat lebih ringan supaya pengujian berjalan cepat.
security.BCRYPT_ROUNDS = 4

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin-password-123"
TEST_SECRET = "test-secret-key-only-for-pytest-1234567890"


def make_settings(tmp_path, **overrides) -> Settings:
    settings = Settings()
    settings.database_path = str(tmp_path / "test.db")
    settings.secret_key = TEST_SECRET
    settings.admin_username = ADMIN_USERNAME
    settings.admin_password = ADMIN_PASSWORD
    for key, value in overrides.items():
        setattr(settings, key, value)
    return settings


@pytest.fixture
def client(tmp_path):
    """Klien yang sudah login sebagai admin. Header Authorization dipasang otomatis."""
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as test_client:
        res = test_client.post(
            "/api/auth/login",
            json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
        )
        test_client.headers["Authorization"] = f"Bearer {res.json()['access_token']}"
        yield test_client


@pytest.fixture
def anon_client(client):
    """Klien tanpa login, berbagi aplikasi dan database yang sama dengan `client`."""
    return TestClient(client.app)
