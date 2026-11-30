"""Titik masuk aplikasi: membuat FastAPI app, autentikasi, dan endpoint REST."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Query, Request, status
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.errors import ForbiddenError, UnauthorizedError
from app.handlers import register_exception_handlers
from app.models import User
from app.repository import SQLiteProductRepository, SQLiteUserRepository, init_database
from app.schemas import (
    ErrorResponse,
    LoginRequest,
    ProductCreate,
    ProductUpdate,
    StockChange,
    UserCreate,
)
from app.service import AuthService, InventoryService


def _error(description: str) -> dict:
    """Dokumentasi satu jenis respons error untuk /docs. Semua memakai format ErrorResponse."""
    return {"model": ErrorResponse, "description": description}


ERROR_500 = {
    "description": "Kesalahan tak terduga pada server.",
    "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
}


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or get_settings()
    db_path = settings.database_path
    products = SQLiteProductRepository(db_path)
    users = SQLiteUserRepository(db_path)
    service = InventoryService(products)
    auth = AuthService(users, settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_database(db_path)
        auth.ensure_admin()
        yield

    app = FastAPI(
        title="API Inventaris",
        version="2.0.0",
        description=(
            "RESTful API untuk mengelola produk dan stok. "
            "Sebagian besar endpoint memerlukan token dari `/api/auth/login`."
        ),
        lifespan=lifespan,
    )
    app.state.service = service
    app.state.auth = auth
    register_exception_handlers(app)

    # ---------- Dependensi autentikasi dan otorisasi ----------

    bearer = HTTPBearer(auto_error=False)

    def current_user(
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    ) -> User:
        if credentials is None:
            raise UnauthorizedError("Login diperlukan untuk mengakses endpoint ini.")
        return auth.user_from_token(credentials.credentials)

    def admin_user(user: User = Depends(current_user)) -> User:
        if not user.is_admin:
            raise ForbiddenError("Hanya admin yang dapat melakukan tindakan ini.")
        return user

    # ---------- Keamanan HTTP ----------

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
        )
        return response

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        # Format 422 bawaan FastAPI tidak dipakai aplikasi ini, jadi disembunyikan.
        # Setiap endpoint juga mendapat dokumentasi 500 dengan format ErrorResponse.
        for path_item in schema.get("paths", {}).values():
            for operation in path_item.values():
                if isinstance(operation, dict):
                    responses = operation.setdefault("responses", {})
                    responses.pop("422", None)
                    responses.setdefault("500", ERROR_500)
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

    # ---------- Sistem ----------

    @app.get("/api/health", tags=["Sistem"])
    def health():
        if not service.check_database():
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "error", "database": "unreachable"},
            )
        return {"status": "ok", "database": "ok"}

    # ---------- Autentikasi ----------

    @app.post("/api/auth/login", tags=["Autentikasi"], responses={401: _error("Login gagal.")})
    def login(payload: LoginRequest):
        user = auth.login(payload.username, payload.password)
        return {
            "access_token": auth.issue_token(user),
            "token_type": "bearer",
            "expires_in": settings.token_expire_minutes * 60,
            "user": user.to_dict(),
        }

    @app.get("/api/auth/me", tags=["Autentikasi"], responses={401: _error("Belum login.")})
    def me(user: User = Depends(current_user)):
        return user.to_dict()

    @app.get("/api/users", tags=["Pengguna"], dependencies=[Depends(admin_user)])
    def list_users():
        return {"data": [u.to_dict() for u in auth.list_users()]}

    @app.post(
        "/api/users",
        status_code=status.HTTP_201_CREATED,
        tags=["Pengguna"],
        dependencies=[Depends(admin_user)],
        responses={400: _error("Data tidak valid."), 409: _error("Username sudah dipakai.")},
    )
    def create_user(payload: UserCreate):
        user = auth.create_user(payload.username, payload.password, payload.role)
        return user.to_dict()

    # ---------- Ringkasan dan produk (baca: semua peran) ----------

    @app.get("/api/summary", tags=["Ringkasan"], dependencies=[Depends(current_user)])
    def summary():
        return service.summary()

    @app.get("/api/categories", tags=["Produk"], dependencies=[Depends(current_user)])
    def list_categories():
        return {"data": service.categories()}

    @app.get("/api/products", tags=["Produk"], dependencies=[Depends(current_user)])
    def list_products(
        search: str = Query(default=""),
        category: str = Query(default=""),
    ):
        products_list = service.list_products(search, category)
        return {"data": [p.to_dict() for p in products_list], "total": len(products_list)}

    @app.get(
        "/api/products/{product_id}",
        tags=["Produk"],
        dependencies=[Depends(current_user)],
        responses={404: _error("Produk tidak ditemukan.")},
    )
    def get_product(product_id: int):
        return service.get_product(product_id).to_dict()

    # ---------- Ubah produk (admin saja) ----------

    @app.post(
        "/api/products",
        status_code=status.HTTP_201_CREATED,
        tags=["Produk"],
        dependencies=[Depends(admin_user)],
        responses={400: _error("Input tidak valid."), 409: _error("SKU sudah dipakai.")},
    )
    def create_product(payload: ProductCreate):
        return service.create_product(payload.model_dump()).to_dict()

    @app.put(
        "/api/products/{product_id}",
        tags=["Produk"],
        dependencies=[Depends(admin_user)],
        responses={400: _error("Input tidak valid."), 404: _error("Produk tidak ditemukan."),
                   409: _error("SKU sudah dipakai.")},
    )
    def update_product(product_id: int, payload: ProductUpdate):
        data = payload.model_dump(exclude_unset=True)
        return service.update_product(product_id, data).to_dict()

    @app.delete(
        "/api/products/{product_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
        tags=["Produk"],
        dependencies=[Depends(admin_user)],
        responses={404: _error("Produk tidak ditemukan.")},
    )
    def delete_product(product_id: int):
        service.delete_product(product_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    # ---------- Stok (semua peran, tercatat atas nama pengguna) ----------

    @app.post(
        "/api/products/{product_id}/stock",
        tags=["Stok"],
        responses={400: _error("Perubahan tidak valid."), 404: _error("Produk tidak ditemukan."),
                   409: _error("Stok tidak cukup.")},
    )
    def adjust_stock(product_id: int, payload: StockChange, user: User = Depends(current_user)):
        return service.adjust_stock(product_id, payload.change, user.username).to_dict()

    @app.get(
        "/api/products/{product_id}/movements",
        tags=["Stok"],
        dependencies=[Depends(admin_user)],
        responses={404: _error("Produk tidak ditemukan.")},
    )
    def list_movements(product_id: int):
        movements = service.list_movements(product_id)
        return {"data": [m.to_dict() for m in movements], "total": len(movements)}

    return app


app = create_app()
