"""Unit tests for pure functional role classification, technical dictionary, and provenance."""

from decimal import Decimal

import pytest

from app.functional.component_roles import ComponentRole, classify_category
from app.functional.provenance import (
    DataOrigin,
    ImageUrlOrigin,
    VerificationStatus,
    classify_image_url,
    combine_verification_statuses,
    extract_single_eav_value,
    normalize_eav_row,
    resolve_commercial_review_status,
)
from app.functional.technical_dictionary import (
    PowerMetricKind,
    is_internal_attribute_code,
    is_public_filter_code,
)


def test_component_roles_map_pc_parts_and_preserve_peripherals_without_role() -> None:
    expected_pc = {
        "procesadores": (ComponentRole.CPU, "cpu"),
        "placas-madre": (ComponentRole.PLACA, "board"),
        "memorias-ram": (ComponentRole.RAM, "ram"),
        "almacenamiento": (ComponentRole.ALMACENAMIENTO, "storage"),
        "tarjetas-graficas": (ComponentRole.GPU, "gpu"),
        "fuentes-de-poder": (ComponentRole.FUENTE, "psu"),
        "gabinetes": (ComponentRole.GABINETE, "case"),
    }
    for slug, (role, family) in expected_pc.items():
        classified = classify_category(slug)
        assert classified.role == role
        assert classified.is_pc_component is True
        assert classified.technical_family == family

    for peripheral_slug in ("teclados", "microfonos", "mouse", "audifonos", "monitores"):
        classified = classify_category(peripheral_slug)
        assert classified.role is None
        assert classified.is_pc_component is False


def test_legacy_cache_l3_kb_converts_to_l3_mb_with_exact_decimal() -> None:
    normalized = normalize_eav_row(
        attribute_code="cache_l3_kb",
        attribute_unit="KB",
        valor_numero=Decimal("32768"),
    )
    assert normalized.family == "cpu"
    assert normalized.field_key == "l3_mb"
    assert normalized.original_value == Decimal("32768")
    assert normalized.original_unit == "KB"
    assert normalized.normalized_value == Decimal("32")
    assert normalized.normalized_unit == "MB"
    assert normalized.data_origin == DataOrigin.EAV_LEGACY
    assert normalized.review_status == VerificationStatus.POR_VERIFICAR


def test_power_metrics_remain_semantically_separated() -> None:
    psu = normalize_eav_row(
        attribute_code="CATALOG_TECH_PSU_CONTINUOUS_W",
        attribute_unit="W",
        valor_numero=Decimal("750"),
    )
    cpu_tdp = normalize_eav_row(
        attribute_code="CATALOG_TECH_CPU_TDP_W",
        attribute_unit="W",
        valor_numero=Decimal("65"),
    )
    cpu_base = normalize_eav_row(
        attribute_code="CATALOG_TECH_CPU_BASE_W",
        attribute_unit="W",
        valor_numero=Decimal("65"),
    )
    cpu_max = normalize_eav_row(
        attribute_code="CATALOG_TECH_CPU_MAX_W",
        attribute_unit="W",
        valor_numero=Decimal("88"),
    )
    gpu_board = normalize_eav_row(
        attribute_code="CATALOG_TECH_GPU_BOARD_W",
        attribute_unit="W",
        valor_numero=Decimal("200"),
    )
    gpu_rec = normalize_eav_row(
        attribute_code="CATALOG_TECH_GPU_RECOMMENDED_PSU_W",
        attribute_unit="W",
        valor_numero=Decimal("650"),
    )

    kinds = {
        psu.power_metric_kind,
        cpu_tdp.power_metric_kind,
        cpu_base.power_metric_kind,
        cpu_max.power_metric_kind,
        gpu_board.power_metric_kind,
        gpu_rec.power_metric_kind,
    }
    assert len(kinds) == 6
    assert psu.power_metric_kind == PowerMetricKind.PSU_CONTINUOUS_OUTPUT
    assert cpu_tdp.power_metric_kind == PowerMetricKind.CPU_TDP_DECLARED
    assert cpu_max.power_metric_kind == PowerMetricKind.CPU_MAX_POWER


