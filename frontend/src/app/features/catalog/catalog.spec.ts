import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { routes } from '../../app.routes';
import { API_BASE_URL } from '../../core/config/api.token';
import { CatalogListComponent } from './catalog-list/catalog-list.component';
import { ProductDetailComponent } from './product-detail/product-detail.component';

describe('SmartPC Catalog UI (Phase 3)', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CatalogListComponent, ProductDetailComponent],
      providers: [
        provideRouter(routes),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: 'http://127.0.0.1:8000' },
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: of(convertToParamMap({ identifier: 'fixture-cpu-slug' })),
          },
        },
      ],
    }).compileComponents();
  });

  it('should render products, PEN prices, and review badges from FastAPI', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(CatalogListComponent);
    fixture.detectChanges();

    httpMock.expectOne('http://127.0.0.1:8000/api/v1/catalog/categories').flush({
      total: 1,
      items: [
        {
          id: '10000000-0000-4000-8000-000000000001',
          parent_id: null,
          nombre: 'Procesadores',
          slug: 'procesadores',
          acronimo: null,
          posicion: 1,
          rol_configurador: 'CPU',
          es_componente_pc: true,
          familia_tecnica: 'cpu',
          productos_activos: 1,
        },
      ],
    });
    httpMock.expectOne('http://127.0.0.1:8000/api/v1/catalog/brands').flush({
      total: 1,
      items: [
        {
          id: '20000000-0000-4000-8000-000000000001',
          nombre: 'FixtureBrand',
          slug: 'fixture-brand',
          logo_url: null,
          descripcion: null,
          productos_activos: 1,
        },
      ],
    });
    httpMock
      .expectOne(
        (req) =>
          req.url.endsWith('/catalog/products') &&
          req.params.get('sort') === 'random' &&
          req.params.get('page_size') === '12',
      )
      .flush({
        items: [
          {
            id: '40000000-0000-4000-8000-000000000001',
            sku: 'FIX-01',
            nombre: 'Fixture CPU Model',
            slug: 'fixture-cpu-slug',
            precio_base: '1299.95',
            moneda_referencia: 'PEN',
            categoria: {
              id: '10000000-0000-4000-8000-000000000001',
              nombre: 'Procesadores',
              slug: 'procesadores',
              rol_configurador: 'CPU',
              es_componente_pc: true,
              familia_tecnica: 'cpu',
            },
            marca: {
              id: '20000000-0000-4000-8000-000000000001',
              nombre: 'FixtureBrand',
              slug: 'fixture-brand',
            },
            imagen_principal: null,
            tiene_ficha_tecnica: true,
            estado_revision_tecnica: 'POR_VERIFICAR',
          },
        ],
        pagination: {
          page: 1,
          page_size: 12,
          total_items: 1,
          total_pages: 1,
          has_next: false,
          has_prev: false,
        },
        sort: 'name_asc',
        moneda_referencia: 'PEN',
      });

    await fixture.whenStable();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Fixture CPU Model');
    expect(el.textContent).toContain('PEN 1299.95');
    expect(el.textContent).toContain('Por verificar');
    httpMock.verify();
  });

  it('keeps the random seed across 12/24/48 results and cancels obsolete page requests', () => {
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(CatalogListComponent);
    fixture.detectChanges();
    http.expectOne((r) => r.url.endsWith('/categories')).flush({ items: [] });
    http.expectOne((r) => r.url.endsWith('/brands')).flush({ items: [] });
    const initial = http.expectOne((r) => r.url.endsWith('/products'));
    const seed = initial.request.params.get('seed');
    const empty = {
      items: [],
      pagination: {
        page: 1,
        page_size: 12,
        total_items: 0,
        total_pages: 0,
        has_next: false,
        has_prev: false,
      },
      sort: 'random',
    };
    initial.flush(empty);
    const comp = fixture.componentInstance;
    comp['changePageSize']('24');
    const page24 = http.expectOne((r) => r.url.endsWith('/products'));
    expect(page24.request.params.get('page_size')).toBe('24');
    expect(page24.request.params.get('seed')).toBe(seed);
    comp['changePageSize']('48');
    expect(page24.cancelled).toBe(true);
    const page48 = http.expectOne((r) => r.url.endsWith('/products'));
    expect(page48.request.params.get('page_size')).toBe('48');
    expect(page48.request.params.get('page')).toBe('1');
    page48.flush(empty);
    comp['changePrice']('max_price', '2500');
    comp['applyFilters']();
    const price = http.expectOne((r) => r.url.endsWith('/products'));
    expect(price.request.params.get('max_price')).toBe('2500');
    price.flush(empty);
    http.verify();
  });

  it('should display explicit unconfigured state on HTTP 503 without fake fallback products', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(CatalogListComponent);
    fixture.detectChanges();

    httpMock
      .expectOne('http://127.0.0.1:8000/api/v1/catalog/categories')
      .flush(
        {
          error: { code: 'service_not_configured', message: 'Service database is not configured.' },
        },
        { status: 503, statusText: 'Service Unavailable' },
      );
    httpMock.match('http://127.0.0.1:8000/api/v1/catalog/brands');
    httpMock.match((req) => req.url.includes('/api/v1/catalog/products'));

    await fixture.whenStable();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Base de datos de catálogo aún no configurada');
    expect(el.querySelectorAll('.product-card').length).toBe(0);
  });

  it('should render incomplete technical sheet honestly and flag unavailable gallery images', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ProductDetailComponent);
    fixture.detectChanges();

    httpMock.expectOne('http://127.0.0.1:8000/api/v1/catalog/products/fixture-cpu-slug').flush({
      id: '40000000-0000-4000-8000-000000000002',
      sku: 'FIX-PERIPH',
      nombre: 'Fixture Peripheral Keyboard',
      slug: 'fixture-cpu-slug',
      descripcion: 'Periférico sin ficha técnica EAV.',
      precio_base: '180.00',
      moneda_referencia: 'PEN',
      categoria: {
        id: '10000000-0000-4000-8000-000000000002',
        nombre: 'Teclados',
        slug: 'teclados',
        rol_configurador: null,
        es_componente_pc: false,
        familia_tecnica: 'keyboard',
      },
      marca: null,
      tipo_codigo: 'HARDWARE',
      galeria: [
        {
          id: '50000000-0000-4000-8000-000000000001',
          url: 'https://rasudbiaxwyoojxxdutz.supabase.co/storage/v1/object/public/productos/a.webp',
          texto_alternativo: 'Teclado',
          posicion: 0,
          principal: true,
          origen_url: 'SUPABASE_ORIGEN_RYA',
          requiere_revision_url: true,
          aviso_url: 'Imagen referenciada al almacenamiento de origen RYA.',
        },
      ],
      ficha_tecnica: {
        estado_revision: 'SIN_FICHA',
        origen_datos: 'SIN_DATOS',
        completa: false,
        aviso_procedencia:
          'Este producto aún no cuenta con especificaciones técnicas públicas registradas.',
        total_atributos: 0,
        atributos: [],
      },
    });

    await fixture.whenStable();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Fixture Peripheral Keyboard');
    expect(el.textContent).toContain('Sin ficha técnica');
    expect(el.textContent).toContain('No se completan campos con valores estimados ni inventados');

    // Simulate broken remote RYA Storage image load error
    const img = el.querySelector('.gallery__stage img') as HTMLImageElement;
    expect(img).toBeTruthy();
    img.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(el.textContent).toContain('Enlace de imagen no disponible');
    expect(el.textContent).toContain('SUPABASE_ORIGEN_RYA');
    httpMock.verify();
  });
});
