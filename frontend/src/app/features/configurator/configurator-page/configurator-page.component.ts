import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  computed,
  ElementRef,
  inject,
  OnDestroy,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import type {
  CatalogSortOption,
  ComponentRole,
  ProductListItem,
} from '../../../models/catalog.model';
import type {
  ApiErrorEnvelope,
  ConfiguratorEvaluateRequest,
  ConfiguratorEvaluateResponse,
  ConfiguratorItemRequest,
  ConfiguratorRuleEvaluation,
  ConfiguratorSelectedItem,
  EvidenceQuality,
  LogicalConclusion,
  VerificationStatus,
} from '../../../models/configurator.model';
import { CatalogApiService } from '../../../services/catalog-api.service';
import { ConfiguratorApiService } from '../../../services/configurator-api.service';
import { ConfiguratorDraftTransferService } from '../../../services/configurator-draft-transfer.service';
import { AccountService } from '../../../services/account.service';
import { SavedConfigurationsService } from '../../../services/saved-configurations.service';
import { HardwareIconComponent } from '../../../shared/components/hardware-icon/hardware-icon.component';
import { ProductImageComponent } from '../../../shared/components/product-image/product-image.component';
import {
  BadgeTone,
  StatusBadgeComponent,
} from '../../../shared/components/status-badge/status-badge.component';

export interface RoleSlotConfig {
  readonly role: ComponentRole;
  readonly label: string;
  readonly helper: string;
  readonly maxTotalUnits: number;
  readonly multiItem: boolean;
  readonly unitLabel: string;
}

export interface SelectedDraftItem {
  readonly product: ProductListItem;
  readonly role: ComponentRole;
  readonly quantity: number;
}

export type RuleFilterOption = 'ALL' | 'CONFLICTS' | 'CONDITIONAL' | 'PENDING';

const ROLE_SLOTS: readonly RoleSlotConfig[] = [
  {
    role: 'CPU',
    label: 'Procesador (CPU)',
    helper: '1 unidad máxima · define socket, generación, iGPU y disipador.',
    maxTotalUnits: 1,
    multiItem: false,
    unitLabel: 'unidad',
  },
  {
    role: 'PLACA',
    label: 'Placa madre',
    helper: '1 unidad máxima · define socket, chipset, DDR, ranuras y formato.',
    maxTotalUnits: 1,
    multiItem: false,
    unitLabel: 'unidad',
  },
  {
    role: 'RAM',
    label: 'Memoria RAM',
    helper: 'Hasta 4 kits en total · cantidad expresada en kits del catálogo.',
    maxTotalUnits: 4,
    multiItem: true,
    unitLabel: 'kit',
  },
  {
    role: 'ALMACENAMIENTO',
    label: 'Almacenamiento',
    helper: 'Hasta 8 unidades en total · combinables entre M.2 y SATA.',
    maxTotalUnits: 8,
    multiItem: true,
    unitLabel: 'unidad',
  },
  {
    role: 'GPU',
    label: 'Tarjeta gráfica (GPU)',
    helper: '1 unidad máxima · opcional solo si la CPU declara gráficos integrados (iGPU).',
    maxTotalUnits: 1,
    multiItem: false,
    unitLabel: 'unidad',
  },
  {
    role: 'FUENTE',
    label: 'Fuente de poder (PSU)',
    helper: '1 unidad máxima · potencia continua y longitud física.',
    maxTotalUnits: 1,
    multiItem: false,
    unitLabel: 'unidad',
  },
  {
    role: 'GABINETE',
    label: 'Gabinete',
    helper: '1 unidad máxima · formatos de placa, longitud máxima de GPU y PSU.',
    maxTotalUnits: 1,
    multiItem: false,
    unitLabel: 'unidad',
  },
];

const BUDGET_REGEX = /^\d+(?:\.\d{1,2})?$/;

