SAMPLE = {"name": "Kopi Arabika", "sku": "kp-001", "price": 85000, "stock": 10, "category": "Minuman"}


def create(client, **overrides):
    data = {**SAMPLE, **overrides}
    return client.post("/api/products", json=data)


# ---------- Skenario normal ----------

def test_create_and_get_product(client):
    res = create(client)
    assert res.status_code == 201
    body = res.json()
    assert body["sku"] == "KP-001"  # SKU otomatis huruf besar
    assert body["stock_value"] == 850000

    res = client.get(f"/api/products/{body['id']}")
    assert res.status_code == 200
    assert res.json()["name"] == "Kopi Arabika"


def test_list_with_search_and_category(client):
    create(client)
    create(client, name="Teh Melati", sku="TH-001", category="Minuman")
    create(client, name="Sabun Cair", sku="SB-001", category="Kebersihan")

    assert client.get("/api/products").json()["total"] == 3
    assert client.get("/api/products", params={"search": "teh"}).json()["total"] == 1
    res = client.get("/api/products", params={"category": "Minuman"})
    assert res.json()["total"] == 2
    assert client.get("/api/categories").json()["data"] == ["Kebersihan", "Minuman"]


def test_update_product(client):
    pid = create(client).json()["id"]
    res = client.put(f"/api/products/{pid}", json={"price": 90000})
    assert res.status_code == 200
    assert res.json()["price"] == 90000
    assert res.json()["name"] == "Kopi Arabika"  # field lain tidak berubah


def test_adjust_stock_and_low_stock_flag(client):
    pid = create(client).json()["id"]
    res = client.post(f"/api/products/{pid}/stock", json={"change": -6})
    assert res.status_code == 200
    assert res.json()["stock"] == 4
    assert res.json()["is_low_stock"] is True

    res = client.post(f"/api/products/{pid}/stock", json={"change": 20})
    assert res.json()["stock"] == 24


def test_delete_product(client):
    pid = create(client).json()["id"]
    assert client.delete(f"/api/products/{pid}").status_code == 204
    assert client.get(f"/api/products/{pid}").status_code == 404


def test_summary(client):
    create(client)  # 10 x 85000 = 850000
    create(client, name="Gula", sku="GL-1", price=15000, stock=2)  # low stock
    res = client.get("/api/summary").json()
    assert res["total_products"] == 2
    assert res["total_stock"] == 12
    assert res["total_value"] == 880000
    assert res["low_stock_count"] == 1


# ---------- Skenario gagal (error handling) ----------

def test_duplicate_sku_returns_409(client):
    create(client)
    res = create(client, name="Kopi Lain", sku="KP-001")
    assert res.status_code == 409
    assert res.json()["error"]["type"] == "conflict"


def test_empty_name_returns_400(client):
    res = create(client, name="   ")
    assert res.status_code == 400
    assert "tidak boleh kosong" in res.json()["error"]["message"]


def test_negative_price_returns_400(client):
    res = create(client, price=-500)
    assert res.status_code == 400
    assert res.json()["error"]["status"] == 400


def test_wrong_type_returns_400(client):
    res = create(client, price="mahal")
    assert res.status_code == 400
    assert "price" in res.json()["error"]["message"]


def test_missing_required_field_returns_400(client):
    res = client.post("/api/products", json={"name": "Tanpa SKU", "price": 1})
    assert res.status_code == 400
    assert "sku" in res.json()["error"]["message"]


def test_malformed_json_returns_400(client):
    res = client.post(
        "/api/products", content="{bukan json", headers={"Content-Type": "application/json"}
    )
    assert res.status_code == 400
    assert res.json()["error"]["type"] == "validation_error"


def test_unknown_product_returns_404(client):
    res = client.get("/api/products/9999")
    assert res.status_code == 404
    assert res.json()["error"]["type"] == "not_found"
    assert client.delete("/api/products/9999").status_code == 404


def test_unknown_route_returns_json_404(client):
    res = client.get("/api/tidak-ada")
    assert res.status_code == 404
    assert res.json()["error"]["type"] == "not_found"


def test_insufficient_stock_returns_409(client):
    pid = create(client).json()["id"]
    res = client.post(f"/api/products/{pid}/stock", json={"change": -999})
    assert res.status_code == 409
    assert res.json()["error"]["type"] == "insufficient_stock"


def test_zero_stock_change_returns_400(client):
    pid = create(client).json()["id"]
    res = client.post(f"/api/products/{pid}/stock", json={"change": 0})
    assert res.status_code == 400


def test_update_to_duplicate_sku_returns_409(client):
    create(client)
    pid = create(client, name="Teh", sku="TH-1").json()["id"]
    res = client.put(f"/api/products/{pid}", json={"sku": "KP-001"})
    assert res.status_code == 409


def test_unexpected_error_hides_details(client, monkeypatch):
    from fastapi.testclient import TestClient

    def boom(*args, **kwargs):
        raise RuntimeError("rahasia internal")

    monkeypatch.setattr(client.app.state.service, "list_products", boom)
    # raise_server_exceptions=False agar kita menguji respons HTTP yang sebenarnya
    safe_client = TestClient(
        client.app,
        raise_server_exceptions=False,
        headers={"Authorization": client.headers["Authorization"]},
    )
    res = safe_client.get("/api/products")
    assert res.status_code == 500
    assert res.json()["error"]["message"] == "Terjadi kesalahan pada server."
    assert "rahasia" not in res.text


# ---------- Health check ----------

def test_health_reports_database_ok(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_health_returns_503_when_database_down(client, monkeypatch):
    monkeypatch.setattr(client.app.state.service, "check_database", lambda: False)
    res = client.get("/api/health")
    assert res.status_code == 503
    assert res.json() == {"status": "error", "database": "unreachable"}


# ---------- Dokumentasi error (OpenAPI / Swagger) ----------

def test_openapi_documents_error_responses(client):
    schema = client.get("/openapi.json").json()
    create_responses = schema["paths"]["/api/products"]["post"]["responses"]
    assert {"400", "409", "500"} <= set(create_responses)
    error_ref = {"$ref": "#/components/schemas/ErrorResponse"}
    assert create_responses["400"]["content"]["application/json"]["schema"] == error_ref
    assert "ErrorResponse" in schema["components"]["schemas"]


def test_openapi_hides_default_422_schema(client):
    schema = client.get("/openapi.json").json()
    assert "HTTPValidationError" not in schema["components"]["schemas"]
    for path_item in schema["paths"].values():
        for operation in path_item.values():
            if isinstance(operation, dict):
                assert "422" not in operation.get("responses", {})
