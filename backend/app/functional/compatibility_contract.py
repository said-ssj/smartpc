"""Pure immutable contracts and normalization helpers for SmartPC compatibility evaluation.

Separates:
- Pure attribute normalization (Python functional layer) from logical inference (SWI-Prolog).
- Logical conclusion (COMPATIBLE / CONFLICTO / CONDICIONAL / INDETERMINADO / NO_EVALUABLE)
  from evidence quality
  (COMERCIAL_POR_VERIFICAR / MATRIZ_GENERICA_CHIPSET / CERTIFICADA / INSUFICIENTE).

Key invariants (ADR 0002 + Phase 4A):
- Never invent missing power, dimension, connector, or BIOS data; missing stays None.
- Never deduce physical compatibility from commercial product names.
- Never conflate PSU continuous output, CPU TDP, CPU base power, and CPU max power.
- Never elevate commercial CATALOG_TECH_ sheets to VERIFICADA.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from app.functional.component_roles import ComponentRole
from app.functional.provenance import (
    DataOrigin,
    VerificationStatus,
    normalize_eav_row,
    resolve_commercial_review_status,
)
from app.functional.technical_dictionary import (
    CATALOG_TECH_STATUS_CODE,
    PowerMetricKind,
    is_private_attribute_code,
)

LogicalConclusion = Literal[
    "COMPATIBLE",
    "CONFLICTO",
    "CONDICIONAL",
    "INDETERMINADO",
    "NO_EVALUABLE",
]

EvidenceQuality = Literal[
    "COMERCIAL_POR_VERIFICAR",
    "MATRIZ_GENERICA_CHIPSET",
    "CERTIFICADA",
    "INSUFICIENTE",
]

ALL_PC_ROLES: tuple[ComponentRole, ...] = (
    ComponentRole.CPU,
    ComponentRole.PLACA,
    ComponentRole.RAM,
    ComponentRole.ALMACENAMIENTO,
    ComponentRole.GPU,
    ComponentRole.FUENTE,
    ComponentRole.GABINETE,
)


@dataclass(frozen=True, slots=True)
class NormalizedAttributeDatum:
    """Immutable typed attribute preserving original value, unit, and provenance."""

    key: str
    value: str | Decimal | bool | tuple[str, ...] | None
    unit: str | None
    original_value: str | Decimal | bool | None
    original_unit: str | None
    data_origin: DataOrigin
    review_status: VerificationStatus
    power_metric_kind: PowerMetricKind | None = None


@dataclass(frozen=True, slots=True)
class NormalizedComponent:
    """Immutable normalized PC component ready to be evaluated by SWI-Prolog."""

    product_id: UUID
    role: ComponentRole
    quantity: int = 1
    name: str | None = None
    review_status: VerificationStatus = VerificationStatus.POR_VERIFICAR
    data_origin: DataOrigin = DataOrigin.CATALOGO_COMERCIAL_EAV
    attributes: Mapping[str, NormalizedAttributeDatum] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.quantity < 1:
            raise ValueError("Component quantity must be >= 1.")
        if self.attributes is None:
            object.__setattr__(self, "attributes", {})


@dataclass(frozen=True, slots=True)
class ChipsetMatrixEntry:
    """Generic CPU-chipset reference row (does NOT certify exact board model or BIOS)."""

    socket: str
    generacion: str
    chipset: str
    requiere_actualizacion: bool = False


@dataclass(frozen=True, slots=True)
class RuleEvaluation:
    """Explainable outcome of a single compatibility rule evaluated in Prolog."""

    rule_code: str
    status: VerificationStatus
    logical_conclusion: LogicalConclusion
    evidence_quality: EvidenceQuality
    component_ids: tuple[str, ...]
    roles: tuple[str, ...]
    explanation: str
    conditions: tuple[str, ...] = ()
    missing_data: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CompatibilityEvaluationResult:
    """Complete explainable compatibility evaluation produced by SWI-Prolog."""

    overall_status: VerificationStatus
    is_complete: bool
    present_roles: tuple[str, ...]
    missing_roles: tuple[str, ...]
    omitted_rules: tuple[str, ...]
    rules: tuple[RuleEvaluation, ...]
    conditions: tuple[str, ...]
    missing_data: tuple[str, ...]
    engine_mode: str


def normalize_socket_token(raw: str | None) -> str | None:
    """Normalize a socket identifier to an uppercase alphanumeric token (e.g. 'AM5', 'LGA1700')."""
    if not raw or not raw.strip():
        return None
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", raw.strip().upper())
    return cleaned or None


def normalize_cpu_generation_token(raw: str | None) -> str | None:
    """Normalize CPU generation strings to match compatibilidad_cpu_chipset conventions.

    Examples:
    - 'Intel 12th Gen' -> 'INTEL 12'
    - 'Intel 14' -> 'INTEL 14'
    - 'Ryzen 7000' -> 'RYZEN 7000'
    """
    if not raw or not raw.strip():
        return None
    text = re.sub(r"\s+", " ", raw.strip().upper())
    # Match Intel Core 10th-14th gen variants -> 'INTEL <N>'
    intel_match = re.search(r"INTEL\s*(?:CORE\s*)?(\d{2})(?:TH|ST|ND|RD)?(?:\s*GEN)?\b", text)
    if intel_match:
        return f"INTEL {intel_match.group(1)}"
    # Match Ryzen 3000/4000/5000/7000/8000/9000 -> 'RYZEN <SERIES>'
    ryzen_match = re.search(r"RYZEN\s*(\d{4})\b", text)
    if ryzen_match:
        return f"RYZEN {ryzen_match.group(1)}"
    return text


def normalize_chipset_token(raw: str | None) -> str | None:
    """Normalize board chipset by stripping leading vendor prefix ('AMD ', 'Intel ')."""
    if not raw or not raw.strip():
        return None
    text = re.sub(r"\s+", " ", raw.strip().upper())
    text = re.sub(r"^(AMD|INTEL)\s+", "", text)
    return text.strip() or None


def normalize_memory_type_tokens(raw: str | None) -> tuple[str, ...]:
    """Extract canonical DDR memory standard tokens (e.g. 'DDR4 / DDR5' -> ('DDR4', 'DDR5'))."""
    if not raw or not raw.strip():
        return ()
    tokens = re.findall(r"\bDDR[345]\b", raw.strip().upper())
    seen: list[str] = []
    for tok in tokens:
        if tok not in seen:
            seen.append(tok)
    if seen:
        return tuple(seen)
    fallback = raw.strip().upper()
    return (fallback,) if fallback else ()


def normalize_form_factor_tokens(raw: str | None) -> tuple[str, ...]:
    """Extract canonical motherboard form factor tokens without substring collisions.

    Specifically prevents 'Micro-ATX' from falsely matching plain 'ATX'.
    Examples:
    - 'Micro-ATX' -> ('MICRO-ATX',)
    - 'E-ATX (hasta 280mm), ATX, Micro-ATX, Mini-ITX' -> ('E-ATX', 'ATX', 'MICRO-ATX', 'MINI-ITX')
    """
    if not raw or not raw.strip():
        return ()

    parts = re.split(r"[,;/|\n]+", raw.upper())
    canonical: list[str] = []
    for part in parts:
        cleaned = re.sub(r"\([^)]*\)", "", part).strip()
        if not cleaned:
            continue
        token: str | None = None
        if re.search(r"\bE[\s-]?ATX\b|\bEXTENDED[\s-]?ATX\b", cleaned):
            token = "E-ATX"
        elif re.search(r"\bMICRO[\s-]?ATX\b|\bM[\s-]?ATX\b|\bMATX\b", cleaned):
            token = "MICRO-ATX"
        elif re.search(r"\bMINI[\s-]?ITX\b|\bITX\b", cleaned):
            token = "MINI-ITX"
        elif re.search(r"\bATX\b", cleaned):
            token = "ATX"
        if token is not None and token not in canonical:
            canonical.append(token)
    return tuple(canonical)


def classify_storage_bus(form_factor: str | None, interface: str | None) -> str | None:
    """Classify a storage device into 'M2' or 'SATA' purely from explicit attributes.

    Never inspects commercial product names. Returns None if attributes are absent or ambiguous.
    """
    ff = (form_factor or "").upper()
    iface = (interface or "").upper()
    if "M.2" in ff or "M2" in ff:
        return "M2"
    if "SATA" in iface or "2.5" in ff or "3.5" in ff:
        return "SATA"
    return None


def build_normalized_component_from_eav(
    *,
    product_id: UUID,
    role: ComponentRole,
    raw_eav_rows: Sequence[Mapping[str, Any]],
    quantity: int = 1,
    name: str | None = None,
    certified_evidence: bool = False,
) -> NormalizedComponent:
    """Pure conversion from catalog EAV rows to an immutable NormalizedComponent.

    Private/internal attributes (INTERNAL_NOTES, POWER_NOTES, VARIANT_NOTES, metadata) are
    stripped. Missing attributes stay absent; no synthetic defaults are ever inserted.
    """
    raw_status: str | None = None
    for row in raw_eav_rows:
        code = str(row.get("codigo") or "").strip().upper()
        if code == CATALOG_TECH_STATUS_CODE and row.get("valor_texto"):
            raw_status = str(row["valor_texto"])
            break

    review_status = resolve_commercial_review_status(
        raw_status,
        has_certified_evidence=certified_evidence,
    )
    data_origin = (
        DataOrigin.EVIDENCIA_NORMALIZADA_CUARENTENA
        if certified_evidence
        else DataOrigin.CATALOGO_COMERCIAL_EAV
    )

    attrs: dict[str, NormalizedAttributeDatum] = {}
    for row in raw_eav_rows:
        code = str(row.get("codigo") or "").strip()
        if not code or is_private_attribute_code(code):
            continue

        normalized = normalize_eav_row(
            attribute_code=code,
            attribute_unit=row.get("unidad"),
            valor_texto=row.get("valor_texto"),
            valor_numero=row.get("valor_numero"),
            valor_booleano=row.get("valor_booleano"),
            raw_commercial_status=raw_status,
        )
        if normalized.is_internal or normalized.field_key is None:
            continue

        key = normalized.field_key
        val: str | Decimal | bool | tuple[str, ...] | None = normalized.normalized_value

        # Apply canonical token normalization for logic-evaluable text fields
        if key == "socket" and isinstance(val, str):
            val = normalize_socket_token(val)
        elif key == "generacion" and isinstance(val, str):
            val = normalize_cpu_generation_token(val)
        elif key == "chipset" and isinstance(val, str):
            val = normalize_chipset_token(val)
        elif key == "memory_type" and isinstance(val, str):
            tokens = normalize_memory_type_tokens(val)
            val = tokens if role == ComponentRole.CPU else (tokens[0] if tokens else None)
        elif (
            key == "form_factor"
            and isinstance(val, str)
            and role
            in {
                ComponentRole.PLACA,
                ComponentRole.GABINETE,
            }
        ):
            ff_tokens = normalize_form_factor_tokens(val)
            val = (
                ff_tokens
                if role == ComponentRole.GABINETE
                else (ff_tokens[0] if ff_tokens else None)
            )

        attrs[key] = NormalizedAttributeDatum(
            key=key,
            value=val,
            unit=normalized.normalized_unit,
            original_value=normalized.original_value,
            original_unit=normalized.original_unit,
            data_origin=data_origin if certified_evidence else normalized.data_origin,
            review_status=review_status,
            power_metric_kind=normalized.power_metric_kind,
        )

    return NormalizedComponent(
        product_id=product_id,
        role=role,
        quantity=quantity,
        name=name,
        review_status=review_status,
        data_origin=data_origin,
        attributes=attrs,
    )


def _datum_scalar_for_prolog(datum: NormalizedAttributeDatum | None) -> Any:
    if datum is None or datum.value is None:
        return None
    if isinstance(datum.value, Decimal):
        return float(datum.value)
    if isinstance(datum.value, tuple):
        return list(datum.value)
    return datum.value


def serialize_evaluation_payload(
    components: Sequence[NormalizedComponent],
    chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
) -> dict[str, Any]:
    """Serialize normalized components and chipset matrix into a pure JSON-safe payload for Prolog.

    Explicitly separates power metrics by semantic field (continuous_w, max_w, board_w,
    estimated_w, power_w, recommended_psu_w) and never mixes TDP or base_w into max power.
    """
    serialized_components: list[dict[str, Any]] = []
    for comp in components:
        a = comp.attributes
        if comp.role == ComponentRole.ALMACENAMIENTO:
            ff_val = a.get("form_factor")
            if_val = a.get("interface")
            bus = classify_storage_bus(
                str(ff_val.value) if ff_val and ff_val.value is not None else None,
                str(if_val.value) if if_val and if_val.value is not None else None,
            )
        else:
            bus = None

        serialized_components.append(
            {
                "id": str(comp.product_id),
                "role": comp.role.value,
                "quantity": comp.quantity,
                "certified": comp.review_status == VerificationStatus.VERIFICADA,
                "review_status": comp.review_status.value,
                "data_origin": comp.data_origin.value,
                # Common & role-specific normalized attributes (None if absent)
                "socket": _datum_scalar_for_prolog(a.get("socket")),
                "generacion": _datum_scalar_for_prolog(a.get("generacion")),
                "chipset": _datum_scalar_for_prolog(a.get("chipset")),
                "memory_type": (
                    _datum_scalar_for_prolog(a.get("memory_type"))
                    if comp.role != ComponentRole.CPU
                    else None
                ),
                "memory_types": (
                    list(a["memory_type"].value)
                    if comp.role == ComponentRole.CPU
                    and "memory_type" in a
                    and isinstance(a["memory_type"].value, tuple)
                    else (
                        [a["memory_type"].value]
                        if comp.role == ComponentRole.CPU
                        and "memory_type" in a
                        and isinstance(a["memory_type"].value, str)
                        else None
                    )
                ),
                "capacity_gb": _datum_scalar_for_prolog(a.get("capacity_gb")),
                "modules": _datum_scalar_for_prolog(a.get("modules")),
                "speed_mts": _datum_scalar_for_prolog(a.get("speed_mts")),
                "memory_max_gb": _datum_scalar_for_prolog(a.get("memory_max_gb")),
                "memory_slots": _datum_scalar_for_prolog(a.get("memory_slots")),
                "memory_oc_mts": _datum_scalar_for_prolog(a.get("memory_oc_mts")),
                "m2_slots": _datum_scalar_for_prolog(a.get("m2_slots")),
                "sata_ports": _datum_scalar_for_prolog(a.get("sata_ports")),
                "storage_bus": bus,
                "form_factor": (
                    _datum_scalar_for_prolog(a.get("form_factor"))
                    if comp.role == ComponentRole.PLACA
                    else None
                ),
                "supported_form_factors": (
                    list(a["form_factor"].value)
                    if comp.role == ComponentRole.GABINETE
                    and "form_factor" in a
                    and isinstance(a["form_factor"].value, tuple)
                    else None
                ),
                "gpu_max_length_mm": _datum_scalar_for_prolog(a.get("gpu_max_length_mm")),
                "psu_max_length_mm": _datum_scalar_for_prolog(a.get("psu_max_length_mm")),
                "length_mm": _datum_scalar_for_prolog(a.get("length_mm")),
                "psu_form_factor": (
                    _datum_scalar_for_prolog(a.get("form_factor"))
                    if comp.role == ComponentRole.FUENTE
                    else None
                ),
                "supported_psu_form_factors": _datum_scalar_for_prolog(a.get("psu_form_factor")),
                # Strictly separated power attributes (never conflated!)
                "psu_continuous_w": _datum_scalar_for_prolog(a.get("continuous_w")),
                "gpu_recommended_psu_w": _datum_scalar_for_prolog(a.get("recommended_psu_w")),
                "cpu_max_w": _datum_scalar_for_prolog(a.get("max_w")),
                "gpu_board_w": _datum_scalar_for_prolog(a.get("board_w")),
                "board_estimated_w": _datum_scalar_for_prolog(a.get("estimated_w")),
                "component_power_w": _datum_scalar_for_prolog(a.get("power_w")),
                "igpu": _datum_scalar_for_prolog(a.get("igpu")),
                "cooler_included": _datum_scalar_for_prolog(a.get("cooler_included")),
                "board_revision": _datum_scalar_for_prolog(a.get("revision")),
            }
        )

    serialized_matrix = [
        {
            "socket": normalize_socket_token(entry.socket) or entry.socket.upper(),
            "generacion": normalize_cpu_generation_token(entry.generacion)
            or entry.generacion.upper(),
            "chipset": normalize_chipset_token(entry.chipset) or entry.chipset.upper(),
            "requiere_actualizacion": bool(entry.requiere_actualizacion),
        }
        for entry in chipset_matrix
    ]

    return {
        "components": serialized_components,
        "chipset_matrix": serialized_matrix,
    }
