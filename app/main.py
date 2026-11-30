"""Titik masuk aplikasi: membuat FastAPI app dan mendefinisikan endpoint REST."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Query, status
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.handlers import register_exception_handlers
from app.repository import SQLiteProductRepository
from app.schemas import ErrorResponse, ProductCreate, ProductUpdate, StockChange
from app.service import InventoryService


def _error(description: str) -> dict:
    """Dokumentasi satu jenis respons error untuk /docs. Semua memakai format ErrorResponse."""
    return {"model": ErrorResponse, "description": description}


ERR_400 = _error("Input tidak valid, misalnya nama kosong, harga negatif, atau tipe data salah.")
ERR_404 = _error("Data tidak ditemukan.")
ERR_409 = _error("Data bertabrakan, misalnya SKU sudah dipakai atau stok tidak cukup.")
ERR_500 = _error("Kesalahan tak terduga pada server.")


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or get_settings()
    repository = SQLiteProductRepository(settings.database_path)
    service = InventoryService(repository)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        repository.init_schema()
        yield

    app = FastAPI(
        title="API Inventaris",
        version="1.0.0",
        description="RESTful API untuk mengelola produk dan stok.",
        lifespan=lifespan,
    )
    app.state.service = service
    register_exception_handlers(app)

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        # Aplikasi ini tidak memakai format 422 bawaan FastAPI, jadi bagian itu disembunyikan.
        for path_item in schema.get("paths", {}).values():
            for operation in path_item.values():
                if isinstance(operation, dict):
                    operation.get("responses", {}).pop("422", None)
        schemas = schema.get("components", {}).get("schemas", {})
        schemas.pop("HTTPValidationError", None)
        schemas.pop("ValidationError", None)
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi

    static_dir = Path(__file__).resolve().parent.parent / "static"
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(static_dir / "index.html")

    @app.get("/api/health", tags=["Sistem"])
    def health():
        database_ok = service.check_database()
        if not database_ok:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "error", "database": "unreachable"},
            )
        return {"status": "ok", "database": "ok"}

    @app.get("/api/summary", tags=["Ringkasan"], responses={500: ERR_500})
    def summary():
        return service.summary()

    @app.get("/api/categories", tags=["Produk"], responses={500: ERR_500})
    def list_categories():
        return {"data": service.categories()}

    @app.get("/api/products", tags=["Produk"], responses={500: ERR_500})
    def list_products(
        search: str = Query(default=""),
        category: str = Query(default=""),
    ):
        products = service.list_products(search, category)
        return {"data": [p.to_dict() for p in products], "total": len(products)}

    @app.post(
        "/api/products",
        status_code=status.HTTP_201_CREATED,
        tags=["Produk"],
        responses={400: ERR_400, 409: ERR_409, 500: ERR_500},
    )
    def create_product(payload: ProductCreate):
        product = service.create_product(payload.model_dump())
        return product.to_dict()

    @app.get(
        "/api/products/{product_id}",
        tags=["Produk"],
        responses={404: ERR_404, 500: ERR_500},
    )
    def get_product(product_id: int):
        return service.get_product(product_id).to_dict()

    @app.put(
        "/api/products/{product_id}",
        tags=["Produk"],
        responses={400: ERR_400, 404: ERR_404, 409: ERR_409, 500: ERR_500},
    )
    def update_product(product_id: int, payload: ProductUpdate):
        data = payload.model_dump(exclude_unset=True)
        return service.update_product(product_id, data).to_dict()

    @app.delete(
        "/api/products/{product_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
        tags=["Produk"],
        responses={404: ERR_404, 500: ERR_500},
    )
    def delete_product(product_id: int):
        service.delete_product(product_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post(
        "/api/products/{product_id}/stock",
        tags=["Stok"],
        responses={400: ERR_400, 404: ERR_404, 409: ERR_409, 500: ERR_500},
    )
    def adjust_stock(product_id: int, payload: StockChange):
        return service.adjust_stock(product_id, payload.change).to_dict()

    return app


app = create_app()
