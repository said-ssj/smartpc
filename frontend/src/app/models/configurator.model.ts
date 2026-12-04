import type { ComponentRole } from './catalog.model';

export type VerificationStatus = 'VERIFICADA' | 'CONDICIONAL' | 'POR_VERIFICAR' | 'INCOMPATIBLE';

export type LogicalConclusion =
  'COMPATIBLE' | 'CONFLICTO' | 'CONDICIONAL' | 'INDETERMINADO' | 'NO_EVALUABLE';

export type EvidenceQuality =
  'COMERCIAL_POR_VERIFICAR' | 'MATRIZ_GENERICA_CHIPSET' | 'CERTIFICADA' | 'INSUFICIENTE';

export interface ConfiguratorItemRequest {
  readonly product_id: string;
  readonly role: ComponentRole;
  readonly quantity: number;
}

export interface ConfiguratorEvaluateRequest {
  readonly items: readonly ConfiguratorItemRequest[];
  readonly budget_pen?: string | null;
}

export interface RamKitMetadata {
  readonly modules_per_kit: number | null;
  readonly kit_capacity_gb: string | null;
  readonly total_modules: number | null;
  readonly total_capacity_gb: string | null;
  readonly limitation_note: string | null;
}

export interface ConfiguratorSelectedItem {
  readonly product_id: string;
  readonly role: ComponentRole;
  readonly quantity: number;
  readonly sku: string;
  readonly nombre: string;
  readonly slug: string;
  readonly marca_nombre: string | null;
  readonly imagen_principal_url: string | null;
  readonly imagen_origen_url: string | null;
  readonly unit_price_pen: string;
  readonly subtotal_pen: string;
  readonly moneda_referencia: string;
  readonly review_status: VerificationStatus;
  readonly ram_kit_metadata: RamKitMetadata | null;
}

export interface ConfiguratorPricingSummary {
  readonly currency: 'PEN';
  readonly subtotal_pen: string;
  readonly total_pen: string;
  readonly total_units: number;
  readonly budget_pen: string | null;
  readonly within_budget: boolean | null;
  readonly budget_delta_pen: string | null;
  readonly budget_excess_pen: string | null;
}

export interface ConfiguratorRuleEvaluation {
  readonly rule_code: string;
  readonly status: VerificationStatus;
  readonly logical_conclusion: LogicalConclusion;
  readonly evidence_quality: EvidenceQuality;
  readonly component_ids: readonly string[];
  readonly roles: readonly string[];
  readonly explanation: string;
  readonly conditions: readonly string[];
  readonly missing_data: readonly string[];
}

export interface ConfiguratorEvaluateResponse {
  readonly power_summary?: {
    readonly known_load_w: string;
    readonly total_load_w: string | null;
    readonly psu_continuous_w: string | null;
    readonly missing_components: readonly string[];
    readonly missing_roles: readonly ComponentRole[];
  } | null;
  readonly overall_status: VerificationStatus;
  readonly is_complete: boolean;
  readonly completeness_note: string;
  readonly evaluation_scope: string;
  readonly engine_mode: string;
  readonly present_roles: readonly ComponentRole[];
  readonly missing_roles: readonly ComponentRole[];
  readonly omitted_rules: readonly string[];
  readonly selected_items: readonly ConfiguratorSelectedItem[];
  readonly pricing: ConfiguratorPricingSummary;
  readonly rules: readonly ConfiguratorRuleEvaluation[];
  readonly conditions: readonly string[];
  readonly missing_data: readonly string[];
  readonly limitations: readonly string[];
}

export interface ApiErrorEnvelope {
  readonly error?: {
    readonly code?: string;
    readonly message?: string;
  };
}
