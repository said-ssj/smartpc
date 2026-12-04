"""Catalog administration using a restricted, separate write connection."""

from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Literal
from uuid import UUID, uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import normalize_sqlalchemy_postgres_url
from app.core.exceptions import AppError, ServiceNotConfiguredError
from app.functional.component_roles import ComponentRole
from app.repositories import admin_repository as repo


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    nombre: str = Field(min_length=1, max_length=300)
    sku: str = Field(min_length=1, max_length=120)
    categoria_id: UUID
    marca_id: UUID | None = None
    tipo_id: UUID
    precio_base: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    activo: bool = True
    imagen_url: HttpUrl | None = None
    estado: Literal["Por verificar", "Verificada", "Sin ficha"] = "Por verificar"
    fuente_verificacion: HttpUrl | None = None
    specs: dict[str, str | bool | None] = Field(default_factory=dict, max_length=70)


class BudgetRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo_componente_codigo: ComponentRole
    porcentaje_min: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)
    porcentaje_max: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)
    obligatorio: bool = False
    prioridad: int = Field(default=5, ge=1, le=100)

    @model_validator(mode="after")
    def valid_range(self):
        if (
            self.porcentaje_min is not None
            and self.porcentaje_max is not None
            and self.porcentaje_min > self.porcentaje_max
        ):
            raise ValueError("El porcentaje mínimo supera al máximo.")
        return self


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    familia_id: UUID
    codigo: str = Field(min_length=1, max_length=100)
    nombre: str = Field(min_length=1, max_length=200)
    descripcion: str | None = Field(default=None, max_length=1000)
    ram_minima_gb: int = Field(ge=1, le=1024)
    requiere_gpu_dedicada: bool = False
    prioridad_cpu: int = Field(default=5, ge=1, le=100)
    prioridad_gpu: int = Field(default=5, ge=1, le=100)
    presupuesto_sugerido_min: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    presupuesto_sugerido_max: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    activo: bool = True
    reglas: list[BudgetRule] = Field(default_factory=list, max_length=7)

    @model_validator(mode="after")
    def valid_rules(self):
        low, high = self.presupuesto_sugerido_min, self.presupuesto_sugerido_max
        if low is not None and high is not None and low > high:
            raise ValueError("El presupuesto mínimo supera al máximo.")
        if len({r.tipo_componente_codigo for r in self.reglas}) != len(self.reglas):
            raise ValueError("Solo se admite una regla por componente.")
        return self


dashboard = repo.dashboard
list_products = repo.list_products
lookups = repo.lookups
product_detail = repo.product_detail
profiles = repo.profiles


@lru_cache(maxsize=1)
def _write_engine(url: str):
    return create_engine(
        normalize_sqlalchemy_postgres_url(url), pool_pre_ping=True, pool_size=2, max_overflow=1
    )


def _write(settings: Settings, operation):
    if not settings.admin_database_url:
        raise ServiceNotConfiguredError("administración de catálogo")
    try:
        with Session(_write_engine(settings.admin_database_url)) as db, db.begin():
            return operation(db)
    except IntegrityError as exc:
        raise AppError(
            "Ya existe el código o SKU, o una referencia cambió.",
            status_code=409,
            code="admin_conflict",
        ) from exc


def save_product(settings: Settings, payload: ProductInput, product_id: UUID | None = None):
    data = payload.model_dump(exclude={"specs", "imagen_url", "estado", "fuente_verificacion"})
    return _write(
        settings,
        lambda db: repo.save_product(
            db,
            product_id,
            data,
            payload.specs,
            str(payload.imagen_url) if payload.imagen_url else None,
            datetime.now(UTC),
            uuid4(),
            payload.estado,
            str(payload.fuente_verificacion) if payload.fuente_verificacion else None,
        ),
    )


def save_profile(settings: Settings, payload: ProfileInput, profile_id: UUID | None = None):
    data = payload.model_dump(exclude={"reglas"})
    rules = [rule.model_dump() for rule in payload.reglas]
    return _write(
        settings,
        lambda db: repo.save_profile(db, profile_id, data, rules, datetime.now(UTC), uuid4()),
    )


def users(settings: Settings, page: int):
    if not settings.supabase_secret_key or not settings.supabase_url:
        raise ServiceNotConfiguredError("lista de usuarios")
    secret = settings.supabase_secret_key
    headers = {"apikey": secret}
    if not secret.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {secret}"
    try:
        response = httpx.get(
            settings.supabase_url.rstrip("/") + "/auth/v1/admin/users",
            params={"page": page, "per_page": 25},
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise AppError(
            "No se pudo consultar la lista de usuarios.",
            status_code=503,
            code="admin_users_unavailable",
        ) from exc
    listed = response.json().get("users", [])
    return {
        "items": [
            {
                "email": user.get("email"),
                "created_at": user.get("created_at"),
                "confirmed": bool(user.get("email_confirmed_at")),
                "role": "admin"
                if (user.get("app_metadata") or {}).get("smartpc_role") == "admin"
                else "usuario",
            }
            for user in listed
        ],
        "has_next": len(listed) == 25,
    }
