"""Titik masuk aplikasi: membuat FastAPI app dan mendefinisikan endpoint REST."""

from contextlib import asynccontextmanager
from typing import Optional

from pathlib import Path

from fastapi import FastAPI, Query, status
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.handlers import register_exception_handlers
from app.repository import SQLiteProductRepository
from app.schemas import ProductCreate, ProductUpdate, StockChange
from app.service import InventoryService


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

    @app.get("/api/summary", tags=["Ringkasan"])
    def summary():
        return service.summary()

    @app.get("/api/categories", tags=["Produk"])
    def list_categories():
        return {"data": service.categories()}

    @app.get("/api/products", tags=["Produk"])
    def list_products(
        search: str = Query(default=""),
        category: str = Query(default=""),
    ):
        products = service.list_products(search, category)
        return {"data": [p.to_dict() for p in products], "total": len(products)}

    @app.post("/api/products", status_code=status.HTTP_201_CREATED, tags=["Produk"])
    def create_product(payload: ProductCreate):
        product = service.create_product(payload.model_dump())
        return product.to_dict()

    @app.get("/api/products/{product_id}", tags=["Produk"])
    def get_product(product_id: int):
        return service.get_product(product_id).to_dict()

    @app.put("/api/products/{product_id}", tags=["Produk"])
    def update_product(product_id: int, payload: ProductUpdate):
        data = payload.model_dump(exclude_unset=True)
        return service.update_product(product_id, data).to_dict()

    @app.delete(
        "/api/products/{product_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
        tags=["Produk"],
    )
    def delete_product(product_id: int):
        service.delete_product(product_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/api/products/{product_id}/stock", tags=["Stok"])
    def adjust_stock(product_id: int, payload: StockChange):
        return service.adjust_stock(product_id, payload.change).to_dict()

    return app


app = create_app()
