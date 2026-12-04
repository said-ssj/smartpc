"""Pure functional normalization and provenance rules for SmartPC catalog data.

Key invariants:
- Preserve original value, unit, family, field key, and review status.
- Commercial CATALOG_TECH_ sheets NEVER certify compatibility; they stay POR_VERIFICAR.
- Numeric quantities and contractual prices use exact Decimal (never float).
- Missing values remain None; never inject synthetic fallback values.
- Domain status precedence: INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from urllib.parse import urlparse

from app.functional.technical_dictionary import (
    CATALOG_TECH_BY_CODE,
    CATALOG_TECH_METADATA_CODES,
    CATALOG_TECH_PREFIX,
    LEGACY_ATTRIBUTE_MAPPINGS,
    PowerMetricKind,
    is_internal_attribute_code,
    is_public_filter_code,
    lookup_field_spec,
)


class VerificationStatus(StrEnum):
    """Four-state domain compatibility and technical verification model."""

    INCOMPATIBLE = "INCOMPATIBLE"
    POR_VERIFICAR = "POR_VERIFICAR"
    CONDICIONAL = "CONDICIONAL"
    VERIFICADA = "VERIFICADA"


_STATUS_PRECEDENCE: dict[VerificationStatus, int] = {
    VerificationStatus.INCOMPATIBLE: 4,
    VerificationStatus.POR_VERIFICAR: 3,
    VerificationStatus.CONDICIONAL: 2,
    VerificationStatus.VERIFICADA: 1,
}


class DataOrigin(StrEnum):
    """Explicit provenance tag distinguishing commercial EAV from certified evidence."""

    CATALOGO_COMERCIAL_EAV = "CATALOGO_COMERCIAL_EAV"
    EAV_LEGACY = "EAV_LEGACY"
    MATRIZ_GENERICA_CHIPSET = "MATRIZ_GENERICA_CHIPSET"
    EVIDENCIA_NORMALIZADA_CUARENTENA = "EVIDENCIA_NORMALIZADA_CUARENTENA"


class ImageUrlOrigin(StrEnum):
    """Provenance classification for catalog image URLs without downloading binaries."""

    SUPABASE_ORIGEN_RYA = "SUPABASE_ORIGEN_RYA"
    UNSPLASH_REQUIERE_REVISION = "UNSPLASH_REQUIERE_REVISION"
    GOOGLE_THUMBNAIL_REQUIERE_REVISION = "GOOGLE_THUMBNAIL_REQUIERE_REVISION"
    EXTERNA_REQUIERE_REVISION = "EXTERNA_REQUIERE_REVISION"


@dataclass(frozen=True, slots=True)
class NormalizedTechnicalAttribute:
    """Immutable normalized representation of a single EAV technical attribute value."""

    original_code: str
    family: str | None
    field_key: str | None
    original_value: str | Decimal | bool | None
    original_unit: str | None
    normalized_value: str | Decimal | bool | None
    normalized_unit: str | None
    power_metric_kind: PowerMetricKind | None
    data_origin: DataOrigin
    review_status: VerificationStatus
    is_internal: bool
    public_filterable: bool
    conversion_notes: tuple[str, ...] = ()


def combine_verification_statuses(
    statuses: Iterable[VerificationStatus],
) -> VerificationStatus:
    """Aggregate statuses: INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA.

    Fixes the RYA Java defect where combinarResultados could drop POR_VERIFICAR.
    An empty set of evaluations defaults conservatively to POR_VERIFICAR.
    """
    items = tuple(statuses)
    if not items:
        return VerificationStatus.POR_VERIFICAR
    return max(items, key=lambda item: _STATUS_PRECEDENCE[item])


def resolve_commercial_review_status(
    raw_status_text: str | None,
    *,
    has_certified_evidence: bool = False,
) -> VerificationStatus:
    """Determine technical verification status for commercial catalog data.

    Commercial CATALOG_TECH_ sheets cannot be elevated to VERIFICADA on their own,
    even if a source URL is present. Only explicit certified evidence can reach VERIFICADA.
    """
    if has_certified_evidence:
        return VerificationStatus.VERIFICADA
    _ = raw_status_text  # Commercial sheet text never upgrades verification status alone.
    return VerificationStatus.POR_VERIFICAR


def classify_image_url(
    url: str, *, rya_project_ref: str = "rasudbiaxwyoojxxdutz"
) -> ImageUrlOrigin:
    """Classify an image URL's provenance purely from its host without remote requests."""
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if rya_project_ref.lower() in host and host.endswith("supabase.co"):
        return ImageUrlOrigin.SUPABASE_ORIGEN_RYA
    if "unsplash.com" in host:
        return ImageUrlOrigin.UNSPLASH_REQUIERE_REVISION
    if "googleusercontent.com" in host or "gstatic.com" in host or "google.com" in host:
        return ImageUrlOrigin.GOOGLE_THUMBNAIL_REQUIERE_REVISION
    return ImageUrlOrigin.EXTERNA_REQUIERE_REVISION


def to_exact_decimal(raw: Decimal | int | str | None) -> Decimal | None:
    """Convert a numeric value to exact Decimal without binary float rounding.

    Rejects float inputs explicitly when contractual precision is required unless
    already converted via string/Decimal.
    """
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise ValueError("Boolean value cannot be converted to exact Decimal.")
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, int):
        return Decimal(raw)
    if isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned:
            return None
        try:
            return Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal string: {raw!r}") from exc
    raise TypeError(f"Expected Decimal, int, str, or None for exact numeric value, got {type(raw)}")


