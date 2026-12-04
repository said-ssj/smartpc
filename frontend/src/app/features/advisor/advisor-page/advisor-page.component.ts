import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import type {
  AdvisorProfile,
  AdvisorProposal,
  AdvisorRecommendRequest,
  AdvisorRecommendResponse,
  AllocationRuleStatus,
  RecommendationOutcome,
  SampleStatsStatus,
} from '../../../models/advisor.model';
import type { ComponentRole } from '../../../models/catalog.model';
import type {
  ApiErrorEnvelope,
  ConfiguratorSelectedItem,
  VerificationStatus,
} from '../../../models/configurator.model';
import { AdvisorApiService } from '../../../services/advisor-api.service';
import { ConfiguratorDraftTransferService } from '../../../services/configurator-draft-transfer.service';
import {
  BadgeTone,
  StatusBadgeComponent,
} from '../../../shared/components/status-badge/status-badge.component';

const BUDGET_REGEX = /^\d+(?:\.\d{1,2})?$/;

const ALL_COMPARE_ROLES: readonly ComponentRole[] = [
  'CPU',
  'PLACA',
  'RAM',
  'ALMACENAMIENTO',
  'GPU',
  'FUENTE',
  'GABINETE',
];

@Component({
  selector: 'app-advisor-page',
  imports: [ReactiveFormsModule, RouterLink, StatusBadgeComponent],
  templateUrl: './advisor-page.component.html',
  styleUrl: './advisor-page.component.scss',
})
export class AdvisorPageComponent implements OnInit, OnDestroy {
  private readonly advisorApi = inject(AdvisorApiService);
  private readonly transferService = inject(ConfiguratorDraftTransferService);
  private readonly router = inject(Router);

  private profilesSub: Subscription | null = null;
  private recommendSub: Subscription | null = null;
  private latestRecommendSeq = 0;
  private lastSubmittedSignature: string | null = null;

  readonly compareRoles = ALL_COMPARE_ROLES;

  // Profile loading state (exclusively from GET /api/v1/advisor/profiles)
  readonly profiles = signal<readonly AdvisorProfile[]>([]);
  readonly profilesLoading = signal<boolean>(true);
  readonly profilesError = signal<{ readonly code: string; readonly message: string } | null>(null);

  // Reactive Form controls
  readonly profileControl = new FormControl<string>('', { nonNullable: true });
  readonly selectedProfileId = signal<string>('');
  readonly budgetControl = new FormControl<string>('', { nonNullable: true });
  readonly maxAlternativesControl = new FormControl<number>(3, { nonNullable: true });
  readonly formError = signal<string | null>(null);

  // Recommendation result state
  readonly result = signal<AdvisorRecommendResponse | null>(null);
  readonly recommending = signal<boolean>(false);
  readonly resultStale = signal<boolean>(false);
  readonly recommendError = signal<{ readonly code: string; readonly message: string } | null>(
    null,
  );
  readonly brokenImageIds = signal<ReadonlySet<string>>(new Set());

  readonly selectedProfile = computed<AdvisorProfile | null>(() => {
    const id = this.selectedProfileId();
    return this.profiles().find((p) => p.id === id) ?? null;
  });

  readonly canCompare = computed(() => (this.result()?.proposals.length ?? 0) >= 2);

  proposalTitle(proposal: AdvisorProposal): string {
    const proposals = this.result()?.proposals ?? [];
    const prices = proposals.map((p) => Number(p.evaluation.pricing.total_pen));
    if (proposals.length < 2 || new Set(prices).size < 2) return `Alternativa ${proposal.rank}`;
    const index = proposals.indexOf(proposal);
    return index === 0
      ? 'Económica'
      : index === proposals.length - 1
        ? 'Mayor inversión'
        : 'Equilibrada';
  }

