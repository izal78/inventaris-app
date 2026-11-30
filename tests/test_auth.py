import sqlite3
from datetime import timedelta

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.security import create_access_token
from tests.conftest import ADMIN_PASSWORD, ADMIN_USERNAME, TEST_SECRET, make_settings

PRODUCT = {"name": "Kopi", "sku": "KP-001", "price": 85000, "stock": 10, "category": "Minuman"}
STAFF_USERNAME = "staff_01"
STAFF_PASSWORD = "staff-password-1"


def login(client, username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def create_staff(client):
    res = client.post(
        "/api/users",
        json={"username": STAFF_USERNAME, "password": STAFF_PASSWORD, "role": "staff"},
    )
    assert res.status_code == 201, res.text


def staff_headers(client, anon_client):
    create_staff(client)
    token = login(anon_client, STAFF_USERNAME, STAFF_PASSWORD).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------- Login dan token ----------

def test_login_returns_token_and_user_without_password(anon_client):
    res = login(anon_client, ADMIN_USERNAME, ADMIN_PASSWORD)
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["role"] == "admin"
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]


def test_wrong_password_returns_401(anon_client):
    res = login(anon_client, ADMIN_USERNAME, "salah-sekali")
    assert res.status_code == 401
    assert res.json()["error"]["type"] == "unauthorized"
    assert res.json()["error"]["message"] == "Username atau password salah."


def test_unknown_user_returns_same_401_message(anon_client):
    res = login(anon_client, "tidak_ada", "apa-saja-123")
    assert res.status_code == 401
    assert res.json()["error"]["message"] == "Username atau password salah."


def test_protected_endpoint_without_token_returns_401(anon_client):
    res = anon_client.get("/api/products")
    assert res.status_code == 401
    assert "Login diperlukan" in res.json()["error"]["message"]


def test_invalid_token_returns_401(anon_client):
    res = anon_client.get("/api/products", headers={"Authorization": "Bearer abc.def.ghi"})
    assert res.status_code == 401
    assert res.json()["error"]["message"] == "Token tidak valid."


def test_expired_token_returns_401(anon_client):
    token = create_access_token(ADMIN_USERNAME, "admin", TEST_SECRET, expire_minutes=-1)
    res = anon_client.get("/api/products", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401
    assert "berakhir" in res.json()["error"]["message"]


def test_me_returns_current_user(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 200
    assert res.json()["username"] == ADMIN_USERNAME
    assert res.json()["role"] == "admin"


# ---------- Peran: staf dan admin ----------

def test_staff_can_read_but_not_create_products(client, anon_client):
    headers = staff_headers(client, anon_client)
    assert anon_client.get("/api/products", headers=headers).status_code == 200
    res = anon_client.post("/api/products", json=PRODUCT, headers=headers)
    assert res.status_code == 403
    assert res.json()["error"]["type"] == "forbidden"


def test_staff_cannot_update_or_delete_products(client, anon_client):
    pid = client.post("/api/products", json=PRODUCT).json()["id"]
    headers = staff_headers(client, anon_client)
    assert anon_client.put(f"/api/products/{pid}", json={"price": 1}, headers=headers).status_code == 403
    assert anon_client.delete(f"/api/products/{pid}", headers=headers).status_code == 403


def test_staff_stock_change_is_recorded_with_username(client, anon_client):
    pid = client.post("/api/products", json=PRODUCT).json()["id"]
    headers = staff_headers(client, anon_client)

    res = anon_client.post(f"/api/products/{pid}/stock", json={"change": -3}, headers=headers)
    assert res.status_code == 200
    assert res.json()["stock"] == 7

    movements = client.get(f"/api/products/{pid}/movements").json()
    assert movements["total"] == 1
    entry = movements["data"][0]
    assert entry["username"] == STAFF_USERNAME
    assert entry["change"] == -3
    assert entry["stock_after"] == 7


def test_staff_cannot_view_movements_or_users(client, anon_client):
    pid = client.post("/api/products", json=PRODUCT).json()["id"]
    headers = staff_headers(client, anon_client)
    assert anon_client.get(f"/api/products/{pid}/movements", headers=headers).status_code == 403
    assert anon_client.get("/api/users", headers=headers).status_code == 403
    res = anon_client.post(
        "/api/users",
        json={"username": "orang_lain", "password": "password-kuat-1", "role": "admin"},
        headers=headers,
    )
    assert res.status_code == 403


def test_admin_can_see_movements(client):
    pid = client.post("/api/products", json=PRODUCT).json()["id"]
    client.post(f"/api/products/{pid}/stock", json={"change": 5})
    client.post(f"/api/products/{pid}/stock", json={"change": -2})
    movements = client.get(f"/api/products/{pid}/movements").json()
    assert movements["total"] == 2
    assert movements["data"][0]["change"] == -2  # urutan terbaru di atas
    assert all(m["username"] == ADMIN_USERNAME for m in movements["data"])


# ---------- Manajemen pengguna ----------

def test_admin_creates_user_and_duplicate_username_returns_409(client):
    res = client.post(
        "/api/users",
        json={"username": STAFF_USERNAME, "password": STAFF_PASSWORD, "role": "staff"},
    )
    assert res.status_code == 201
    assert "password" not in res.json()
    assert "password_hash" not in res.json()

    dup = client.post(
        "/api/users",
        json={"username": "STAFF_01", "password": "password-lain-1", "role": "staff"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["type"] == "conflict"


def test_weak_password_returns_400(client):
    res = client.post("/api/users", json={"username": "budi", "password": "123", "role": "staff"})
    assert res.status_code == 400
    assert res.json()["error"]["message"] == "Password minimal 8 karakter."


def test_invalid_username_returns_400(client):
    res = client.post(
        "/api/users",
        json={"username": "ada spasi", "password": "password-kuat-1", "role": "staff"},
    )
    assert res.status_code == 400


def test_invalid_role_returns_400(client):
    res = client.post(
        "/api/users",
        json={"username": "budi", "password": "password-kuat-1", "role": "superuser"},
    )
    assert res.status_code == 400
    assert "Peran harus" in res.json()["error"]["message"]


def test_password_is_stored_as_bcrypt_hash(client, tmp_path):
    client.post(
        "/api/users",
        json={"username": STAFF_USERNAME, "password": STAFF_PASSWORD, "role": "staff"},
    )
    conn = sqlite3.connect(tmp_path / "test.db")
    (stored,) = conn.execute(
        "SELECT password_hash FROM users WHERE username = ?", (STAFF_USERNAME,)
    ).fetchone()
    conn.close()
    assert stored.startswith("$2b$")
    assert STAFF_PASSWORD not in stored


def test_admin_account_is_created_only_once(tmp_path):
    settings = make_settings(tmp_path)
    with TestClient(create_app(settings)):
        pass
    with TestClient(create_app(settings)) as again:
        res = login(again, ADMIN_USERNAME, ADMIN_PASSWORD)
        assert res.status_code == 200
    conn = sqlite3.connect(tmp_path / "test.db")
    (total,) = conn.execute("SELECT COUNT(*) FROM users").fetchone()
    conn.close()
    assert total == 1


# ---------- Header keamanan ----------

def test_security_headers_are_set(anon_client):
    res = anon_client.get("/")
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]
