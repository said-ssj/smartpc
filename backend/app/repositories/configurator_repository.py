"""Read-only SQLAlchemy repository for Phase 4B configurator evaluation.

Executes batch queries exclusively against schema 'smartpc' (zero N+1 queries,
zero writes, zero leakage of private columns).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import (
    CompatibilidadCpuChipset,
    Producto,
    ValorAtributoProducto,
)


@dataclass(frozen=True)
class CatalogEvaluationSnapshot:
    """Trusted server-loaded rows shared within one recommendation request, never across users."""

    products: dict[UUID, Producto]
    chipset_rows: list[CompatibilidadCpuChipset]


class ConfiguratorRepository:
    """Batch read-only queries supporting server-side configurator evaluation."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def fetch_products_by_ids(self, product_ids: Sequence[UUID]) -> dict[UUID, Producto]:
        """Load requested products with category, brand, images, and EAV specs in batch."""
        unique_ids = list(dict.fromkeys(product_ids))
        if not unique_ids:
            return {}

        stmt = (
            select(Producto)
            .where(Producto.id.in_(unique_ids))
            .options(
                selectinload(Producto.categoria),
                selectinload(Producto.marca),
                selectinload(Producto.imagenes),
                selectinload(Producto.valores_atributo).selectinload(
                    ValorAtributoProducto.atributo
                ),
            )
        )
        rows = self._session.execute(stmt).scalars().all()
        return {prod.id: prod for prod in rows}

    def fetch_chipset_matrix(self) -> list[CompatibilidadCpuChipset]:
        """Load the generic CPU-chipset reference matrix in deterministic order."""
        stmt = select(CompatibilidadCpuChipset).order_by(
            CompatibilidadCpuChipset.socket.asc(),
            CompatibilidadCpuChipset.generacion.asc(),
            CompatibilidadCpuChipset.chipset.asc(),
            CompatibilidadCpuChipset.id.asc(),
        )
        return list(self._session.execute(stmt).scalars().all())