  resultMessage(result: AdvisorRecommendResponse): string {
    if (result.proposals.length)
      return 'Revisa los componentes, el total y las condiciones antes de elegir. Un precio mayor no garantiza un mayor rendimiento.';
    return result.coverage.search_truncated || result.coverage.candidates_truncated
      ? 'No encontramos propuestas en esta búsqueda. Puedes reintentar o cambiar el presupuesto; aún pueden existir otras opciones.'
      : 'No encontramos una PC para este perfil y presupuesto con las piezas disponibles. Prueba otro presupuesto o explora el configurador.';
  }

  ngOnInit(): void {
    this.loadProfiles();
  }

  ngOnDestroy(): void {
    this.profilesSub?.unsubscribe();
    this.recommendSub?.unsubscribe();
  }

  loadProfiles(): void {
    this.profilesSub?.unsubscribe();
    this.profilesLoading.set(true);
    this.profilesError.set(null);

    this.profilesSub = this.advisorApi.getProfiles().subscribe({
      next: (resp) => {
        this.profiles.set(resp.profiles);
        this.profilesLoading.set(false);
        if (resp.profiles.length > 0 && !this.profileControl.value) {
          const first = resp.profiles[0];
          this.profileControl.setValue(first.id, { emitEvent: false });
          this.selectedProfileId.set(first.id);
          if (first.presupuesto_sugerido_min && !this.budgetControl.value) {
            this.budgetControl.setValue(first.presupuesto_sugerido_min, { emitEvent: false });
          }
        }
      },
      error: (err: unknown) => {
        this.profilesLoading.set(false);
        this.profiles.set([]);
        this.profilesError.set(
          this.mapApiError(err, 'No se pudieron cargar los perfiles activos.'),
        );
      },
    });
  }

  onParamChanged(): void {
    this.selectedProfileId.set(this.profileControl.value);
    this.formError.set(null);
    // Cancel any in-flight recommendation so outdated responses never overwrite newer parameters.
    if (this.recommendSub) {
      this.recommendSub.unsubscribe();
      this.recommendSub = null;
      this.latestRecommendSeq++;
      this.recommending.set(false);
    }
    if (this.result()) {
      this.resultStale.set(true);
    }
  }

  submitRecommendation(force = false): void {
    const profileId = this.profileControl.value.trim();
    const budgetRaw = this.budgetControl.value.trim();
    const maxAlt = Number(this.maxAlternativesControl.value);

    if (!profileId) {
      this.formError.set('Selecciona un perfil de asesoría válido cargado desde el catálogo.');
      return;
    }

    if (!budgetRaw || !BUDGET_REGEX.test(budgetRaw)) {
      this.formError.set(
        'Ingresa un presupuesto PEN válido con hasta 2 decimales (ejemplo: 3500.00).',
      );
      return;
    }

    const parsedBudget = Number(budgetRaw);
    if (!Number.isFinite(parsedBudget) || parsedBudget <= 0 || parsedBudget > 999999.99) {
      this.formError.set('El presupuesto debe ser mayor a 0 y menor o igual a 999999.99 PEN.');
      return;
    }

    if (!Number.isInteger(maxAlt) || maxAlt < 1 || maxAlt > 3) {
      this.formError.set('La cantidad de alternativas debe estar entre 1 y 3.');
      return;
    }

    this.formError.set(null);
    const payload: AdvisorRecommendRequest = {
      profile_id: profileId,
      budget_pen: budgetRaw,
      max_alternatives: maxAlt,
    };
    const signature = JSON.stringify(payload);

    if (
      !force &&
      signature === this.lastSubmittedSignature &&
      this.result() &&
      !this.resultStale() &&
      !this.recommendError()
    ) {
      return;
    }

    this.recommendSub?.unsubscribe();
    const seq = ++this.latestRecommendSeq;

    this.recommending.set(true);
    this.recommendError.set(null);
    if (this.result()) {
      this.resultStale.set(true);
    }

    this.recommendSub = this.advisorApi.recommend(payload).subscribe({
      next: (resp) => {
        if (seq !== this.latestRecommendSeq) {
          return;
        }
        this.result.set(resp);
        this.recommending.set(false);
        this.resultStale.set(false);
        this.recommendError.set(null);
        this.lastSubmittedSignature = signature;
      },
      error: (err: unknown) => {
        if (seq !== this.latestRecommendSeq) {
          return;
        }
        this.recommending.set(false);
        this.lastSubmittedSignature = null;
        this.recommendError.set(
          this.mapApiError(err, 'No se pudo completar la recomendación en el servidor.'),
        );
      },
    });
  }

