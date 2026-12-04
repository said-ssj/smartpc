"""Pure functional classification of SmartPC component roles and catalog categories.

ComponentRole is SmartPC's own canonical vocabulary for the PC configurator.
It does NOT represent rows imported from rya.tipos_componente (which is empty in RYA-Tech).
Peripherals remain in the catalog with role=None and is_pc_component=False.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum


class ComponentRole(StrEnum):
    """Canonical PC builder roles supported by SmartPC's initial catalog lot."""

    CPU = "CPU"
    PLACA = "PLACA"
    RAM = "RAM"
    ALMACENAMIENTO = "ALMACENAMIENTO"
    GPU = "GPU"
    FUENTE = "FUENTE"
    GABINETE = "GABINETE"


@dataclass(frozen=True, slots=True)
class CategoryClassification:
    """Immutable mapping from a catalog category to SmartPC's domain taxonomy."""

    normalized_slug: str
    role: ComponentRole | None
    is_pc_component: bool
    technical_family: str | None


_SLUG_TO_ROLE: dict[str, ComponentRole] = {
    "procesadores": ComponentRole.CPU,
    "procesador": ComponentRole.CPU,
    "cpu": ComponentRole.CPU,
    "placas-madre": ComponentRole.PLACA,
    "placa-madre": ComponentRole.PLACA,
    "placas-base": ComponentRole.PLACA,
    "motherboards": ComponentRole.PLACA,
    "memorias-ram": ComponentRole.RAM,
    "memoria-ram": ComponentRole.RAM,
    "ram": ComponentRole.RAM,
    "almacenamiento": ComponentRole.ALMACENAMIENTO,
    "ssd": ComponentRole.ALMACENAMIENTO,
    "hdd": ComponentRole.ALMACENAMIENTO,
    "tarjetas-graficas": ComponentRole.GPU,
    "tarjeta-grafica": ComponentRole.GPU,
    "gpu": ComponentRole.GPU,
    "fuentes-de-poder": ComponentRole.FUENTE,
    "fuente-de-poder": ComponentRole.FUENTE,
    "fuentes-de-alimentacion": ComponentRole.FUENTE,
    "psu": ComponentRole.FUENTE,
    "gabinetes": ComponentRole.GABINETE,
    "gabinete": ComponentRole.GABINETE,
    "cases": ComponentRole.GABINETE,
    "case": ComponentRole.GABINETE,
}

_SLUG_TO_FAMILY: dict[str, str] = {
    "procesadores": "cpu",
    "procesador": "cpu",
    "cpu": "cpu",
    "placas-madre": "board",
    "placa-madre": "board",
    "placas-base": "board",
    "motherboards": "board",
    "memorias-ram": "ram",
    "memoria-ram": "ram",
    "ram": "ram",
    "almacenamiento": "storage",
    "ssd": "storage",
    "hdd": "storage",
    "tarjetas-graficas": "gpu",
    "tarjeta-grafica": "gpu",
    "gpu": "gpu",
    "fuentes-de-poder": "psu",
    "fuente-de-poder": "psu",
    "fuentes-de-alimentacion": "psu",
    "psu": "psu",
    "gabinetes": "case",
    "gabinete": "case",
    "cases": "case",
    "case": "case",
    "teclados": "keyboard",
    "teclado": "keyboard",
    "mouse": "mouse",
    "ratones": "mouse",
    "audifonos": "headset",
    "auriculares": "headset",
    "microfonos": "microphone",
    "microfono": "microphone",
    "camaras-web": "webcam",
    "camara-web": "webcam",
    "mousepads": "mousepad",
    "alfombrillas": "mousepad",
    "monitores": "monitor",
    "monitor": "monitor",
}


def normalize_slug_token(raw: str | None) -> str:
    """Return an ASCII lowercase hyphen-normalized slug token."""
    if not raw:
        return ""
    decomposed = unicodedata.normalize("NFD", raw.strip())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    lowered = stripped.lower()
    collapsed = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    return collapsed


def classify_category(slug: str | None, name: str | None = None) -> CategoryClassification:
    """Classify a category slug/name into a SmartPC component role and technical family.

    Peripherals are explicitly preserved in the catalog with role=None and is_pc_component=False.
    """
    norm_slug = normalize_slug_token(slug) or normalize_slug_token(name)
    norm_name = normalize_slug_token(name)

    role = _SLUG_TO_ROLE.get(norm_slug) or _SLUG_TO_ROLE.get(norm_name)
    family = _SLUG_TO_FAMILY.get(norm_slug) or _SLUG_TO_FAMILY.get(norm_name)

    return CategoryClassification(
        normalized_slug=norm_slug,
        role=role,
        is_pc_component=role is not None,
        technical_family=family,
    )
