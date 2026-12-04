import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { routes } from '../../app.routes';
import { API_BASE_URL } from '../../core/config/api.token';
import type {
  ComponentRole,
  ProductListItem,
  ProductListResponse,
} from '../../models/catalog.model';
import type { ConfiguratorEvaluateResponse } from '../../models/configurator.model';
import { ConfiguratorPageComponent } from './configurator-page/configurator-page.component';

function makeProduct(
  id: string,
  role: ComponentRole,
  nombre: string,
  precioBase: string,
): ProductListItem {
  return {
    id,
    sku: `SKU-${id.slice(-4)}`,
    nombre,
    slug: `slug-${id.slice(-4)}`,
    precio_base: precioBase,
    moneda_referencia: 'PEN',
    categoria: {
      id: `cat-${role}`,
      nombre: role,
      slug: role.toLowerCase(),
      rol_configurador: role,
      es_componente_pc: true,
      familia_tecnica: role.toLowerCase(),
    },
    marca: {
      id: 'brand-1',
      nombre: 'FixtureBrand',
      slug: 'fixture-brand',
    },
    imagen_principal: {
      id: `img-${id}`,
      url: 'https://example.invalid/missing.webp',
      texto_alternativo: nombre,
      posicion: 0,
      principal: true,
      origen_url: 'SUPABASE_ORIGEN_RYA',
      requiere_revision_url: true,
      aviso_url: null,
    },
    tiene_ficha_tecnica: true,
    estado_revision_tecnica: 'POR_VERIFICAR',
  };
}

function makeCatalogResponse(items: readonly ProductListItem[]): ProductListResponse {
  return {
    items,
    pagination: {
      page: 1,
      page_size: 8,
      total_items: items.length,
      total_pages: 1,
      has_next: false,
      has_prev: false,
    },
    sort: 'price_asc',
    moneda_referencia: 'PEN',
  };
}

function makeEvalResponse(
  overrides: Partial<ConfiguratorEvaluateResponse> = {},
): ConfiguratorEvaluateResponse {
  return {
    overall_status: 'POR_VERIFICAR',
    is_complete: false,
    completeness_note: 'Configuración parcial: faltan roles por seleccionar.',
    evaluation_scope: 'Evaluación declarativa sobre fichas comerciales.',
    engine_mode: 'janus',
    present_roles: ['CPU'],
    missing_roles: ['PLACA', 'RAM', 'ALMACENAMIENTO', 'GPU', 'FUENTE', 'GABINETE'],
    omitted_rules: ['CPU_BOARD_SOCKET'],
    selected_items: [],
    pricing: {
      currency: 'PEN',
      subtotal_pen: '899.00',
      total_pen: '899.00',
      total_units: 1,
      budget_pen: null,
      within_budget: null,
      budget_delta_pen: null,
      budget_excess_pen: null,
    },
    rules: [
      {
        rule_code: 'CPU_COOLER_INCLUDED',
        status: 'POR_VERIFICAR',
        logical_conclusion: 'COMPATIBLE',
        evidence_quality: 'COMERCIAL_POR_VERIFICAR',
        component_ids: ['cpu-1'],
        roles: ['CPU'],
        explanation: 'El procesador declara incluir disipador de fábrica.',
        conditions: [],
        missing_data: [],
      },
    ],
    conditions: [],
    missing_data: [],
    limitations: [
      'Las fichas técnicas del lote actual provienen del catálogo comercial y permanecen en POR_VERIFICAR.',
    ],
    ...overrides,
  };
}