  openInConfigurator(proposal: AdvisorProposal): void {
    const currentResult = this.result();
    if (!currentResult || this.resultStale()) {
      return;
    }

    // Transfer ONLY IDs, roles, quantities, and budget string; configurator re-evaluates via API.
    this.transferService.stage({
      items: proposal.selection_items,
      budgetPen: currentResult.budget_pen,
      sourceLabel: `${proposal.proposal_label} (${currentResult.profile.nombre})`,
    });
    void this.router.navigate(['/configurador']);
  }

  markImageBroken(productId: string): void {
    const updated = new Set(this.brokenImageIds());
    updated.add(productId);
    this.brokenImageIds.set(updated);
  }

  isImageBroken(productId: string): boolean {
    return this.brokenImageIds().has(productId);
  }

  proposalItemsByRole(
    proposal: AdvisorProposal,
    role: ComponentRole,
  ): readonly ConfiguratorSelectedItem[] {
    return proposal.evaluation.selected_items.filter((item) => item.role === role);
  }

  roleSelectionText(proposal: AdvisorProposal, role: ComponentRole): string {
    const items = this.proposalItemsByRole(proposal, role);
    if (items.length === 0) {
      if (role === 'GPU' && !proposal.profile_compliance.gpu_required) {
        return 'Omitida (usa iGPU)';
      }
      return 'Dato ausente';
    }
    return items
      .map((item) => (item.quantity > 1 ? `${item.nombre} (×${item.quantity})` : item.nombre))
      .join(' + ');
  }

  roleHasDifferences(role: ComponentRole): boolean {
    const props = this.result()?.proposals ?? [];
    if (props.length < 2) {
      return false;
    }
    const first = this.roleSelectionText(props[0], role);
    return props.some((p) => this.roleSelectionText(p, role) !== first);
  }

  ramCompareText(proposal: AdvisorProposal): string {
    const gb = proposal.profile_compliance.ram_total_gb_known;
    if (!gb) {
      return 'Dato ausente';
    }
    const ramItems = this.proposalItemsByRole(proposal, 'RAM');
    const totalMods = ramItems.reduce(
      (sum, item) => sum + (item.ram_kit_metadata?.total_modules ?? 0),
      0,
    );
    const totalKits = ramItems.reduce((sum, item) => sum + item.quantity, 0);
    return totalMods > 0
      ? `${gb} GB (${totalKits} kit(s) · ${totalMods} mód.)`
      : `${gb} GB (${totalKits} kit(s))`;
  }

  coolerCompareText(proposal: AdvisorProposal): string {
    const inc = proposal.profile_compliance.cooler_included_on_cpu;
    if (inc === true) {
      return 'Sí (incluido en CPU)';
    }
    if (inc === false) {
      return 'No incluido (costo aparte)';
    }
    return 'Dato ausente';
  }

  outcomeTone(outcome: RecommendationOutcome): BadgeTone {
    switch (outcome) {
      case 'PROPUESTAS_ENCONTRADAS':
        return 'info';
      case 'PROPUESTAS_PARCIALES_POR_LIMITE':
      case 'SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA':
        return 'warning';
      case 'SIN_PROPUESTAS_EN_DOMINIO_EVALUADO':
      case 'CATALOGO_INSUFICIENTE':
        return 'error';
    }
  }