@Component({
  selector: 'app-configurator-page',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    StatusBadgeComponent,
    HardwareIconComponent,
    ProductImageComponent,
  ],
  templateUrl: './configurator-page.component.html',
  styleUrl: './configurator-page.component.scss',
})
export class ConfiguratorPageComponent implements OnInit, OnDestroy {
  @ViewChild('picker') private picker?: ElementRef<HTMLDialogElement>;
  @ViewChild('builder') private builder?: ElementRef<HTMLElement>;
  @ViewChild('diagnostic') private diagnostic?: ElementRef<HTMLDetailsElement>;
  readonly mode = signal<'manual' | 'component'>('manual');
  readonly diagnosticOpen = signal(false);
  readonly previewId = signal<string | null>(null);
  readonly completedRoles = computed(
    () => new Set(this.selectedItems().map((item) => item.role)).size,
  );
  readonly focusedItem = computed(
    () =>
      this.selectedItems().find((item) => item.product.id === this.previewId()) ??
      this.selectedItems().find((item) => item.role === this.activeRole()) ??
      this.selectedItems()[0] ??
      null,
  );
  readonly powerRule = computed(() =>
    !this.evaluationStale()
      ? this.evaluation()?.rules.find((rule) => rule.rule_code === 'PSU_POWER_HEADROOM')
      : null,
  );

  chooseMode(mode: 'manual' | 'component'): void {
    this.mode.set(mode);
    if (mode === 'component') this.openRoleSelector(this.activeRole());
    else this.builder?.nativeElement.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  }

  closePicker(): void {
    if (this.picker?.nativeElement.open) this.picker.nativeElement.close();
  }

  pickerBackdrop(event: MouseEvent): void {
    if (event.target === this.picker?.nativeElement) this.closePicker();
  }

  openDiagnostic(): void {
    this.diagnosticOpen.set(true);
    this.diagnostic?.nativeElement.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  }

  roleHasConflict(role: ComponentRole): boolean {
    return (
      !this.evaluationStale() &&
      !!this.evaluation()?.rules.some(
        (rule) =>
          (rule.status === 'INCOMPATIBLE' || rule.logical_conclusion === 'CONFLICTO') &&
          rule.roles.includes(role),
      )
    );
  }

  ruleLabel(code: string): string {
    const labels: Record<string, string> = {
      CPU_BOARD_SOCKET: 'Socket del procesador y la placa',
      CPU_BOARD_CHIPSET_MATRIX: 'Plataforma y chipset',
      CPU_BOARD_EXACT_BIOS: 'Revisión de placa y BIOS',
      RAM_BOARD_TYPE: 'Tipo de memoria y placa',
      RAM_CPU_TYPE: 'Memoria admitida por el procesador',
      RAM_BOARD_CAPACITY: 'Capacidad total de memoria',
      RAM_BOARD_SLOTS: 'Ranuras de memoria disponibles',
      RAM_BOARD_OC_SPEED: 'Velocidad de memoria',
      STORAGE_BOARD_M2_SLOTS: 'Conexiones M.2',
      STORAGE_BOARD_SATA_PORTS: 'Conexiones SATA',
      CASE_BOARD_FORM_FACTOR: 'Formato de placa y gabinete',
      CASE_GPU_LENGTH: 'Espacio para la tarjeta gráfica',
      CASE_PSU_LENGTH: 'Espacio para la fuente',
      CASE_PSU_FORM_FACTOR: 'Formato de la fuente',
      PSU_GPU_RECOMMENDED_W: 'Potencia recomendada para la gráfica',
      PSU_POWER_HEADROOM: 'Potencia y margen de la fuente',
      PSU_GPU_POWER_CONNECTORS: 'Conectores de alimentación',
      VIDEO_OUTPUT: 'Salida de video',
      CPU_COOLER_INCLUDED: 'Refrigeración del procesador',
      CONFIGURATION_EMPTY: 'Configuración sin componentes',
    };
    return labels[code] ?? code;
  }
  private readonly catalogApi = inject(CatalogApiService);
  private readonly configuratorApi = inject(ConfiguratorApiService);
  private readonly transferService = inject(ConfiguratorDraftTransferService);
  readonly account = inject(AccountService);
  private readonly savedApi = inject(SavedConfigurationsService);
  readonly saveName = new FormControl('Mi configuración', { nonNullable: true });
  readonly savedId = signal<string | null>(null);
  readonly saving = signal(false);
  readonly saveMessage = signal<string | null>(null);
  readonly saveError = signal<string | null>(null);

