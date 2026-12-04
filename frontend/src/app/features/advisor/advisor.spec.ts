import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { routes } from '../../app.routes';
import { API_BASE_URL } from '../../core/config/api.token';
import type {
  AdvisorProfile,
  AdvisorProposal,
  AdvisorRecommendResponse,
} from '../../models/advisor.model';
import { ConfiguratorDraftTransferService } from '../../services/configurator-draft-transfer.service';
import { ConfiguratorPageComponent } from '../configurator/configurator-page/configurator-page.component';
import { AdvisorPageComponent } from './advisor-page/advisor-page.component';

const PROG_PROFILE: AdvisorProfile = {
  id: 'caabe06c-c6fc-4fca-b05d-f872138b14b5',
  codigo: 'PROGRAMACIÓN',
  nombre: 'Programación',
  descripcion: 'Desarrollo y multitarea',
  familia: {
    id: '25698042-1bd6-43ce-b4c7-a158d630ac80',
    codigo: 'HOMEOFFICE',
    nombre: 'HomeOffice',
    descripcion: null,
    icono: 'tune',
    posicion: 0,
  },
  prioridad_cpu: 10,
  prioridad_gpu: 5,
  ram_minima_gb: 16,
  requiere_gpu_dedicada: false,
  presupuesto_sugerido_min: '2500.00',
  presupuesto_sugerido_max: '8000.00',
  reglas_presupuesto: [
    {
      id: 'rule-cpu',
      tipo_componente_codigo: 'CPU',
      rol_configurador: 'CPU',
      porcentaje_min: '35.00',
      porcentaje_max: '45.00',
      obligatorio: true,
      prioridad: 1,
    },
  ],
  missing_budget_rule_roles: ['ALMACENAMIENTO'],
  rules_scope_note: 'Reglas orientativas; ALMACENAMIENTO sin rango en BD.',
};

function makeProposal(
  rank: number,
  totalPen: string,
  ramGb: string | null,
  cooler: boolean | null,
): AdvisorProposal {
  const cpuId = `10000000-0000-4000-8000-00000000000${rank}`;
  const ssdId = `20000000-0000-4000-8000-00000000000${rank}`;
  const ramId = `30000000-0000-4000-8000-00000000000${rank}`;
  return {
    rank,
    proposal_label: `Propuesta por verificar #${rank}`,
    selection_items: [
      { product_id: cpuId, role: 'CPU', quantity: 1 },
      { product_id: ramId, role: 'RAM', quantity: 2 },
      { product_id: ssdId, role: 'ALMACENAMIENTO', quantity: 1 },
    ],
    evaluation: {
      overall_status: cooler === false ? 'CONDICIONAL' : 'POR_VERIFICAR',
      is_complete: true,
      completeness_note: 'Configuración funcionalmente completa con iGPU.',
      evaluation_scope: 'Evaluación comercial Prolog.',
      engine_mode: 'janus',
      present_roles: ['CPU', 'PLACA', 'RAM', 'ALMACENAMIENTO', 'FUENTE', 'GABINETE'],
      missing_roles: ['GPU'],
      omitted_rules: [],
      selected_items: [
        {
          product_id: cpuId,
          role: 'CPU',
          quantity: 1,
          sku: `CPU-${rank}`,
          nombre: rank === 1 ? 'AMD Ryzen 5 7600' : 'AMD Ryzen 7 7700',
          slug: `cpu-${rank}`,
          marca_nombre: 'AMD',
          imagen_principal_url: null,
          imagen_origen_url: null,
          unit_price_pen: '899.00',
          subtotal_pen: '899.00',
          moneda_referencia: 'PEN',
          review_status: 'POR_VERIFICAR',
          ram_kit_metadata: null,
        },
        {
          product_id: ramId,
          role: 'RAM',
          quantity: 2,
          sku: `RAM-${rank}`,
          nombre: 'TeamGroup DDR5 32GB (2x16GB)',
          slug: `ram-${rank}`,
          marca_nombre: 'TeamGroup',
          imagen_principal_url: null,
          imagen_origen_url: null,
          unit_price_pen: '529.00',
          subtotal_pen: '1058.00',
          moneda_referencia: 'PEN',
          review_status: 'POR_VERIFICAR',
          ram_kit_metadata: ramGb
            ? {
                modules_per_kit: 2,
                kit_capacity_gb: '32',
                total_modules: 4,
                total_capacity_gb: ramGb,
                limitation_note: null,
              }
            : null,
        },
        {
          product_id: ssdId,
          role: 'ALMACENAMIENTO',
          quantity: 1,
          sku: `SSD-${rank}`,
          nombre: rank === 1 ? 'Crucial P3 500GB NVMe' : 'Kingston NV2 1TB NVMe',
          slug: `ssd-${rank}`,
          marca_nombre: 'Crucial',
          imagen_principal_url: null,
          imagen_origen_url: null,
          unit_price_pen: '219.00',
          subtotal_pen: '219.00',
          moneda_referencia: 'PEN',
          review_status: 'POR_VERIFICAR',
          ram_kit_metadata: null,
        },
      ],
      pricing: {
        currency: 'PEN',
        subtotal_pen: totalPen,
        total_pen: totalPen,
        total_units: 4,
        budget_pen: '3500.00',
        within_budget: true,
        budget_delta_pen: '57.00',
        budget_excess_pen: '0.00',
      },
      rules: [],
      conditions: cooler === false ? ['El procesador no incluye disipador de fábrica.'] : [],
      missing_data: ['board.min_bios_version'],
      limitations: ['Fichas comerciales en estado POR_VERIFICAR.'],
    },
    profile_compliance: {
      ram_minima_gb_required: 16,
      ram_total_gb_known: ramGb,
      ram_compliant: true,
      gpu_required: false,
      gpu_included: false,
      video_output_satisfied: true,
      storage_included: true,
      all_mandatory_roles_present: true,
      cooler_included_on_cpu: cooler,
      cooler_cost_note:
        cooler === false
          ? 'La CPU no incluye disipador de fábrica; costo adicional no incluido.'
          : null,
    },
    budget_allocations: [
      {
        role: 'CPU',
        included: true,
        subtotal_pen: '899.00',
        share_of_total_pct: '26.11',
        share_of_budget_pct: '25.69',
        rule_min_pct: '35.00',
        rule_max_pct: '45.00',
        rule_obligatorio: true,
        rule_prioridad: 1,
        allocation_status: 'POR_DEBAJO_DEL_MINIMO',
        deviation_pct: '-8.89',
        note: 'Por debajo del mínimo orientativo.',
      },
      {
        role: 'ALMACENAMIENTO',
        included: true,
        subtotal_pen: '219.00',
        share_of_total_pct: '6.36',
        share_of_budget_pct: '6.26',
        rule_min_pct: null,
        rule_max_pct: null,
        rule_obligatorio: null,
        rule_prioridad: null,
        allocation_status: 'SIN_REGLA_CONFIGURADA',
        deviation_pct: null,
        note: 'Sin regla configurada en BD.',
      },
    ],
    selection_reasons: ['Total exacto dentro de presupuesto PEN 3500.00.'],
  };
}

