"""Pure technical attribute dictionary ported from RYA-Tech Java reference.

Sources inspected (commit f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0):
- ProductTechnicalData.java (CATALOG_TECH_<FAMILY>_<FIELD> commercial contract)
- LegacyProductTechnicalReader.java (legacy EAV mappings & unit conversions)

Key design invariants:
- Never conflate PSU continuous output, CPU TDP, CPU base power (PBP), CPU max power (PPT/MTP),
  GPU board power, GPU recommended PSU, motherboard estimated power, or cooler thermal capacity.
- Internal notes and metadata codes never appear as public filters.
- Missing values remain absent (None); never substitute synthetic fallback wattages.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Literal

CATALOG_TECH_PREFIX = "CATALOG_TECH_"
CATALOG_TECH_TYPE_CODE = "CATALOG_TECH_TYPE"
CATALOG_TECH_STATUS_CODE = "CATALOG_TECH_STATUS"
CATALOG_TECH_SOURCE_CODE = "CATALOG_TECH_SOURCE"
ADMIN_REVIEW_SOURCE_CODE = "CATALOG_TECH_ADMIN_REVIEW_SOURCE"
CATALOG_TECH_METADATA_CODES: frozenset[str] = frozenset(
    {
        CATALOG_TECH_TYPE_CODE,
        CATALOG_TECH_STATUS_CODE,
        CATALOG_TECH_SOURCE_CODE,
        ADMIN_REVIEW_SOURCE_CODE,
    }
)

FieldValueType = Literal["TEXTO", "NUMERO", "BOOLEANO"]


class PowerMetricKind(StrEnum):
    """Explicit semantic role for power-related attributes to prevent mixing metrics."""

    PSU_CONTINUOUS_OUTPUT = "PSU_CONTINUOUS_OUTPUT"
    CPU_TDP_DECLARED = "CPU_TDP_DECLARED"
    CPU_BASE_POWER = "CPU_BASE_POWER"
    CPU_MAX_POWER = "CPU_MAX_POWER"
    BOARD_ESTIMATED_POWER = "BOARD_ESTIMATED_POWER"
    GPU_BOARD_POWER = "GPU_BOARD_POWER"
    GPU_RECOMMENDED_PSU = "GPU_RECOMMENDED_PSU"
    COMPONENT_PUBLISHED_POWER = "COMPONENT_PUBLISHED_POWER"
    COOLER_THERMAL_CAPACITY = "COOLER_THERMAL_CAPACITY"


@dataclass(frozen=True, slots=True)
class TechnicalFieldSpec:
    """Immutable specification of a canonical technical field within a family."""

    family: str
    key: str
    label: str
    value_type: FieldValueType
    unit: str | None = None
    integer_only: bool = False
    positive_only: bool = False
    power_metric_kind: PowerMetricKind | None = None
    is_internal: bool = False

    @property
    def catalog_tech_code(self) -> str:
        return f"{CATALOG_TECH_PREFIX}{self.family.upper()}_{self.key.upper()}"


@dataclass(frozen=True, slots=True)
class LegacyAttributeMapping:
    """Immutable mapping from a legacy EAV attribute code to its canonical field."""

    legacy_code: str
    family: str
    field_key: str
    source_unit: str | None
    target_unit: str | None
    scale_divisor: Decimal | None = None
    note: str | None = None


_NON_PUBLIC_FILTER_KEYS: frozenset[str] = frozenset(
    {
        "internal_notes",
        "power_notes",
        "variant_notes",
        "connectors",
        "power_connectors",
        "pcie",
        "storage_interfaces",
        "video_outputs",
        "sensitivity",
        "microphone_type",
        "video_modes",
        "refresh_modes",
        "response_metric",
        "power_requirements",
        "measurement_conditions",
        "compatible_accessories",
        "radiator_dimensions",
    }
)


def _text(family: str, key: str, label: str, *, is_internal: bool = False) -> TechnicalFieldSpec:
    return TechnicalFieldSpec(
        family=family,
        key=key,
        label=label,
        value_type="TEXTO",
        is_internal=is_internal,
    )


def _num(
    family: str,
    key: str,
    label: str,
    unit: str | None = None,
    *,
    integer_only: bool = False,
    positive_only: bool = False,
    power_metric_kind: PowerMetricKind | None = None,
) -> TechnicalFieldSpec:
    return TechnicalFieldSpec(
        family=family,
        key=key,
        label=label,
        value_type="NUMERO",
        unit=unit,
        integer_only=integer_only,
        positive_only=positive_only,
        power_metric_kind=power_metric_kind,
    )


def _bool(family: str, key: str, label: str) -> TechnicalFieldSpec:
    return TechnicalFieldSpec(family=family, key=key, label=label, value_type="BOOLEANO")


FAMILY_FIELDS: dict[str, tuple[TechnicalFieldSpec, ...]] = {
    "cpu": (
        _text("cpu", "socket", "Socket"),
        _text("cpu", "generacion", "Generación"),
        _num("cpu", "cores", "Núcleos", integer_only=True, positive_only=True),
        _num("cpu", "threads", "Hilos", integer_only=True, positive_only=True),
        _num("cpu", "base_mhz", "Frecuencia base", "MHz"),
        _num("cpu", "boost_mhz", "Frecuencia máxima", "MHz"),
        _num("cpu", "l3_mb", "Caché L3", "MB"),
        _num(
            "cpu",
            "tdp_w",
            "TDP declarado (no consumo máximo)",
            "W",
            power_metric_kind=PowerMetricKind.CPU_TDP_DECLARED,
        ),
        _num(
            "cpu",
            "base_w",
            "Potencia base publicada",
            "W",
            power_metric_kind=PowerMetricKind.CPU_BASE_POWER,
        ),
        _num(
            "cpu",
            "max_w",
            "Potencia máxima publicada",
            "W",
            power_metric_kind=PowerMetricKind.CPU_MAX_POWER,
        ),
        _text(
            "cpu", "power_notes", "Criterio de potencia: TDP / PBP / PPT / MTP", is_internal=True
        ),
        _bool("cpu", "igpu", "Gráficos integrados"),
        _text("cpu", "memory_type", "Tipo de RAM admitido"),
        _bool("cpu", "cooler_included", "Disipador incluido"),
        _text("cpu", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "board": (
        _text("board", "socket", "Socket"),
        _text("board", "chipset", "Chipset"),
        _text("board", "form_factor", "Formato"),
        _text("board", "memory_type", "Tipo de RAM"),
        _num("board", "memory_slots", "Ranuras de RAM", integer_only=True, positive_only=True),
        _num("board", "memory_max_gb", "RAM máxima", "GB"),
        _text("board", "power_connectors", "Conectores de alimentación"),
        _text("board", "pcie", "Ranuras PCIe y versiones"),
        _text("board", "storage_interfaces", "Interfaces M.2 / SATA"),
        _text("board", "m2_pcie_version", "Versión PCIe M.2"),
        _text("board", "revision", "Revisión de hardware"),
        _num(
            "board",
            "estimated_w",
            "Consumo estimado, no certificado",
            "W",
            power_metric_kind=PowerMetricKind.BOARD_ESTIMATED_POWER,
        ),
        _num("board", "m2_slots", "Ranuras M.2"),
        _num("board", "sata_ports", "Puertos SATA"),
        _bool("board", "wifi", "Wi-Fi integrado"),
        _bool("board", "bluetooth", "Bluetooth integrado"),
        _num("board", "ethernet_mbps", "Velocidad Ethernet", "Mbps"),
        _num("board", "memory_oc_mts", "Velocidad RAM máxima OC publicada", "MT/s"),
        _text("board", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "ram": (
        _text("ram", "memory_type", "Tipo DDR"),
        _text("ram", "form_factor", "Formato DIMM / SO-DIMM"),
        _num("ram", "capacity_gb", "Capacidad total del kit", "GB"),
        _num("ram", "modules", "Módulos por kit", integer_only=True, positive_only=True),
        _num("ram", "speed_mts", "Velocidad probada", "MT/s"),
        _num("ram", "spd_mts", "Velocidad SPD", "MT/s"),
        _num("ram", "cas", "Latencia CAS (CL)", integer_only=True, positive_only=True),
        _num("ram", "voltage_v", "Voltaje probado", "V"),
        _text("ram", "profiles", "Perfiles JEDEC / XMP / EXPO"),
        _num("ram", "height_mm", "Altura del módulo", "mm"),
        _num(
            "ram",
            "power_w",
            "Consumo publicado",
            "W",
            power_metric_kind=PowerMetricKind.COMPONENT_PUBLISHED_POWER,
        ),
        _text("ram", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "storage": (
        _text("storage", "drive_type", "SSD / HDD"),
        _num("storage", "capacity_gb", "Capacidad", "GB"),
        _text("storage", "interface", "Interfaz y versión SATA / PCIe"),
        _text("storage", "form_factor", "Formato: 2.5, 3.5, M.2 2280"),
        _text("storage", "m2_key", "Clave M.2"),
        _num("storage", "read_mbs", "Lectura secuencial publicada", "MB/s"),
        _num("storage", "write_mbs", "Escritura secuencial publicada", "MB/s"),
        _num(
            "storage",
            "power_w",
            "Consumo publicado",
            "W",
            power_metric_kind=PowerMetricKind.COMPONENT_PUBLISHED_POWER,
        ),
        _text("storage", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "gpu": (
        _text("gpu", "interface", "Interfaz PCIe"),
        _num("gpu", "vram_gb", "Memoria de video", "GB"),
        _text("gpu", "memory_type", "Tipo de VRAM"),
        _num("gpu", "length_mm", "Largo", "mm"),
        _num("gpu", "height_mm", "Alto", "mm"),
        _num("gpu", "thickness_mm", "Grosor", "mm"),
        _num("gpu", "slots", "Ranuras ocupadas"),
        _num(
            "gpu",
            "board_w",
            "Potencia de tarjeta publicada",
            "W",
            power_metric_kind=PowerMetricKind.GPU_BOARD_POWER,
        ),
        _text("gpu", "power_notes", "Criterio de potencia y condiciones", is_internal=True),
        _num(
            "gpu",
            "recommended_psu_w",
            "Fuente recomendada por fabricante",
            "W",
            power_metric_kind=PowerMetricKind.GPU_RECOMMENDED_PSU,
        ),
        _text("gpu", "power_connectors", "Conectores de alimentación"),
        _text("gpu", "video_outputs", "Salidas de video"),
        _text("gpu", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "psu": (
        _num(
            "psu",
            "continuous_w",
            "Potencia de salida continua (no consumo)",
            "W",
            power_metric_kind=PowerMetricKind.PSU_CONTINUOUS_OUTPUT,
        ),
        _text("psu", "form_factor", "Formato ATX / SFX"),
        _text("psu", "atx_version", "Versión ATX"),
        _text("psu", "efficiency", "Certificación de eficiencia"),
        _text("psu", "modularity", "Modularidad"),
        _text("psu", "connectors", "Tipos y cantidades de conectores"),
        _num("psu", "length_mm", "Largo", "mm"),
        _text("psu", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "case": (
        _text("case", "form_factor", "Factor de forma de la placa"),
        _num("case", "height_mm", "Altura", "mm"),
        _num("case", "length_mm", "Longitud", "mm"),
        _num("case", "width_mm", "Ancho", "mm"),
        _num("case", "psu_max_length_mm", "Profundidad máxima de fuente", "mm"),
        _num("case", "gpu_max_length_mm", "Longitud máxima de GPU", "mm"),
        _num("case", "cooler_max_height_mm", "Altura máxima del disipador", "mm"),
        _num("case", "max_fans", "Máximo ventiladores", integer_only=True, positive_only=True),
        _text("case", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "mouse": (
        _text("mouse", "edition", "Edición"),
        _text("mouse", "color", "Color"),
        _text("mouse", "sensor", "Tipo de sensor"),
        _num("mouse", "max_dpi", "Resolución máxima", "DPI"),
        _text("mouse", "wheel", "Rueda"),
        _bool("mouse", "silent_clicks", "Clics silenciosos"),
        _text("mouse", "connections", "Conexiones"),
        _text("mouse", "variant_notes", "Variante y contenido de caja"),
        _num("mouse", "weight_g", "Peso publicado", "g"),
        _num("mouse", "buttons", "Botones declarados", integer_only=True),
        _bool("mouse", "programmable_buttons", "Botones programables"),
        _num("mouse", "polling_hz", "Tasa de sondeo máxima", "Hz"),
        _num("mouse", "battery_hours", "Autonomía publicada", "h"),
        _text("mouse", "grip", "Forma y agarre indicado"),
        _text("mouse", "systems", "Sistemas admitidos"),
        _text("mouse", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "keyboard": (
        _text("keyboard", "color", "Color"),
        _text("keyboard", "layout", "Distribución regional"),
        _text("keyboard", "connections", "Conexiones"),
        _bool("keyboard", "wireless", "Inalámbrico"),
        _bool("keyboard", "backlight", "Retroiluminación"),
        _num(
            "keyboard", "devices", "Dispositivos enlazados", integer_only=True, positive_only=True
        ),
        _text("keyboard", "systems", "Sistemas indicados"),
        _text("keyboard", "variant_notes", "Variante y limitaciones"),
        _text("keyboard", "switch_type", "Tipo y modelo de switches"),
        _text("keyboard", "switch_feel", "Mecanismo y sensación del switch"),
        _text("keyboard", "form_factor", "Formato"),
        _bool("keyboard", "hot_swap", "Switches intercambiables (hot-swap)"),
        _bool("keyboard", "programmable_keys", "Teclas programables"),
        _num("keyboard", "polling_hz", "Tasa de sondeo máxima", "Hz"),
        _num("keyboard", "weight_g", "Peso publicado", "g"),
        _num("keyboard", "battery_hours", "Autonomía publicada", "h"),
        _text("keyboard", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "headset": (
        _text("headset", "design", "Diseño acústico"),
        _text("headset", "fit", "Formato y colocación"),
        _text("headset", "driver_type", "Tipo de transductor"),
        _num("headset", "driver_mm", "Diámetro del transductor", "mm"),
        _num("headset", "frequency_min_hz", "Frecuencia mínima publicada", "Hz"),
        _num("headset", "frequency_max_hz", "Frecuencia máxima publicada", "Hz"),
        _num("headset", "impedance_ohm", "Impedancia", "Ω"),
        _text("headset", "sensitivity", "Sensibilidad"),
        _text("headset", "connections", "Conexiones"),
        _bool("headset", "wireless", "Inalámbrico"),
        _bool("headset", "microphone", "Micrófono integrado"),
        _text("headset", "microphone_type", "Tipo de micrófono"),
        _bool("headset", "anc", "Cancelación activa de ruido (ANC)"),
        _text("headset", "audio_formats", "Formatos de audio declarados"),
        _num("headset", "battery_hours", "Autonomía publicada", "h"),
        _num("headset", "cable_length_m", "Longitud del cable", "m"),
        _num("headset", "weight_g", "Peso publicado", "g"),
        _text("headset", "platforms", "Plataformas indicadas"),
        _text("headset", "variant_notes", "Variante y accesorios incluidos"),
        _text("headset", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "microphone": (
        _text("microphone", "microphone_type", "Tipo: dinámico, condensador u otro"),
        _text("microphone", "polar_pattern", "Patrones polares disponibles"),
        _text("microphone", "connections", "Conexiones USB / XLR"),
        _num("microphone", "frequency_min_hz", "Frecuencia mínima publicada", "Hz"),
        _num("microphone", "frequency_max_hz", "Frecuencia máxima publicada", "Hz"),
        _text("microphone", "sensitivity", "Sensibilidad"),
        _num("microphone", "impedance_ohm", "Impedancia de salida", "Ω"),
        _num("microphone", "max_spl_db", "Presión sonora máxima publicada", "dB SPL"),
        _num("microphone", "sample_rate_khz", "Frecuencia de muestreo máxima", "kHz"),
        _num("microphone", "bit_depth", "Profundidad de bits", "bits", integer_only=True),
        _bool("microphone", "phantom_power", "Requiere alimentación phantom"),
        _text("microphone", "power_requirements", "Alimentación y voltajes admitidos"),
        _bool("microphone", "headphone_output", "Salida para auriculares"),
        _bool("microphone", "mute", "Control de silencio"),
        _text("microphone", "mount", "Montaje y rosca"),
        _num("microphone", "weight_g", "Peso publicado", "g"),
        _text("microphone", "variant_notes", "Interfaz requerida y accesorios incluidos"),
        _text("microphone", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
    "cooler": (
        _text("cooler", "cooling_type", "Tipo: aire, líquida AIO, ventilador"),
        _text("cooler", "sockets", "Sockets admitidos por fabricante"),
        _num("cooler", "height_mm", "Altura del disipador", "mm"),
        _num("cooler", "width_mm", "Ancho", "mm"),
        _num("cooler", "length_mm", "Largo", "mm"),
        _num("cooler", "radiator_mm", "Formato nominal del radiador", "mm"),
        _text("cooler", "radiator_dimensions", "Dimensiones completas del radiador"),
        _num("cooler", "fan_count", "Ventiladores incluidos", integer_only=True),
        _num("cooler", "fan_size_mm", "Diámetro nominal del ventilador", "mm"),
        _num("cooler", "rpm_min", "Velocidad mínima publicada", "RPM"),
        _num("cooler", "rpm_max", "Velocidad máxima publicada", "RPM"),
        _num("cooler", "noise_db", "Ruido publicado", "dBA"),
        _text("cooler", "connections", "Conectores y control PWM / iluminación"),
        _num(
            "cooler",
            "tdp_w",
            "Capacidad térmica declarada (no consumo)",
            "W",
            power_metric_kind=PowerMetricKind.COOLER_THERMAL_CAPACITY,
        ),
        _num(
            "cooler",
            "power_w",
            "Consumo publicado del sistema",
            "W",
            power_metric_kind=PowerMetricKind.COMPONENT_PUBLISHED_POWER,
        ),
        _text("cooler", "variant_notes", "Anclajes, adaptadores y pasta incluidos"),
        _text("cooler", "internal_notes", "Notas internas de revisión", is_internal=True),
    ),
}

CATALOG_TECH_BY_CODE: dict[str, TechnicalFieldSpec] = {
    spec.catalog_tech_code: spec for fields in FAMILY_FIELDS.values() for spec in fields
}

# Exact legacy EAV code equivalences from LegacyProductTechnicalReader.java
LEGACY_ATTRIBUTE_MAPPINGS: dict[str, LegacyAttributeMapping] = {
    "socket_cpu": LegacyAttributeMapping("socket_cpu", "cpu", "socket", None, None),
    "nucleos_cpu": LegacyAttributeMapping("nucleos_cpu", "cpu", "cores", None, None),
    "hilos_cpu": LegacyAttributeMapping("hilos_cpu", "cpu", "threads", None, None),
    "frecuencia_base_mhz": LegacyAttributeMapping(
        "frecuencia_base_mhz", "cpu", "base_mhz", "MHz", "MHz"
    ),
    "frecuencia_maxima_mhz": LegacyAttributeMapping(
        "frecuencia_maxima_mhz", "cpu", "boost_mhz", "MHz", "MHz"
    ),
    "cache_l3_kb": LegacyAttributeMapping(
        "cache_l3_kb",
        "cpu",
        "l3_mb",
        "KB",
        "MB",
        scale_divisor=Decimal("1024"),
        note="Convertido de KB a MB dividiendo exactamente por 1024.",
    ),
    "potencia_base_w": LegacyAttributeMapping(
        "potencia_base_w",
        "cpu",
        "base_w",
        "W",
        "W",
        note=(
            "Valor anterior potencia_base_w: revisar si corresponde a TDP o PBP; "
            "no reclasificar automáticamente como PPT o MTP ni como consumo máximo."
        ),
    ),
    "graficos_integrados_cpu": LegacyAttributeMapping(
        "graficos_integrados_cpu", "cpu", "igpu", None, None
    ),
    "socket_placa": LegacyAttributeMapping("socket_placa", "board", "socket", None, None),
    "chipset_placa": LegacyAttributeMapping("chipset_placa", "board", "chipset", None, None),
    "formato_placa": LegacyAttributeMapping("formato_placa", "board", "form_factor", None, None),
    "tipo_ram_placa": LegacyAttributeMapping("tipo_ram_placa", "board", "memory_type", None, None),
    "ranuras_ram_placa": LegacyAttributeMapping(
        "ranuras_ram_placa", "board", "memory_slots", None, None
    ),
    "capacidad_ram_max_placa_gb": LegacyAttributeMapping(
        "capacidad_ram_max_placa_gb", "board", "memory_max_gb", "GB", "GB"
    ),
    "ranura_pcie_principal": LegacyAttributeMapping(
        "ranura_pcie_principal", "board", "pcie", None, None
    ),
    "ranuras_m2_totales": LegacyAttributeMapping(
        "ranuras_m2_totales", "board", "m2_slots", None, None
    ),
    "puertos_sata_totales": LegacyAttributeMapping(
        "puertos_sata_totales", "board", "sata_ports", None, None
    ),
    "wifi_integrado_placa": LegacyAttributeMapping(
        "wifi_integrado_placa", "board", "wifi", None, None
    ),
    "bluetooth_integrado_placa": LegacyAttributeMapping(
        "bluetooth_integrado_placa", "board", "bluetooth", None, None
    ),
    "velocidad_ethernet_mbps": LegacyAttributeMapping(
        "velocidad_ethernet_mbps", "board", "ethernet_mbps", "Mbps", "Mbps"
    ),
    "velocidad_ram_max_placa_mt_s": LegacyAttributeMapping(
        "velocidad_ram_max_placa_mt_s", "board", "memory_oc_mts", "MT/s", "MT/s"
    ),
}


def is_internal_attribute_code(code: str | None) -> bool:
    """Return True if an attribute code holds internal review notes or private metadata."""
    if not code:
        return False
    upper = code.upper()
    if upper in CATALOG_TECH_METADATA_CODES:
        return True
    if upper.startswith(CATALOG_TECH_PREFIX) and (
        upper.endswith("_INTERNAL_NOTES") or upper.endswith("_POWER_NOTES")
    ):
        return True
    spec = CATALOG_TECH_BY_CODE.get(upper)
    return bool(spec and spec.is_internal)


def is_private_attribute_code(code: str | None) -> bool:
    """Return True if an attribute code must be excluded from ALL public catalog DTOs.

    Excludes private metadata (CATALOG_TECH_TYPE/STATUS/SOURCE), internal notes,
    power notes, and variant notes across both facets and product technical sheets.
    """
    if not code:
        return False
    upper = code.strip().upper()
    if is_internal_attribute_code(upper):
        return True
    return upper.startswith(CATALOG_TECH_PREFIX) and upper.endswith("_VARIANT_NOTES")


def is_public_filter_code(code: str | None) -> bool:
    """Return True only when an attribute code is allowed as a public catalog filter."""
    if not code:
        return False
    upper = code.upper()
    if upper in CATALOG_TECH_METADATA_CODES or is_private_attribute_code(upper):
        return False
    spec = CATALOG_TECH_BY_CODE.get(upper)
    if spec is None:
        return False
    return spec.key not in _NON_PUBLIC_FILTER_KEYS


def lookup_field_spec(family: str, field_key: str) -> TechnicalFieldSpec | None:
    """Find a canonical TechnicalFieldSpec by family and field key."""
    for spec in FAMILY_FIELDS.get(family, ()):
        if spec.key == field_key:
            return spec
    return None