  saveConfiguration(): void {
    if (this.saving() || !this.saveName.value.trim()) return;
    this.saving.set(true);
    this.saveMessage.set(null);
    this.saveError.set(null);
    this.savedApi
      .save(this.saveName.value.trim(), this.buildEvaluatePayload(), this.savedId())
      .subscribe({
        next: (row) => {
          this.savedId.set(row.id);
          this.saving.set(false);
          this.saveMessage.set('Configuración guardada en tu cuenta.');
        },
        error: (err) => {
          this.saving.set(false);
          this.saveError.set(
            err.error?.error?.message || 'No se pudo guardar. Tu selección sigue disponible.',
          );
        },
      });
  }

  private catalogSub: Subscription | null = null;
  private evaluateSub: Subscription | null = null;
  private latestCatalogSeq = 0;
  private latestEvaluateSeq = 0;
  private lastEvaluatedSignature: string | null = null;

  readonly roleSlots = ROLE_SLOTS;

  // In-memory selection state (no account persistence in Phase 4C/5B)
  readonly selectedItems = signal<readonly SelectedDraftItem[]>([]);
  readonly pendingTransferItems = signal<readonly ConfiguratorItemRequest[] | null>(null);
  readonly transferNotice = signal<string | null>(null);
  readonly selectionNotice = signal<string | null>(null);
  readonly brokenImageIds = signal<ReadonlySet<string>>(new Set());

  // Budget form control (optional exact PEN string)
  readonly budgetControl = new FormControl<string>('', { nonNullable: true });
  readonly appliedBudgetPen = signal<string | null>(null);
  readonly budgetError = signal<string | null>(null);

  // Selector drawer / panel state
  readonly activeRole = signal<ComponentRole>('CPU');
  readonly searchControl = new FormControl<string>('', { nonNullable: true });
  readonly sortControl = new FormControl<CatalogSortOption>('price_asc', { nonNullable: true });
  readonly selectorPage = signal<number>(1);
  readonly selectorTotalPages = signal<number>(1);
  readonly selectorTotalItems = signal<number>(0);
  readonly selectorProducts = signal<readonly ProductListItem[]>([]);
  readonly selectorLoading = signal<boolean>(false);
  readonly selectorError = signal<string | null>(null);
  readonly hiddenIncompatibleCount = signal(0);

  // Evaluation state (strictly from POST /api/v1/configurator/evaluate)
  readonly evaluation = signal<ConfiguratorEvaluateResponse | null>(null);
  readonly evaluating = signal<boolean>(false);
  readonly evaluationStale = signal<boolean>(false);
  readonly evaluationError = signal<{ readonly code: string; readonly message: string } | null>(
    null,
  );
  readonly ruleFilter = signal<RuleFilterOption>('ALL');

  readonly activeRoleConfig = computed(
    () => this.roleSlots.find((slot) => slot.role === this.activeRole()) ?? this.roleSlots[0],
  );

  readonly totalSelectedUnits = computed(() =>
    this.selectedItems().reduce((sum, item) => sum + item.quantity, 0),
  );

  readonly filteredRules = computed<readonly ConfiguratorRuleEvaluation[]>(() => {
    const res = this.evaluation();
    if (!res) {
      return [];
    }
    const filter = this.ruleFilter();
    if (filter === 'ALL') {
      return res.rules;
    }
    if (filter === 'CONFLICTS') {
      return res.rules.filter(
        (rule) => rule.status === 'INCOMPATIBLE' || rule.logical_conclusion === 'CONFLICTO',
      );
    }
    if (filter === 'CONDITIONAL') {
      return res.rules.filter((rule) => rule.status === 'CONDICIONAL');
    }
    return res.rules.filter(
      (rule) => rule.status === 'POR_VERIFICAR' || rule.logical_conclusion === 'NO_EVALUABLE',
    );
  });

  readonly conflictCount = computed(() => {
    const res = this.evaluation();
    if (!res) {
      return 0;
    }
    return res.rules.filter(
      (rule) => rule.status === 'INCOMPATIBLE' || rule.logical_conclusion === 'CONFLICTO',
    ).length;
  });