function makeRecommendResponse(
  overrides: Partial<AdvisorRecommendResponse> = {},
): AdvisorRecommendResponse {
  return {
    outcome: 'PROPUESTAS_ENCONTRADAS',
    outcome_message: 'Se encontraron 2 propuestas por verificar.',
    profile: PROG_PROFILE,
    budget_pen: '3500.00',
    currency: 'PEN',
    ranking_criteria: ['1. Presupuesto exacto y cero conflictos Prolog.'],
    coverage: {
      engine_mode: 'janus',
      original_candidates_by_role: { CPU: 14, ALMACENAMIENTO: 20 },
      considered_candidates_by_role: { CPU: 14, ALMACENAMIENTO: 20 },
      candidates_truncated: false,
      nodes_explored: 1200,
      max_nodes: 15000,
      valid_combinations_found: 42,
      search_truncated: false,
      stop_reason: 'EXHAUSTED',
      elapsed_ms: 180,
      timeout_seconds: 6.0,
      search_scope_note: 'Búsqueda exhaustiva en catálogo activo.',
    },
    proposals: [makeProposal(1, '3443.00', '64', true), makeProposal(2, '3463.00', null, false)],
    analytics: {
      catalog_price_stats_by_role: [
        {
          role: 'CPU',
          stats: {
            population_scope: 'CATALOGO_ACTIVO_COMPLETO_CPU',
            unit: 'PEN',
            status: 'OK',
            total_count: 14,
            valid_count: 14,
            missing_count: 0,
            minimum: 389,
            maximum: 3199,
            mean: 1250.5,
            median: 999,
            std_dev: 750.25,
            p25: 789,
            p75: 1699,
            note: 'Estadística descriptiva CPU.',
          },
        },
      ],
      proposals_price_stats: {
        population_scope: 'MUESTRA_PROPUESTAS_RETORNADAS',
        unit: 'PEN',
        status: 'OK',
        total_count: 2,
        valid_count: 2,
        missing_count: 0,
        minimum: 3443,
        maximum: 3463,
        mean: 3453,
        median: 3453,
        std_dev: 10,
        p25: 3448,
        p75: 3458,
        note: 'Muestra de propuestas devueltas.',
      },
      limitations: ['Estadísticas descriptivas únicamente; no miden rendimiento.'],
    },
    ...overrides,
  };
}