def test_commercial_catalog_sheet_never_elevates_to_verificada() -> None:
    status_without_evidence = resolve_commercial_review_status(
        "Pendiente de revisión; no certifica compatibilidad",
        has_certified_evidence=False,
    )
    assert status_without_evidence == VerificationStatus.POR_VERIFICAR

    # Even if commercial text claims verified, without certified evidence it remains POR_VERIFICAR.
    status_fake_text = resolve_commercial_review_status("VERIFICADA", has_certified_evidence=False)
    assert status_fake_text == VerificationStatus.POR_VERIFICAR

    eav_attr = normalize_eav_row(
        attribute_code="CATALOG_TECH_CPU_SOCKET",
        attribute_unit=None,
        valor_texto="AM5",
        raw_commercial_status="Pendiente de revisión; no certifica compatibilidad",
    )
    assert eav_attr.data_origin == DataOrigin.CATALOGO_COMERCIAL_EAV
    assert eav_attr.review_status == VerificationStatus.POR_VERIFICAR


def test_internal_notes_and_metadata_are_excluded_from_public_filters() -> None:
    assert is_internal_attribute_code("CATALOG_TECH_MOUSE_INTERNAL_NOTES") is True
    assert is_public_filter_code("CATALOG_TECH_MOUSE_INTERNAL_NOTES") is False
    assert is_internal_attribute_code("CATALOG_TECH_CPU_POWER_NOTES") is True
    assert is_public_filter_code("CATALOG_TECH_CPU_POWER_NOTES") is False
    assert is_public_filter_code("CATALOG_TECH_STATUS") is False
    assert is_public_filter_code("CATALOG_TECH_SOURCE") is False
    assert is_public_filter_code("CATALOG_TECH_CPU_SOCKET") is True


def test_combine_verification_statuses_propagates_por_verificar() -> None:
    # Regression guard for RYA Java PcBuilderServiceImpl.combinarResultados defect
    assert (
        combine_verification_statuses(
            [VerificationStatus.VERIFICADA, VerificationStatus.POR_VERIFICAR]
        )
        == VerificationStatus.POR_VERIFICAR
    )
    assert (
        combine_verification_statuses(
            [VerificationStatus.CONDICIONAL, VerificationStatus.POR_VERIFICAR]
        )
        == VerificationStatus.POR_VERIFICAR
    )
    assert (
        combine_verification_statuses(
            [
                VerificationStatus.VERIFICADA,
                VerificationStatus.POR_VERIFICAR,
                VerificationStatus.INCOMPATIBLE,
            ]
        )
        == VerificationStatus.INCOMPATIBLE
    )
    assert combine_verification_statuses([]) == VerificationStatus.POR_VERIFICAR


def test_extract_single_eav_value_enforces_exact_one_typed_value() -> None:
    assert extract_single_eav_value(
        valor_texto=None, valor_numero=Decimal("3200.50"), valor_booleano=None
    ) == (Decimal("3200.50"), "NUMERO")

    with pytest.raises(ValueError, match="exactly 1"):
        extract_single_eav_value(valor_texto=None, valor_numero=None, valor_booleano=None)

    with pytest.raises(ValueError, match="exactly 1"):
        extract_single_eav_value(valor_texto="AM5", valor_numero=Decimal("1"), valor_booleano=None)


def test_image_url_classification_detects_origins() -> None:
    assert (
        classify_image_url(
            "https://rasudbiaxwyoojxxdutz.supabase.co/storage/v1/object/public/productos/a.webp"
        )
        == ImageUrlOrigin.SUPABASE_ORIGEN_RYA
    )
    assert (
        classify_image_url("https://images.unsplash.com/photo-1234")
        == ImageUrlOrigin.UNSPLASH_REQUIERE_REVISION
    )
    assert (
        classify_image_url("https://encrypted-tbn0.gstatic.com/images?q=tbn:abc")
        == ImageUrlOrigin.GOOGLE_THUMBNAIL_REQUIERE_REVISION
    )
    assert (
        classify_image_url("https://cdn.example.com/img.png")
        == ImageUrlOrigin.EXTERNA_REQUIERE_REVISION
    )