  readonly conditionalCount = computed(() => {
    const res = this.evaluation();
    if (!res) {
      return 0;
    }
    return res.rules.filter((rule) => rule.status === 'CONDICIONAL').length;
  });

  readonly pendingCount = computed(() => {
    const res = this.evaluation();
    if (!res) {
      return 0;
    }
    return res.rules.filter(
      (rule) => rule.status === 'POR_VERIFICAR' || rule.logical_conclusion === 'NO_EVALUABLE',
    ).length;
  });

  ngOnInit(): void {
    this.loadCatalogForRole(this.activeRole(), 1);
    const transfer = this.transferService.consume();
    if (transfer && transfer.items.length > 0) {
      this.savedId.set(transfer.savedId || null);
      if (transfer.savedName) this.saveName.setValue(transfer.savedName);
      this.pendingTransferItems.set(transfer.items);
      if (transfer.budgetPen) {
        this.budgetControl.setValue(transfer.budgetPen, { emitEvent: false });
        this.appliedBudgetPen.set(transfer.budgetPen);
      }
      this.transferNotice.set(
        `Selección recibida desde ${transfer.sourceLabel} (solo IDs y cantidades). ` +
          'El configurador solicitó una evaluación independiente con precios y reglas del servidor.',
      );
      this.triggerEvaluation(true);
    }
  }

  ngOnDestroy(): void {
    this.catalogSub?.unsubscribe();
    this.evaluateSub?.unsubscribe();
  }

  itemsForRole(role: ComponentRole): readonly SelectedDraftItem[] {
    return this.selectedItems().filter((item) => item.role === role);
  }

  roleTotalUnits(role: ComponentRole): number {
    return this.itemsForRole(role).reduce((sum, item) => sum + item.quantity, 0);
  }

  isProductSelected(productId: string): boolean {
    return this.selectedItems().some((item) => item.product.id === productId);
  }

  openRoleSelector(role: ComponentRole): void {
    this.previewId.set(null);
    if (this.picker && !this.picker.nativeElement.open) this.picker.nativeElement.showModal?.();
    if (this.activeRole() !== role) {
      this.activeRole.set(role);
      this.searchControl.setValue('', { emitEvent: false });
      this.selectorPage.set(1);
    }
    this.selectionNotice.set(null);
    this.loadCatalogForRole(role, 1);
  }

  applySelectorFilters(): void {
    this.loadCatalogForRole(this.activeRole(), 1);
  }

  goToSelectorPage(page: number): void {
    if (page < 1 || page > this.selectorTotalPages()) {
      return;
    }
    this.loadCatalogForRole(this.activeRole(), page);
  }

  selectProduct(product: ProductListItem): void {
    const slot = this.activeRoleConfig();
    const productRole = product.categoria.rol_configurador;
    if (!product.categoria.es_componente_pc || productRole !== slot.role) {
      this.selectionNotice.set(
        `El producto "${product.nombre}" no corresponde al rol ${slot.role} y no fue agregado.`,
      );
      return;
    }

    this.selectionNotice.set(null);
    this.pendingTransferItems.set(null);
    const current = this.selectedItems();

    if (!slot.multiItem) {
      const withoutRole = current.filter((item) => item.role !== slot.role);
      this.selectedItems.set([...withoutRole, { product, role: slot.role, quantity: 1 }]);
      this.closePicker();
      this.onSelectionMutated();
      return;
    }

    const roleUnits = this.roleTotalUnits(slot.role);
    const existing = current.find((item) => item.product.id === product.id);
    if (roleUnits >= slot.maxTotalUnits) {
      this.selectionNotice.set(
        `El rol ${slot.role} alcanzó su límite máximo (${slot.maxTotalUnits} ${slot.unitLabel}s). Quita o reduce una cantidad antes de agregar más.`,
      );
      return;
    }

    if (existing) {
      this.selectedItems.set(
        current.map((item) =>
          item.product.id === product.id ? { ...item, quantity: item.quantity + 1 } : item,
        ),
      );
    } else {
      this.selectedItems.set([...current, { product, role: slot.role, quantity: 1 }]);
    }
    this.closePicker();
    this.onSelectionMutated();
  }