describe('SmartPC Advisor UI & Comparison (Phase 5B)', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AdvisorPageComponent, ConfiguratorPageComponent],
      providers: [
        provideRouter(routes),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: 'http://127.0.0.1:8000' },
      ],
    }).compileComponents();
  });

  it('should load real profiles from API, validate monetary input, compare proposals with missing fields and show separated NumPy stats', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(AdvisorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();

    httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/profiles').flush({
      total: 2,
      families: [PROG_PROFILE.familia],
      profiles: [
        PROG_PROFILE,
        {
          ...PROG_PROFILE,
          id: 'a60cfd64-aaa9-47f3-9876-d3bb4d24f595',
          codigo: 'GAMING-CASUAL',
          nombre: 'Gaming casual',
          requiere_gpu_dedicada: true,
        },
      ],
    });
    await fixture.whenStable();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Programación');
    expect(el.textContent).toContain('ALMACENAMIENTO');

    // Verify selectedProfile signal updates reactively on profile switch
    comp.profileControl.setValue('a60cfd64-aaa9-47f3-9876-d3bb4d24f595');
    comp.onParamChanged();
    fixture.detectChanges();
    expect(comp.selectedProfile()?.codigo).toBe('GAMING-CASUAL');
    expect(el.textContent).toContain('Obligatoria');

    // Switch back to PROGRAMACIÓN for recommendation test
    comp.profileControl.setValue(PROG_PROFILE.id);
    comp.onParamChanged();
    fixture.detectChanges();
    expect(comp.selectedProfile()?.codigo).toBe('PROGRAMACIÓN');

    // Invalid monetary formats must be blocked without firing HTTP
    comp.budgetControl.setValue('-50.00');
    comp.submitRecommendation();
    expect(comp.formError()).toContain('presupuesto PEN válido');
    httpMock.expectNone('http://127.0.0.1:8000/api/v1/advisor/recommend');

    comp.budgetControl.setValue('3500.00');
    comp.submitRecommendation();
    const recReq = httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/recommend');
    expect(recReq.request.body).toEqual({
      profile_id: PROG_PROFILE.id,
      budget_pen: '3500.00',
      max_alternatives: 3,
    });
    recReq.flush(makeRecommendResponse());

    await fixture.whenStable();
    fixture.detectChanges();

    expect(el.textContent).toContain('Económica');
    expect(el.textContent).toContain('Mayor inversión');
    expect(el.querySelector<HTMLDetailsElement>('details.panel')?.open).toBe(false);
    expect(el.textContent).toContain('Sin regla configurada en BD');
    expect(el.textContent).toContain('costo adicional no incluido');
    // Comparison table handles known GB vs missing RAM field honestly
    expect(el.textContent).toContain('64 GB (2 kit(s) · 4 mód.)');
    expect(el.textContent).toContain('Dato ausente');
    expect(el.textContent).toContain('Difiere');
    // Separated NumPy tables
    expect(el.textContent).toContain('MUESTRA_PROPUESTAS_RETORNADAS');
    expect(el.textContent).toContain('Población del catálogo activo completo por rol');
    // Never displays fake green certified badge
    expect(el.textContent).not.toContain('✓ Verificada');
    httpMock.verify();
  });

  it('should differentiate truncated search without proposals, exhausted zero proposals, and engine errors', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(AdvisorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();

    httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/profiles').flush({
      total: 1,
      families: [PROG_PROFILE.familia],
      profiles: [PROG_PROFILE],
    });
    fixture.detectChanges();

    // 1. Truncated search without proposals
    comp.budgetControl.setValue('3000.00');
    comp.submitRecommendation();
    httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/recommend').flush(
      makeRecommendResponse({
        outcome: 'SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA',
        outcome_message: 'Límite alcanzado; no demuestra inexistencia en todo el catálogo.',
        proposals: [],
        coverage: {
          ...makeRecommendResponse().coverage,
          search_truncated: true,
          stop_reason: 'MAX_NODES_REACHED',
          valid_combinations_found: 0,
        },
      }),
    );
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('No encontramos propuestas todavía');
    expect(el.textContent).toContain('aún pueden existir otras opciones');

    // 2. Engine timeout 504 -> distinct alert panel
    comp.budgetControl.setValue('3100.00');
    comp.onParamChanged();
    comp.submitRecommendation();
    httpMock
      .expectOne('http://127.0.0.1:8000/api/v1/advisor/recommend')
      .flush(
        { error: { code: 'compatibility_engine_timeout', message: 'Timeout Prolog' } },
        { status: 504, statusText: 'Gateway Timeout' },
      );
    fixture.detectChanges();
    expect(comp.recommendError()?.code).toBe('compatibility_engine_timeout');
    expect(el.textContent).toContain('No pudimos completar la búsqueda');
    expect(el.textContent).toContain('compatibility_engine_timeout');
    httpMock.verify();
  });

  it('should cancel outdated request and mark prior proposals stale when parameters change', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(AdvisorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();

    httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/profiles').flush({
      total: 1,
      families: [PROG_PROFILE.familia],
      profiles: [PROG_PROFILE],
    });
    fixture.detectChanges();

    // First response arrives
    comp.budgetControl.setValue('3500.00');
    comp.submitRecommendation();
    httpMock
      .expectOne('http://127.0.0.1:8000/api/v1/advisor/recommend')
      .flush(makeRecommendResponse());
    fixture.detectChanges();
    expect(comp.resultStale()).toBe(false);

    // Start second request, then change budget before it returns -> must cancel in-flight req!
    comp.budgetControl.setValue('4000.00');
    comp.onParamChanged();
    expect(comp.resultStale()).toBe(true);

    comp.submitRecommendation();
    const pendingReq = httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/recommend');
    expect(pendingReq.cancelled).toBe(false);

    comp.budgetControl.setValue('4200.00');
    comp.onParamChanged();
    expect(pendingReq.cancelled).toBe(true);
    expect(comp.resultStale()).toBe(true);

    // Stale proposals cannot be transferred to configurator
    const transferSvc = TestBed.inject(ConfiguratorDraftTransferService);
    comp.openInConfigurator(comp.result()!.proposals[0]);
    expect(transferSvc.peek()).toBeNull();
    httpMock.verify();
  });

  it('should transfer only IDs/roles/quantities to /configurador and trigger a fresh server evaluation', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const router = TestBed.inject(Router);
    const transferSvc = TestBed.inject(ConfiguratorDraftTransferService);
    const navSpy = vi.spyOn(router, 'navigate').mockResolvedValue(true);

    const advisorFixture = TestBed.createComponent(AdvisorPageComponent);
    const advisorComp = advisorFixture.componentInstance;
    advisorFixture.detectChanges();

    httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/profiles').flush({
      total: 1,
      families: [PROG_PROFILE.familia],
      profiles: [PROG_PROFILE],
    });
    advisorComp.budgetControl.setValue('3500.00');
    advisorComp.submitRecommendation();
    const recResp = makeRecommendResponse();
    httpMock.expectOne('http://127.0.0.1:8000/api/v1/advisor/recommend').flush(recResp);
    advisorFixture.detectChanges();

    // Transfer proposal #1
    advisorComp.openInConfigurator(recResp.proposals[0]);
    expect(navSpy).toHaveBeenCalledWith(['/configurador']);
    const staged = transferSvc.peek();
    expect(staged).not.toBeNull();
    expect(staged?.items).toEqual(recResp.proposals[0].selection_items);
    expect(staged?.budgetPen).toBe('3500.00');

    // Now mount ConfiguratorPageComponent -> consumes transfer & triggers FRESH POST /evaluate
    const cfgFixture = TestBed.createComponent(ConfiguratorPageComponent);
    const cfgComp = cfgFixture.componentInstance;
    cfgFixture.detectChanges();

    httpMock
      .expectOne((r) => r.url.includes('/api/v1/catalog/products'))
      .flush({
        items: [],
        pagination: {
          page: 1,
          page_size: 8,
          total_items: 0,
          total_pages: 1,
          has_next: false,
          has_prev: false,
        },
        sort: 'price_asc',
        moneda_referencia: 'PEN',
      });

    const evalReq = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    expect(evalReq.request.body).toEqual({
      items: recResp.proposals[0].selection_items,
      budget_pen: '3500.00',
    });

    // Server returns updated authoritative price (e.g., 3499.00 instead of advisor's 3443.00)
    const serverUpdatedEval = {
      ...recResp.proposals[0].evaluation,
      pricing: {
        ...recResp.proposals[0].evaluation.pricing,
        subtotal_pen: '3499.00',
        total_pen: '3499.00',
        budget_delta_pen: '1.00',
      },
    };
    evalReq.flush(serverUpdatedEval);

    await cfgFixture.whenStable();
    cfgFixture.detectChanges();

    expect(transferSvc.peek()).toBeNull();
    expect(cfgComp.selectedItems().length).toBe(3);
    expect(cfgComp.evaluation()?.pricing.total_pen).toBe('3499.00');
    expect((cfgFixture.nativeElement as HTMLElement).textContent).toContain('PEN 3499.00');
    httpMock.verify();
  });
});
