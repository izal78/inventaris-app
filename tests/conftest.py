import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    settings = Settings()
    settings.database_path = str(tmp_path / "test.db")
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client