  updateQuantity(productId: string, delta: number): void {
    const current = this.selectedItems();
    const target = current.find((item) => item.product.id === productId);
    if (!target) {
      return;
    }

    const slot = this.roleSlots.find((s) => s.role === target.role);
    if (!slot || !slot.multiItem) {
      return;
    }

    const nextQty = target.quantity + delta;
    if (nextQty < 1) {
      return;
    }

    const otherRoleUnits = this.roleTotalUnits(target.role) - target.quantity;
    if (otherRoleUnits + nextQty > slot.maxTotalUnits) {
      this.selectionNotice.set(
        `El rol ${slot.role} admite como máximo ${slot.maxTotalUnits} ${slot.unitLabel}s en total.`,
      );
      return;
    }

    this.selectionNotice.set(null);
    this.selectedItems.set(
      current.map((item) =>
        item.product.id === productId ? { ...item, quantity: nextQty } : item,
      ),
    );
    this.onSelectionMutated();
  }

  removeItem(productId: string): void {
    this.selectionNotice.set(null);
    this.selectedItems.set(this.selectedItems().filter((item) => item.product.id !== productId));
    this.onSelectionMutated();
  }

  clearSelection(): void {
    this.savedId.set(null);
    this.saveMessage.set(null);
    this.saveError.set(null);
    this.selectionNotice.set(null);
    this.transferNotice.set(null);
    this.pendingTransferItems.set(null);
    this.selectedItems.set([]);
    this.appliedBudgetPen.set(null);
    this.budgetControl.setValue('', { emitEvent: false });
    this.budgetError.set(null);
    this.onSelectionMutated();
  }

  onBudgetInputChange(): void {
    this.budgetError.set(null);
    if (this.evaluation()) {
      this.evaluationStale.set(true);
    }
  }

  applyBudget(): void {
    const raw = this.budgetControl.value.trim();
    if (!raw) {
      this.budgetError.set(null);
      this.appliedBudgetPen.set(null);
      this.triggerEvaluation(false);
      return;
    }

    if (!BUDGET_REGEX.test(raw)) {
      this.budgetError.set('Ingresa un monto PEN válido con hasta 2 decimales (ej. 3500.00).');
      return;
    }

    const parsed = Number(raw);
    if (!Number.isFinite(parsed) || parsed <= 0 || parsed > 999999.99) {
      this.budgetError.set('El presupuesto debe ser mayor a 0 y menor o igual a 999999.99 PEN.');
      return;
    }

    this.budgetError.set(null);
    this.appliedBudgetPen.set(raw);
    this.triggerEvaluation(false);
  }

  setRuleFilter(filter: RuleFilterOption): void {
    this.ruleFilter.set(filter);
  }

  retryEvaluation(): void {
    this.triggerEvaluation(true);
  }

  markImageBroken(productId: string): void {
    const updated = new Set(this.brokenImageIds());
    updated.add(productId);
    this.brokenImageIds.set(updated);
  }

  isImageBroken(productId: string): boolean {
    return this.brokenImageIds().has(productId);
  }

  overallStatusLabel(status: VerificationStatus): string {
    switch (status) {
      case 'INCOMPATIBLE':
        return '✕ Incompatibilidad detectada';
      case 'POR_VERIFICAR':
        return 'Revisión técnica pendiente';
      case 'CONDICIONAL':
        return '! Compatible con condiciones';
      case 'VERIFICADA':
        return '✓ Compatibilidad verificada';
    }
  }