describe('SmartPC Configurator UI (Phase 4C)', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ConfiguratorPageComponent],
      providers: [
        provideRouter(routes),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: 'http://127.0.0.1:8000' },
      ],
    }).compileComponents();
  });

  it('requests eligible candidates for the current selection and discards them when selection changes', () => {
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ConfiguratorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();
    http.expectOne((r) => r.url.includes('/catalog/products')).flush(makeCatalogResponse([]));
    const board = makeProduct('board-am4', 'PLACA', 'AM4 board', '329.00');
    comp.openRoleSelector('PLACA');
    http.expectOne((r) => r.url.includes('/catalog/products')).flush(makeCatalogResponse([board]));
    comp.selectProduct(board);
    http.expectOne((r) => r.url.endsWith('/evaluate')).flush(makeEvalResponse());
    comp.openRoleSelector('CPU');
    const pending = http.expectOne((r) => r.url.endsWith('/candidates'));
    expect(pending.request.body.items).toEqual([
      { product_id: 'board-am4', role: 'PLACA', quantity: 1 },
    ]);
    comp.removeItem(board.id);
    expect(pending.cancelled).toBe(true);
    http.expectOne((r) => r.url.endsWith('/evaluate')).flush(makeEvalResponse());
    expect(comp.selectorProducts()).toEqual([]);
    comp.openRoleSelector('CPU');
    http.expectOne((r) => r.url.includes('/catalog/products')).flush(makeCatalogResponse([]));
    http.verify();
  });

  it('should select, replace, remove components and display POR_VERIFICAR without fake green certification', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ConfiguratorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();

    const cpu1 = makeProduct(
      '10000000-0000-4000-8000-000000000001',
      'CPU',
      'Ryzen 5 7600',
      '899.00',
    );
    const cpu2 = makeProduct(
      '10000000-0000-4000-8000-000000000002',
      'CPU',
      'Core i5-14400F',
      '799.00',
    );

    httpMock
      .expectOne(
        'http://127.0.0.1:8000/api/v1/catalog/products?role=CPU&only_pc_components=true&sort=price_asc&page=1&page_size=8',
      )
      .flush(makeCatalogResponse([cpu1, cpu2]));

    await fixture.whenStable();
    fixture.detectChanges();

    // Select CPU 1
    comp.selectProduct(cpu1);
    const evalReq1 = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    expect(evalReq1.request.body).toEqual({
      items: [{ product_id: cpu1.id, role: 'CPU', quantity: 1 }],
    });
    evalReq1.flush(makeEvalResponse());
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Ryzen 5 7600');
    expect(el.textContent).toContain('PEN 899.00');
    expect(el.textContent).toContain('Revisión técnica pendiente');
    expect(el.textContent).not.toContain('✓ Compatibilidad verificada');

    // Replace CPU 1 with CPU 2 (single-slot role replacement)
    comp.selectProduct(cpu2);
    expect(comp.itemsForRole('CPU').length).toBe(1);
    expect(comp.itemsForRole('CPU')[0].product.id).toBe(cpu2.id);

    const evalReq2 = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    expect(evalReq2.request.body).toEqual({
      items: [{ product_id: cpu2.id, role: 'CPU', quantity: 1 }],
    });
    evalReq2.flush(
      makeEvalResponse({
        pricing: {
          currency: 'PEN',
          subtotal_pen: '799.00',
          total_pen: '799.00',
          total_units: 1,
          budget_pen: null,
          within_budget: null,
          budget_delta_pen: null,
          budget_excess_pen: null,
        },
      }),
    );
    fixture.detectChanges();
    expect(el.textContent).toContain('PEN 799.00');

    // Remove CPU 2
    comp.removeItem(cpu2.id);
    expect(comp.selectedItems().length).toBe(0);
    const evalReq3 = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    expect(evalReq3.request.body).toEqual({ items: [] });
    evalReq3.flush(
      makeEvalResponse({
        present_roles: [],
        missing_roles: ['CPU', 'PLACA', 'RAM', 'ALMACENAMIENTO', 'GPU', 'FUENTE', 'GABINETE'],
        pricing: {
          currency: 'PEN',
          subtotal_pen: '0.00',
          total_pen: '0.00',
          total_units: 0,
          budget_pen: null,
          within_budget: null,
          budget_delta_pen: null,
          budget_excess_pen: null,
        },
      }),
    );
    httpMock.verify();
  });

  it('should enforce RAM 4-kit limit and display kit metadata from server', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ConfiguratorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();

    httpMock
      .expectOne((r) => r.url.includes('/api/v1/catalog/products'))
      .flush(makeCatalogResponse([]));

    const ramKit = makeProduct(
      '20000000-0000-4000-8000-000000000001',
      'RAM',
      'Corsair DDR5 32GB (2x16GB)',
      '549.00',
    );
    comp.openRoleSelector('RAM');
    httpMock
      .expectOne(
        (r) => r.url.includes('/api/v1/catalog/products') && r.params.get('role') === 'RAM',
      )
      .flush(makeCatalogResponse([ramKit]));

    comp.selectProduct(ramKit);
    httpMock
      .expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate')
      .flush(makeEvalResponse());

    comp.updateQuantity(ramKit.id, 1); // qty = 2 kits
    const req2 = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    expect(req2.request.body).toEqual({
      items: [{ product_id: ramKit.id, role: 'RAM', quantity: 2 }],
    });
    req2.flush(
      makeEvalResponse({
        selected_items: [
          {
            product_id: ramKit.id,
            role: 'RAM',
            quantity: 2,
            sku: ramKit.sku,
            nombre: ramKit.nombre,
            slug: ramKit.slug,
            marca_nombre: 'Corsair',
            imagen_principal_url: null,
            imagen_origen_url: null,
            unit_price_pen: '549.00',
            subtotal_pen: '1098.00',
            moneda_referencia: 'PEN',
            review_status: 'POR_VERIFICAR',
            ram_kit_metadata: {
              modules_per_kit: 2,
              kit_capacity_gb: '32',
              total_modules: 4,
              total_capacity_gb: '64',
              limitation_note: null,
            },
          },
        ],
        pricing: {
          currency: 'PEN',
          subtotal_pen: '1098.00',
          total_pen: '1098.00',
          total_units: 2,
          budget_pen: null,
          within_budget: null,
          budget_delta_pen: null,
          budget_excess_pen: null,
        },
      }),
    );

    // Increase to 4 kits, then attempt 5th kit -> blocked locally with clear notice
    comp.updateQuantity(ramKit.id, 1);
    httpMock
      .expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate')
      .flush(makeEvalResponse());
    comp.updateQuantity(ramKit.id, 1);
    httpMock
      .expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate')
      .flush(makeEvalResponse());
    expect(comp.roleTotalUnits('RAM')).toBe(4);

    comp.updateQuantity(ramKit.id, 1);
    expect(comp.roleTotalUnits('RAM')).toBe(4);
    expect(comp.selectionNotice()).toContain('máximo 4 kits');

    httpMock.verify();
  });

  it('should cancel outdated in-flight evaluation so stale response never overwrites newer selection', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ConfiguratorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();

    httpMock
      .expectOne((r) => r.url.includes('/api/v1/catalog/products'))
      .flush(makeCatalogResponse([]));

    const cpu1 = makeProduct('10000000-0000-4000-8000-000000000001', 'CPU', 'CPU Lenta', '700.00');
    const cpu2 = makeProduct('10000000-0000-4000-8000-000000000002', 'CPU', 'CPU Nueva', '950.00');

    // Trigger evaluation #1 (left pending)
    comp.selectProduct(cpu1);
    const slowReq1 = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    expect(slowReq1.cancelled).toBe(false);

    // Mutate selection BEFORE #1 finishes -> must cancel #1 and issue #2
    comp.selectProduct(cpu2);
    expect(slowReq1.cancelled).toBe(true);

    const freshReq2 = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    freshReq2.flush(
      makeEvalResponse({
        overall_status: 'INCOMPATIBLE',
        pricing: {
          currency: 'PEN',
          subtotal_pen: '950.00',
          total_pen: '950.00',
          total_units: 1,
          budget_pen: null,
          within_budget: null,
          budget_delta_pen: null,
          budget_excess_pen: null,
        },
        rules: [
          {
            rule_code: 'CPU_BOARD_SOCKET',
            status: 'INCOMPATIBLE',
            logical_conclusion: 'CONFLICTO',
            evidence_quality: 'COMERCIAL_POR_VERIFICAR',
            component_ids: [cpu2.id],
            roles: ['CPU', 'PLACA'],
            explanation: 'Incompatibilidad física de socket.',
            conditions: [],
            missing_data: [],
          },
        ],
      }),
    );

    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(comp.evaluation()?.overall_status).toBe('INCOMPATIBLE');
    expect(comp.evaluation()?.pricing.total_pen).toBe('950.00');
    expect(comp.evaluationStale()).toBe(false);
    expect(el.textContent).toContain('✕ Incompatibilidad detectada');
    expect(comp.roleHasConflict('CPU')).toBe(true);

    // A pending new selection must not retain red markers from the previous verdict.
    comp.selectProduct(cpu1);
    const nextReq = httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    fixture.detectChanges();
    expect(comp.roleHasConflict('CPU')).toBe(false);
    expect(el.querySelector('[data-role="CPU"]')?.classList.contains('role-card--conflict')).toBe(
      false,
    );
    nextReq.flush(makeEvalResponse());
    httpMock.verify();
  });

  it('should distinguish Prolog engine failure (503/504) from POR_VERIFICAR and avoid infinite retries', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ConfiguratorPageComponent);
    const comp = fixture.componentInstance;
    fixture.detectChanges();

    httpMock
      .expectOne((r) => r.url.includes('/api/v1/catalog/products'))
      .flush(makeCatalogResponse([]));

    const cpu = makeProduct(
      '10000000-0000-4000-8000-000000000001',
      'CPU',
      'Ryzen 5 7600',
      '899.00',
    );
    comp.selectProduct(cpu);

    httpMock.expectOne('http://127.0.0.1:8000/api/v1/configurator/evaluate').flush(
      {
        error: {
          code: 'compatibility_engine_unavailable',
          message: 'El motor lógico SWI-Prolog no está disponible.',
        },
      },
      { status: 503, statusText: 'Service Unavailable' },
    );

    await fixture.whenStable();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(comp.evaluation()).toBeNull();
    expect(comp.evaluationError()?.code).toBe('compatibility_engine_unavailable');
    expect(el.textContent).toContain('No pudimos evaluar tu configuración.');
    expect(el.textContent).toContain('compatibility_engine_unavailable');
    expect(el.textContent).toContain('Reintentar evaluación');
    expect(el.textContent).not.toContain('✓ Compatibilidad verificada');

    // No automatic retry fired
    httpMock.expectNone('http://127.0.0.1:8000/api/v1/configurator/evaluate');
    httpMock.verify();
  });
});