def extract_single_eav_value(
    *,
    valor_texto: str | None,
    valor_numero: Decimal | int | str | None,
    valor_booleano: bool | None,
) -> tuple[str | Decimal | bool, str]:
    """Validate that an EAV row holds exactly one typed value and return (value, kind)."""
    present: list[tuple[str | Decimal | bool, str]] = []
    if valor_texto is not None:
        present.append((valor_texto, "TEXTO"))
    if valor_numero is not None:
        dec = to_exact_decimal(valor_numero)
        assert dec is not None
        present.append((dec, "NUMERO"))
    if valor_booleano is not None:
        if not isinstance(valor_booleano, bool):
            raise ValueError("valor_booleano must be a boolean.")
        present.append((valor_booleano, "BOOLEANO"))

    if len(present) != 1:
        raise ValueError(
            f"EAV row must contain exactly 1 non-null typed value, found {len(present)}."
        )
    return present[0]


def normalize_eav_row(
    *,
    attribute_code: str,
    attribute_unit: str | None,
    valor_texto: str | None = None,
    valor_numero: Decimal | int | str | None = None,
    valor_booleano: bool | None = None,
    raw_commercial_status: str | None = None,
) -> NormalizedTechnicalAttribute:
    """Pure conversion of a single source EAV row into a normalized attribute with provenance."""
    raw_value, _kind = extract_single_eav_value(
        valor_texto=valor_texto,
        valor_numero=valor_numero,
        valor_booleano=valor_booleano,
    )
    code_upper = attribute_code.strip().upper()
    code_lower = attribute_code.strip().lower()
    review_status = resolve_commercial_review_status(
        raw_commercial_status, has_certified_evidence=False
    )

    # 1. Commercial CATALOG_TECH_ metadata codes (TYPE, STATUS, SOURCE)
    if code_upper in CATALOG_TECH_METADATA_CODES:
        return NormalizedTechnicalAttribute(
            original_code=attribute_code,
            family=None,
            field_key=code_upper.removeprefix(CATALOG_TECH_PREFIX).lower(),
            original_value=raw_value,
            original_unit=attribute_unit,
            normalized_value=raw_value,
            normalized_unit=attribute_unit,
            power_metric_kind=None,
            data_origin=DataOrigin.CATALOGO_COMERCIAL_EAV,
            review_status=review_status,
            is_internal=True,
            public_filterable=False,
            conversion_notes=("Metadato de ficha comercial; no certifica compatibilidad.",),
        )

    # 2. Known commercial CATALOG_TECH_<FAMILY>_<FIELD> attribute
    spec = CATALOG_TECH_BY_CODE.get(code_upper)
    if spec is not None:
        return NormalizedTechnicalAttribute(
            original_code=attribute_code,
            family=spec.family,
            field_key=spec.key,
            original_value=raw_value,
            original_unit=attribute_unit,
            normalized_value=raw_value,
            normalized_unit=spec.unit if spec.unit is not None else attribute_unit,
            power_metric_kind=spec.power_metric_kind,
            data_origin=DataOrigin.CATALOGO_COMERCIAL_EAV,
            review_status=review_status,
            is_internal=is_internal_attribute_code(code_upper),
            public_filterable=is_public_filter_code(code_upper),
            conversion_notes=(),
        )

    # 3. Known legacy EAV attribute (LegacyProductTechnicalReader)
    legacy = LEGACY_ATTRIBUTE_MAPPINGS.get(code_lower)
    if legacy is not None:
        target_spec = lookup_field_spec(legacy.family, legacy.field_key)
        normalized_val: str | Decimal | bool = raw_value
        notes: list[str] = []
        if legacy.scale_divisor is not None and isinstance(raw_value, Decimal):
            normalized_val = raw_value / legacy.scale_divisor
        if legacy.note:
            notes.append(legacy.note)

        return NormalizedTechnicalAttribute(
            original_code=attribute_code,
            family=legacy.family,
            field_key=legacy.field_key,
            original_value=raw_value,
            original_unit=attribute_unit or legacy.source_unit,
            normalized_value=normalized_val,
            normalized_unit=legacy.target_unit or (target_spec.unit if target_spec else None),
            power_metric_kind=target_spec.power_metric_kind if target_spec else None,
            data_origin=DataOrigin.EAV_LEGACY,
            review_status=VerificationStatus.POR_VERIFICAR,
            is_internal=False,
            public_filterable=False,
            conversion_notes=tuple(notes),
        )

    # 4. Unknown / custom attribute preserved conservatively without guessing semantics
    origin = (
        DataOrigin.CATALOGO_COMERCIAL_EAV
        if code_upper.startswith(CATALOG_TECH_PREFIX)
        else DataOrigin.EAV_LEGACY
    )
    return NormalizedTechnicalAttribute(
        original_code=attribute_code,
        family=None,
        field_key=None,
        original_value=raw_value,
        original_unit=attribute_unit,
        normalized_value=raw_value,
        normalized_unit=attribute_unit,
        power_metric_kind=None,
        data_origin=origin,
        review_status=VerificationStatus.POR_VERIFICAR,
        is_internal=is_internal_attribute_code(code_upper),
        public_filterable=False,
        conversion_notes=("Atributo fuera del diccionario canónico; preservado sin reclasificar.",),
    )