  overallStatusTone(status: VerificationStatus): BadgeTone {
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

  conclusionLabel(conclusion: LogicalConclusion): string {
    switch (conclusion) {
      case 'COMPATIBLE':
        return 'Coincidencia lógica';
      case 'CONFLICTO':
        return 'Conflicto físico/lógico';
      case 'CONDICIONAL':
        return 'Condicional';
      case 'INDETERMINADO':
        return 'Indeterminado (datos faltantes)';
      case 'NO_EVALUABLE':
        return 'No evaluable con el lote actual';
    }
  }

  evidenceLabel(quality: EvidenceQuality): string {
    switch (quality) {
      case 'COMERCIAL_POR_VERIFICAR':
        return 'Catálogo comercial (por verificar)';
      case 'MATRIZ_GENERICA_CHIPSET':
        return 'Matriz genérica de chipset';
      case 'CERTIFICADA':
        return 'Evidencia certificada';
      case 'INSUFICIENTE':
        return 'Evidencia insuficiente';
    }
  }

  roleLabel(role: ComponentRole): string {
    return this.roleSlots.find((slot) => slot.role === role)?.label ?? role;
  }

  private onSelectionMutated(): void {
    this.catalogSub?.unsubscribe();
    this.latestCatalogSeq++;
    this.selectorProducts.set([]);
    this.hiddenIncompatibleCount.set(0);
    if (this.picker?.nativeElement.open) this.loadCatalogForRole(this.activeRole(), 1);
    if (this.evaluation()) {
      this.evaluationStale.set(true);
    }
    this.triggerEvaluation(false);
  }

  private buildEvaluatePayload(): ConfiguratorEvaluateRequest {
    const pending = this.pendingTransferItems();
    const items = pending
      ? pending.map((item) => ({
          product_id: item.product_id,
          role: item.role,
          quantity: item.quantity,
        }))
      : this.selectedItems().map((item) => ({
          product_id: item.product.id,
          role: item.role,
          quantity: item.quantity,
        }));
    const budget = this.appliedBudgetPen();
    return budget ? { items, budget_pen: budget } : { items };
  }

  private hydrateDraftFromEvaluation(serverItems: readonly ConfiguratorSelectedItem[]): void {
    const hydrated: SelectedDraftItem[] = serverItems.map((line) => ({
      role: line.role,
      quantity: line.quantity,
      product: {
        id: line.product_id,
        sku: line.sku,
        nombre: line.nombre,
        slug: line.slug,
        precio_base: line.unit_price_pen,
        moneda_referencia: line.moneda_referencia,
        categoria: {
          id: `role-${line.role}`,
          nombre: this.roleLabel(line.role),
          slug: line.role.toLowerCase(),
          rol_configurador: line.role,
          es_componente_pc: true,
          familia_tecnica: line.role.toLowerCase(),
        },
        marca: line.marca_nombre
          ? { id: `brand-${line.product_id}`, nombre: line.marca_nombre, slug: '' }
          : null,
        imagen_principal: line.imagen_principal_url
          ? {
              id: `img-${line.product_id}`,
              url: line.imagen_principal_url,
              texto_alternativo: line.nombre,
              posicion: 0,
              principal: true,
              origen_url: line.imagen_origen_url ?? 'DESCONOCIDO',
              requiere_revision_url: true,
              aviso_url: null,
            }
          : null,
        tiene_ficha_tecnica: true,
        estado_revision_tecnica: 'POR_VERIFICAR',
      },
    }));
    this.selectedItems.set(hydrated);
  }

  private triggerEvaluation(force: boolean): void {
    const payload = this.buildEvaluatePayload();
    const signature = JSON.stringify(payload);

    if (!force && signature === this.lastEvaluatedSignature && !this.evaluationError()) {
      this.evaluationStale.set(false);
      return;
    }

    // Cancel any in-flight evaluation so an older slow response can never overwrite newer state.
    this.evaluateSub?.unsubscribe();
    const seq = ++this.latestEvaluateSeq;

    this.evaluating.set(true);
    this.evaluationError.set(null);
    if (this.evaluation()) {
      this.evaluationStale.set(true);
    }

    this.evaluateSub = this.configuratorApi.evaluate(payload).subscribe({
      next: (response) => {
        if (seq !== this.latestEvaluateSeq) {
          return;
        }
        if (this.pendingTransferItems() !== null) {
          this.hydrateDraftFromEvaluation(response.selected_items);
          this.pendingTransferItems.set(null);
        }
        this.evaluation.set(response);
        this.evaluating.set(false);
        this.evaluationStale.set(false);
        this.evaluationError.set(null);
        this.lastEvaluatedSignature = signature;
      },
      error: (err: unknown) => {
        if (seq !== this.latestEvaluateSeq) {
          return;
        }
        this.evaluating.set(false);
        this.lastEvaluatedSignature = null;
        this.evaluationError.set(this.mapEvaluationError(err));
      },
    });
  }

  private loadCatalogForRole(role: ComponentRole, page: number): void {
    this.catalogSub?.unsubscribe();
    const seq = ++this.latestCatalogSeq;

    this.selectorLoading.set(true);
    this.selectorError.set(null);
    this.selectorPage.set(page);

    const filters = {
      role,
      q: this.searchControl.value.trim(),
      sort: this.sortControl.value,
      page,
      page_size: 8,
    };
    const selection = this.buildEvaluatePayload();
    const source = selection.items.length
      ? this.configuratorApi.candidates({ ...filters, items: selection.items })
      : this.catalogApi.listProducts({ ...filters, only_pc_components: true });
    this.catalogSub = source.subscribe({
      next: (response) => {
        if (seq !== this.latestCatalogSeq) {
          return;
        }
        this.selectorProducts.set(response.items);
        this.hiddenIncompatibleCount.set(
          'hidden_incompatible_count' in response ? Number(response.hidden_incompatible_count) : 0,
        );
        this.selectorTotalPages.set(Math.max(1, response.pagination.total_pages));
        this.selectorTotalItems.set(response.pagination.total_items);
        this.selectorLoading.set(false);
      },
      error: (err: unknown) => {
        if (seq !== this.latestCatalogSeq) {
          return;
        }
        this.selectorLoading.set(false);
        this.selectorProducts.set([]);
        this.selectorError.set(this.mapCatalogError(err));
      },
    });
  }

  private mapCatalogError(err: unknown): string {
    if (err instanceof HttpErrorResponse) {
      const body = err.error as ApiErrorEnvelope | null;
      const code = body?.error?.code;
      if (err.status === 503 && code === 'service_not_configured') {
        return 'La base de datos del catálogo no está configurada en el backend (HTTP 503).';
      }
      if (err.status === 503 && code === 'database_unavailable') {
        return 'La base de datos del catálogo no se encuentra accesible en este momento.';
      }
      if (err.status === 0) {
        return 'No se pudo conectar con la API de FastAPI. Verifica que el backend esté en ejecución.';
      }
      if (body?.error?.message) {
        return body.error.message;
      }
    }
    return 'No se pudieron cargar los productos activos para este rol.';
  }

  private mapEvaluationError(err: unknown): { readonly code: string; readonly message: string } {
    if (err instanceof HttpErrorResponse) {
      const body = err.error as ApiErrorEnvelope | null;
      const code = body?.error?.code ?? `http_${err.status}`;
      if (err.status === 0) {
        return {
          code: 'network_error',
          message:
            'No se pudo comunicar con FastAPI para evaluar la configuración. Verifica que el backend esté disponible.',
        };
      }
      if (code === 'service_not_configured') {
        return {
          code,
          message: 'El backend aún no tiene configurada DATABASE_URL para resolver productos.',
        };
      }
      if (code === 'database_unavailable') {
        return {
          code,
          message: 'La base de datos del catálogo está temporalmente inaccesible.',
        };
      }
      if (code === 'compatibility_engine_unavailable') {
        return {
          code,
          message:
            'El motor lógico SWI-Prolog no está disponible. No se puede emitir compatibilidad sin el motor.',
        };
      }
      if (code === 'compatibility_engine_timeout') {
        return {
          code,
          message:
            'La evaluación de compatibilidad excedió el tiempo límite en SWI-Prolog. Puedes reintentar manualmente.',
        };
      }
      if (code === 'compatibility_engine_error') {
        return {
          code,
          message:
            'El motor lógico devolvió un error técnico. El resultado anterior quedó invalidado.',
        };
      }
      if (body?.error?.message) {
        return { code, message: body.error.message };
      }
    }
    return {
      code: 'evaluation_failed',
      message: 'No se pudo completar la evaluación de compatibilidad en el servidor.',
    };
  }
}
