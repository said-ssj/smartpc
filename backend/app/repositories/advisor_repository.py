"""Read-only SQLAlchemy repository for Phase 5A budget advisor and profile queries.

Executes batch SELECT queries exclusively against schema 'smartpc' (zero writes, zero N+1).
"""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import (
    CompatibilidadCpuChipset,
    FamiliaPerfilAsesoria,
    PerfilAsesoria,
    Producto,
    ReglaPresupuestoPerfil,
    ValorAtributoProducto,
)


class AdvisorRepository:
    """Batch read-only queries for advisory profiles, rules, active products, and chipset matrix."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def fetch_active_families(self) -> list[FamiliaPerfilAsesoria]:
        stmt = (
            select(FamiliaPerfilAsesoria)
            .where(FamiliaPerfilAsesoria.activo.is_(True))
            .order_by(
                FamiliaPerfilAsesoria.posicion.asc(),
                FamiliaPerfilAsesoria.nombre.asc(),
                FamiliaPerfilAsesoria.id.asc(),
            )
        )
        return list(self._session.execute(stmt).scalars().all())

    def fetch_active_profiles(self) -> list[PerfilAsesoria]:
        stmt = (
            select(PerfilAsesoria)
            .where(PerfilAsesoria.activo.is_(True))
            .order_by(PerfilAsesoria.nombre.asc(), PerfilAsesoria.id.asc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def fetch_profile_by_id(self, profile_id: UUID) -> PerfilAsesoria | None:
        stmt = select(PerfilAsesoria).where(PerfilAsesoria.id == profile_id)
        return self._session.execute(stmt).scalar_one_or_none()

    def fetch_families_by_ids(
        self, family_ids: Sequence[UUID]
    ) -> dict[UUID, FamiliaPerfilAsesoria]:
        unique_ids = list(dict.fromkeys(family_ids))
        if not unique_ids:
            return {}
        stmt = select(FamiliaPerfilAsesoria).where(FamiliaPerfilAsesoria.id.in_(unique_ids))
        rows = self._session.execute(stmt).scalars().all()
        return {fam.id: fam for fam in rows}

    def fetch_budget_rules_by_profile_ids(
        self, profile_ids: Sequence[UUID]
    ) -> dict[UUID, list[ReglaPresupuestoPerfil]]:
        unique_ids = list(dict.fromkeys(profile_ids))
        if not unique_ids:
            return {}
        stmt = (
            select(ReglaPresupuestoPerfil)
            .where(ReglaPresupuestoPerfil.perfil_id.in_(unique_ids))
            .order_by(
                ReglaPresupuestoPerfil.prioridad.asc().nulls_last(),
                ReglaPresupuestoPerfil.tipo_componente_codigo.asc(),
                ReglaPresupuestoPerfil.id.asc(),
            )
        )
        rows = self._session.execute(stmt).scalars().all()
        grouped: dict[UUID, list[ReglaPresupuestoPerfil]] = {pid: [] for pid in unique_ids}
        for row in rows:
            grouped.setdefault(row.perfil_id, []).append(row)
        return grouped

    def fetch_all_active_products_with_specs(self) -> list[Producto]:
        """Load all active catalog products with category, brand, images, and EAV specs in batch."""
        stmt = (
            select(Producto)
            .where(Producto.activo.is_(True))
            .options(
                selectinload(Producto.categoria),
                selectinload(Producto.marca),
                selectinload(Producto.imagenes),
                selectinload(Producto.valores_atributo).selectinload(
                    ValorAtributoProducto.atributo
                ),
            )
            .order_by(Producto.precio_base.asc(), Producto.id.asc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def fetch_chipset_matrix(self) -> list[CompatibilidadCpuChipset]:
        stmt = select(CompatibilidadCpuChipset).order_by(
            CompatibilidadCpuChipset.socket.asc(),
            CompatibilidadCpuChipset.generacion.asc(),
            CompatibilidadCpuChipset.chipset.asc(),
            CompatibilidadCpuChipset.id.asc(),
        )
        return list(self._session.execute(stmt).scalars().all())
