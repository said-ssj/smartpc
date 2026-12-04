"""SQLAlchemy 2.0 ORM models mapped to the private PostgreSQL schema 'smartpc'.

These models mirror the exact 12 tables deployed in Supabase project owigqwbyubyjctvikxga
and defined in database/migrations/20261203020000_create_smartpc_catalog_lot1.sql.
No DDL or Base.metadata.create_all() is ever executed from these models.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CHAR,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

SMARTPC_SCHEMA = "smartpc"


class Categoria(Base):
    """Hierarchical catalog category in smartpc.categorias."""

    __tablename__ = "categorias"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    parent_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.categorias.id", ondelete="RESTRICT"),
        nullable=True,
    )
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    acronimo: Mapped[str | None] = mapped_column(String(100), nullable=True)
    posicion: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    productos: Mapped[list[Producto]] = relationship(back_populates="categoria")


class Marca(Base):
    """Catalog brand in smartpc.marcas."""

    __tablename__ = "marcas"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    productos: Mapped[list[Producto]] = relationship(back_populates="marca")


class TipoProducto(Base):
    """Product type lookup in smartpc.tipos_producto."""

    __tablename__ = "tipos_producto"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    codigo: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    productos: Mapped[list[Producto]] = relationship(back_populates="tipo")


class Producto(Base):
    """Catalog product in smartpc.productos (strictly without cost/commerce/PII columns)."""

    __tablename__ = "productos"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    categoria_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.categorias.id", ondelete="RESTRICT"),
        nullable=False,
    )
    marca_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.marcas.id", ondelete="RESTRICT"),
        nullable=True,
    )
    tipo_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.tipos_producto.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sku: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    nombre: Mapped[str] = mapped_column(String(300), nullable=False)
    slug: Mapped[str] = mapped_column(String(300), nullable=False, unique=True)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    precio_base: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    moneda_referencia: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="PEN")
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    categoria: Mapped[Categoria] = relationship(back_populates="productos")
    marca: Mapped[Marca | None] = relationship(back_populates="productos")
    tipo: Mapped[TipoProducto] = relationship(back_populates="productos")
    imagenes: Mapped[list[ImagenProducto]] = relationship(
        back_populates="producto",
        order_by=(
            "desc(ImagenProducto.principal), asc(ImagenProducto.posicion), asc(ImagenProducto.id)"
        ),
    )
    valores_atributo: Mapped[list[ValorAtributoProducto]] = relationship(back_populates="producto")


class ImagenProducto(Base):
    """Product gallery image in smartpc.imagenes_producto with URL provenance."""

    __tablename__ = "imagenes_producto"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    producto_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.productos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    texto_alternativo: Mapped[str | None] = mapped_column(String(300), nullable=True)
    posicion: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    principal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    origen_url: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    producto: Mapped[Producto] = relationship(back_populates="imagenes")


class AtributoTecnico(Base):
    """Technical EAV attribute definition in smartpc.atributos_tecnicos."""

    __tablename__ = "atributos_tecnicos"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    codigo: Mapped[str] = mapped_column(String(180), nullable=False, unique=True)
    nombre: Mapped[str] = mapped_column(String(250), nullable=False)
    tipo_dato: Mapped[str] = mapped_column(String(20), nullable=False)
    unidad: Mapped[str | None] = mapped_column(String(50), nullable=True)
    filtrable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AtributoCategoria(Base):
    """Category-to-attribute association in smartpc.atributos_categoria."""

    __tablename__ = "atributos_categoria"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    categoria_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.categorias.id", ondelete="RESTRICT"),
        nullable=False,
    )
    atributo_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.atributos_tecnicos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    obligatorio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    atributo: Mapped[AtributoTecnico] = relationship()


class ValorAtributoProducto(Base):
    """Typed EAV attribute value in smartpc.valores_atributo_producto (exact single value)."""

    __tablename__ = "valores_atributo_producto"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    producto_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.productos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    atributo_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.atributos_tecnicos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    valor_texto: Mapped[str | None] = mapped_column(String(500), nullable=True)
    valor_numero: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    valor_booleano: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    producto: Mapped[Producto] = relationship(back_populates="valores_atributo")
    atributo: Mapped[AtributoTecnico] = relationship()


class FamiliaPerfilAsesoria(Base):
    """Advisory profile family in smartpc.familias_perfil_asesoria."""

    __tablename__ = "familias_perfil_asesoria"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    codigo: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    icono: Mapped[str | None] = mapped_column(String(100), nullable=True)
    posicion: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PerfilAsesoria(Base):
    """Advisory profile in smartpc.perfiles_asesoria."""

    __tablename__ = "perfiles_asesoria"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    familia_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.familias_perfil_asesoria.id", ondelete="RESTRICT"),
        nullable=False,
    )
    codigo: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    prioridad_cpu: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    prioridad_gpu: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    ram_minima_gb: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    requiere_gpu_dedicada: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    presupuesto_sugerido_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    presupuesto_sugerido_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReglaPresupuestoPerfil(Base):
    """Informative budget split rule in smartpc.reglas_presupuesto_perfil."""

    __tablename__ = "reglas_presupuesto_perfil"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    perfil_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SMARTPC_SCHEMA}.perfiles_asesoria.id", ondelete="CASCADE"),
        nullable=False,
    )
    tipo_componente_codigo: Mapped[str] = mapped_column(String(80), nullable=False)
    porcentaje_min: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    porcentaje_max: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    obligatorio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    prioridad: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CompatibilidadCpuChipset(Base):
    """Generic CPU-chipset reference matrix in smartpc.compatibilidad_cpu_chipset.

    Does NOT certify exact motherboard model, hardware revision, or BIOS compatibility.
    """

    __tablename__ = "compatibilidad_cpu_chipset"
    __table_args__ = {"schema": SMARTPC_SCHEMA}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    socket: Mapped[str] = mapped_column(String(80), nullable=False)
    generacion: Mapped[str] = mapped_column(String(120), nullable=False)
    chipset: Mapped[str] = mapped_column(String(100), nullable=False)
    requiere_actualizacion: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    alcance_referencia: Mapped[str] = mapped_column(
        String(50), nullable=False, default="MATRIZ_GENERICA_CHIPSET"
    )
    origen_esquema: Mapped[str] = mapped_column(String(30), nullable=False, default="rya")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
