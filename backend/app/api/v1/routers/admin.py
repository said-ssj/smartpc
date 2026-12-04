"""Administrative endpoints protected by provider-validated identity."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.account_security import AccountIdentity, require_admin, require_trusted_origin
from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.core.exceptions import AppError
from app.services.admin_service import (
    ProductInput,
    ProfileInput,
    dashboard,
    list_products,
    lookups,
    product_detail,
    profiles,
    save_product,
    save_profile,
    users,
)


def private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin), Depends(private_response)],
)
ReadDB = Annotated[Session, Depends(get_db_session)]
Config = Annotated[Settings, Depends(get_settings)]
WriteGuard = [Depends(require_trusted_origin)]


@router.get("/access")
def access(identity: Annotated[AccountIdentity, Depends(require_admin)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    return identity.user


@router.get("/dashboard")
def get_dashboard(db: ReadDB):
    return dashboard(db)


@router.get("/lookups")
def get_lookups(db: ReadDB):
    return lookups(db)


@router.get("/products")
def get_products(
    db: ReadDB,
    q: str = "",
    category: UUID | None = None,
    brand: UUID | None = None,
    active: bool | None = None,
    page: int = 1,
):
    if len(q) > 120 or not 1 <= page <= 10000:
        raise AppError("Filtros inválidos.", status_code=422, code="invalid_filters")
    return list_products(db, q, category, brand, active, page)


@router.get("/products/{product_id}")
def get_product(product_id: UUID, db: ReadDB):
    return product_detail(db, product_id)


@router.post("/products", dependencies=WriteGuard, status_code=201)
def create_product(payload: ProductInput, settings: Config):
    return save_product(settings, payload)


@router.put("/products/{product_id}", dependencies=WriteGuard)
def update_product(product_id: UUID, payload: ProductInput, settings: Config):
    return save_product(settings, payload, product_id)


@router.get("/profiles")
def get_profiles(db: ReadDB):
    return profiles(db)


@router.post("/profiles", dependencies=WriteGuard, status_code=201)
def create_profile(payload: ProfileInput, settings: Config):
    return save_profile(settings, payload)


@router.put("/profiles/{profile_id}", dependencies=WriteGuard)
def update_profile(profile_id: UUID, payload: ProfileInput, settings: Config):
    return save_profile(settings, payload, profile_id)


@router.get("/users")
def get_users(settings: Config, response: Response, page: int = 1):
    response.headers["Cache-Control"] = "no-store"
    if not 1 <= page <= 10000:
        raise AppError("Página inválida.", status_code=422, code="invalid_page")
    return users(settings, page)
