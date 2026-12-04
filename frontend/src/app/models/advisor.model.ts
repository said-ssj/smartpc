import type { ComponentRole } from './catalog.model';
import type {
  ConfiguratorEvaluateResponse,
  ConfiguratorItemRequest,
} from './configurator.model';

export type RecommendationOutcome =
  | 'PROPUESTAS_ENCONTRADAS'
  | 'PROPUESTAS_PARCIALES_POR_LIMITE'
  | 'SIN_PROPUESTAS_EN_DOMINIO_EVALUADO'
  | 'SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA'
  | 'CATALOGO_INSUFICIENTE';

export type AllocationRuleStatus =
  | 'DENTRO_DE_RANGO'
  | 'POR_DEBAJO_DEL_MINIMO'
  | 'POR_ENCIMA_DEL_MAXIMO'
  | 'SIN_REGLA_CONFIGURADA'
  | 'ROL_OPCIONAL_OMITIDO';

export type RecommendationStopReason =
  | 'EXHAUSTED'
  | 'MAX_NODES_REACHED'
  | 'TIME_LIMIT_REACHED'
  | 'INSUFFICIENT_CATALOG';

export type SampleStatsStatus =
  | 'OK'
  | 'MUESTRA_VACIA'
  | 'MUESTRA_SINGULAR'
  | 'MUESTRA_CONSTANTE';

export interface AdvisorFamily {
  readonly id: string;
  readonly codigo: string;
  readonly nombre: string;
  readonly descripcion: string | null;
  readonly icono: string | null;
  readonly posicion: number;
}

export interface AdvisorBudgetRule {
  readonly id: string;
  readonly tipo_componente_codigo: string;
  readonly rol_configurador: ComponentRole | null;
  readonly porcentaje_min: string | null;
  readonly porcentaje_max: string | null;
  readonly obligatorio: boolean;
  readonly prioridad: number | null;
}

export interface AdvisorProfile {
  readonly id: string;
  readonly codigo: string;
  readonly nombre: string;
  readonly descripcion: string | null;
  readonly familia: AdvisorFamily | null;
  readonly prioridad_cpu: number;
  readonly prioridad_gpu: number;
  readonly ram_minima_gb: number;
  readonly requiere_gpu_dedicada: boolean;
  readonly presupuesto_sugerido_min: string | null;
  readonly presupuesto_sugerido_max: string | null;
  readonly reglas_presupuesto: readonly AdvisorBudgetRule[];
  readonly missing_budget_rule_roles: readonly ComponentRole[];
  readonly rules_scope_note: string;
}

export interface AdvisorProfilesResponse {
  readonly total: number;
  readonly families: readonly AdvisorFamily[];
  readonly profiles: readonly AdvisorProfile[];
}

export interface AdvisorRecommendRequest {
  readonly profile_id: string;
  readonly budget_pen: string;
  readonly max_alternatives: number;
}

export interface ProfileCompliance {
  readonly ram_minima_gb_required: number;
  readonly ram_total_gb_known: string | null;
  readonly ram_compliant: boolean;
  readonly gpu_required: boolean;
  readonly gpu_included: boolean;
  readonly video_output_satisfied: boolean;
  readonly storage_included: boolean;
  readonly all_mandatory_roles_present: boolean;
  readonly cooler_included_on_cpu: boolean | null;
  readonly cooler_cost_note: string | null;
}

export interface RoleBudgetAllocation {
  readonly role: ComponentRole;
  readonly included: boolean;
  readonly subtotal_pen: string;
  readonly share_of_total_pct: string;
  readonly share_of_budget_pct: string;
  readonly rule_min_pct: string | null;
  readonly rule_max_pct: string | null;
  readonly rule_obligatorio: boolean | null;
  readonly rule_prioridad: number | null;
  readonly allocation_status: AllocationRuleStatus;
  readonly deviation_pct: string | null;
  readonly note: string;
}

export interface SearchCoverage {
  readonly engine_mode: string;
  readonly original_candidates_by_role: Readonly<Record<string, number>>;
  readonly considered_candidates_by_role: Readonly<Record<string, number>>;
  readonly candidates_truncated: boolean;
  readonly nodes_explored: number;
  readonly max_nodes: number;
  readonly valid_combinations_found: number;
  readonly search_truncated: boolean;
  readonly stop_reason: RecommendationStopReason;
  readonly elapsed_ms: number;
  readonly timeout_seconds: number;
  readonly search_scope_note: string;
}

export interface SampleDescriptiveStats {
  readonly population_scope: string;
  readonly unit: string;
  readonly status: SampleStatsStatus;
  readonly total_count: number;
  readonly valid_count: number;
  readonly missing_count: number;
  readonly minimum: number | null;
  readonly maximum: number | null;
  readonly mean: number | null;
  readonly median: number | null;
  readonly std_dev: number | null;
  readonly p25: number | null;
  readonly p75: number | null;
  readonly note: string;
}

export interface RolePriceStats {
  readonly role: ComponentRole;
  readonly stats: SampleDescriptiveStats;
}

export interface AdvisorAnalytics {
  readonly catalog_price_stats_by_role: readonly RolePriceStats[];
  readonly proposals_price_stats: SampleDescriptiveStats;
  readonly limitations: readonly string[];
}

export interface AdvisorProposal {
  readonly rank: number;
  readonly proposal_label: string;
  readonly selection_items: readonly ConfiguratorItemRequest[];
  readonly evaluation: ConfiguratorEvaluateResponse;
  readonly profile_compliance: ProfileCompliance;
  readonly budget_allocations: readonly RoleBudgetAllocation[];
  readonly selection_reasons: readonly string[];
}

export interface AdvisorRecommendResponse {
  readonly outcome: RecommendationOutcome;
  readonly outcome_message: string;
  readonly profile: AdvisorProfile;
  readonly budget_pen: string;
  readonly currency: 'PEN';
  readonly ranking_criteria: readonly string[];
  readonly coverage: SearchCoverage;
  readonly proposals: readonly AdvisorProposal[];
  readonly analytics: AdvisorAnalytics;
}
