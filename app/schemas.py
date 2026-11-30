"""Skema data request/response (JSON) untuk API."""

from typing import Optional

from pydantic import BaseModel, ConfigDict


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    sku: str
    price: int
    stock: int = 0
    category: str = "Umum"


class ProductUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = None
    sku: Optional[str] = None
    price: Optional[int] = None
    stock: Optional[int] = None
    category: Optional[str] = None


class StockChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change: int


class ErrorDetail(BaseModel):
    type: str
    message: str
    status: int


class ErrorResponse(BaseModel):
    """Format error yang dikembalikan aplikasi untuk semua kegagalan."""

    error: ErrorDetail


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    password: str


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    password: str
    role: str = "staff"
