"""Penanganan error terpusat: setiap error dikembalikan sebagai JSON yang konsisten."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors import AppError

logger = logging.getLogger("inventaris")


def error_response(status_code: int, error_type: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"type": error_type, "message": message, "status": status_code}},
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        return error_response(exc.status_code, exc.error_type, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        # Input kosong, tipe data salah, atau field wajib yang hilang -> 400 Bad Request.
        messages = []
        for err in exc.errors():
            field = str(err["loc"][-1]) if err.get("loc") else "data"
            messages.append(f"Field '{field}' tidak valid: {err['msg']}.")
        return error_response(400, "validation_error", " ".join(messages) or "Data tidak valid.")

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        error_type = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        message = "Endpoint tidak ditemukan." if exc.status_code == 404 else str(exc.detail)
        return error_response(exc.status_code, error_type, message)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        # Detail teknis hanya dicatat di log, tidak dikirim ke klien.
        logger.exception("Kesalahan tak terduga pada %s", request.url.path)
        return error_response(500, "internal_error", "Terjadi kesalahan pada server.")