  outcomeLabel(outcome: RecommendationOutcome): string {
    switch (outcome) {
      case 'PROPUESTAS_ENCONTRADAS':
        return 'Propuestas encontradas';
      case 'PROPUESTAS_PARCIALES_POR_LIMITE':
        return 'Hay propuestas · Búsqueda parcial';
      case 'SIN_PROPUESTAS_EN_DOMINIO_EVALUADO':
        return 'Sin propuestas para esta búsqueda';
      case 'SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA':
        return 'No encontramos propuestas todavía';
      case 'CATALOGO_INSUFICIENTE':
        return 'Faltan piezas para este perfil';
    }
  }

  statusTone(status: VerificationStatus): BadgeTone {
    switch (status) {
      case 'INCOMPATIBLE':
        return 'error';
      case 'POR_VERIFICAR':
        return 'info';
      case 'CONDICIONAL':
        return 'warning';
      case 'VERIFICADA':
        return 'ok';
    }
  }

  statusLabel(status: VerificationStatus): string {
    switch (status) {
      case 'INCOMPATIBLE':
        return '✕ Incompatibilidad';
      case 'POR_VERIFICAR':
        return 'Por verificar';
      case 'CONDICIONAL':
        return '! Con condiciones';
      case 'VERIFICADA':
        return '✓ Verificada';
    }
  }

  allocationStatusLabel(status: AllocationRuleStatus): string {
    switch (status) {
      case 'DENTRO_DE_RANGO':
        return 'Dentro de rango';
      case 'POR_DEBAJO_DEL_MINIMO':
        return 'Bajo mínimo orientativo';
      case 'POR_ENCIMA_DEL_MAXIMO':
        return 'Sobre máximo orientativo';
      case 'SIN_REGLA_CONFIGURADA':
        return 'Sin regla configurada en BD';
      case 'ROL_OPCIONAL_OMITIDO':
        return 'Rol opcional omitido';
    }
  }

  statsStatusLabel(status: SampleStatsStatus): string {
    switch (status) {
      case 'OK':
        return 'Variable';
      case 'MUESTRA_VACIA':
        return 'Muestra vacía';
      case 'MUESTRA_SINGULAR':
        return 'Muestra singular (n=1)';
      case 'MUESTRA_CONSTANTE':
        return 'Muestra constante';
    }
  }

  formatStat(value: number | null): string {
    return value === null ? '—' : value.toFixed(2);
  }

  private mapApiError(
    err: unknown,
    fallbackMessage: string,
  ): { readonly code: string; readonly message: string } {
    if (err instanceof HttpErrorResponse) {
      const body = err.error as ApiErrorEnvelope | null;
      const code = body?.error?.code ?? `http_${err.status}`;
      if (err.status === 0) {
        return {
          code: 'network_error',
          message: 'No se pudo conectar con FastAPI. Verifica que el backend esté en ejecución.',
        };
      }
      if (code === 'service_not_configured') {
        return {
          code,
          message: 'El backend aún no tiene configurada DATABASE_URL para consultar perfiles.',
        };
      }
      if (code === 'database_unavailable') {
        return {
          code,
          message: 'La base de datos está temporalmente inaccesible.',
        };
      }
      if (code === 'compatibility_engine_unavailable') {
        return {
          code,
          message:
            'El motor SWI-Prolog no está disponible. Un fallo del motor nunca se muestra como «sin propuestas».',
        };
      }
      if (code === 'compatibility_engine_timeout') {
        return {
          code,
          message:
            'La búsqueda excedió el tiempo máximo permitido en el servidor. Puedes reintentar manualmente.',
        };
      }
      if (code === 'compatibility_engine_error') {
        return {
          code,
          message: 'El motor SWI-Prolog devolvió un error técnico al procesar la búsqueda.',
        };
      }
      if (body?.error?.message) {
        return { code, message: body.error.message };
      }
    }
    return { code: 'advisor_error', message: fallbackMessage };
  }
}
