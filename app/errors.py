"""Kelas exception khusus aplikasi. Setiap error membawa HTTP status code-nya."""


class AppError(Exception):
    """Basis dari semua error yang dikenali aplikasi."""

    status_code = 500
    error_type = "internal_error"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """Input tidak valid, misalnya nama kosong atau harga negatif."""

    status_code = 400
    error_type = "validation_error"


class NotFoundError(AppError):
    """Data yang diminta tidak ditemukan."""

    status_code = 404
    error_type = "not_found"


class ConflictError(AppError):
    """Data bertabrakan dengan data lain, misalnya SKU yang sudah dipakai."""

    status_code = 409
    error_type = "conflict"


class InsufficientStockError(AppError):
    """Stok tidak cukup untuk dikurangi."""

    status_code = 409
    error_type = "insufficient_stock"


class UnauthorizedError(AppError):
    """Belum login atau token tidak valid."""

    status_code = 401
    error_type = "unauthorized"


class ForbiddenError(AppError):
    """Sudah login, tetapi peran tidak punya izin untuk tindakan ini."""

    status_code = 403
    error_type = "forbidden"
