import { HttpErrorResponse } from '@angular/common/http';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { forkJoin, Subscription } from 'rxjs';
import type {
  BrandSummary,
  CatalogQueryParams,
  CatalogSortOption,
  CategorySummary,
  ComponentRole,
  PaginationMeta,
  ProductListItem,
  TechnicalFilterFacet,
} from '../../../models/catalog.model';
import { CatalogApiService } from '../../../services/catalog-api.service';
import { StatusBadgeComponent } from '../../../shared/components/status-badge/status-badge.component';

type CatalogLoadState = 'loading' | 'ready' | 'unconfigured' | 'error';

const COMPONENT_ROLES: readonly { value: ComponentRole; label: string }[] = [
  { value: 'CPU', label: 'Procesador (CPU)' },
  { value: 'PLACA', label: 'Placa madre (PLACA)' },
  { value: 'RAM', label: 'Memoria RAM (RAM)' },
  { value: 'ALMACENAMIENTO', label: 'Almacenamiento' },
  { value: 'GPU', label: 'Tarjeta gráfica (GPU)' },
  { value: 'FUENTE', label: 'Fuente de poder (FUENTE)' },
  { value: 'GABINETE', label: 'Gabinete (GABINETE)' },
];

@Component({
  selector: 'app-catalog-list',
  imports: [ReactiveFormsModule, RouterLink, StatusBadgeComponent],
  templateUrl: './catalog-list.component.html',
  styleUrl: './catalog-list.component.scss',
})
export class CatalogListComponent implements OnInit {
  private readonly api = inject(CatalogApiService);
  private readonly fb = inject(FormBuilder);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly roles = COMPONENT_ROLES;
  protected readonly state = signal<CatalogLoadState>('loading');
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly validationNotice = signal<string | null>(null);

  protected readonly categories = signal<readonly CategorySummary[]>([]);
  protected readonly brands = signal<readonly BrandSummary[]>([]);
  protected readonly facets = signal<readonly TechnicalFilterFacet[]>([]);
  protected readonly products = signal<readonly ProductListItem[]>([]);
  protected readonly pagination = signal<PaginationMeta>({
    page: 1,
    page_size: 12,
    total_items: 0,
    total_pages: 0,
    has_next: false,
    has_prev: false,
  });

  protected readonly brokenImageIds = signal<ReadonlySet<string>>(new Set());

  // Typed technical filter selections keyed by attribute code
  protected readonly selectedTextAttrs = signal<Record<string, string>>({});
  protected readonly selectedBoolAttrs = signal<Record<string, string>>({});
  protected readonly selectedMinAttrs = signal<Record<string, string>>({});
  protected readonly selectedMaxAttrs = signal<Record<string, string>>({});

  protected readonly filterForm = this.fb.nonNullable.group({
    q: [''],
    scope: ['all'],
    role: [''],
    category: [''],
    brand: [''],
    min_price: ['0'],
    max_price: ['10000'],
    sort: ['random' as CatalogSortOption],
  });

  private currentPage = 1;
  protected readonly pageSize = signal(12);
  private readonly randomSeed = Math.floor(Math.random() * 2147483647);
  private productsSub?: Subscription;

  protected changePageSize(value: string): void {
    const size = Number(value);
    if (![12, 24, 48].includes(size)) return;
    this.pageSize.set(size);
    this.fetchProducts(1);
  }

  protected changePrice(bound: 'min_price' | 'max_price', value: string): void {
    const min = Number(this.filterForm.controls.min_price.value);
    const max = Number(this.filterForm.controls.max_price.value);
    this.filterForm.controls[bound].setValue(
      String(bound === 'min_price' ? Math.min(Number(value), max) : Math.max(Number(value), min)),
    );
  }

  ngOnInit(): void {
    this.loadInitialData();
  }

  protected loadInitialData(): void {
    this.state.set('loading');
    this.errorMessage.set(null);

    forkJoin({
      categories: this.api.getCategories(),
      brands: this.api.getBrands(),
      products: this.api.listProducts(this.buildQueryParams(1)),
    })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ categories, brands, products }) => {
          this.categories.set(categories.items);
          this.brands.set(brands.items);
          this.products.set(products.items);
          this.pagination.set(products.pagination);
          this.currentPage = products.pagination.page;
          this.state.set('ready');
        },
        error: (err: unknown) => this.handleApiError(err),
      });
  }

  protected onCategoryChange(): void {
    const selectedCategory = this.filterForm.controls.category.value;
    this.filterForm.controls.brand.setValue('');
    this.clearTechnicalSelections();

    this.api
      .getBrands(selectedCategory || null)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => this.brands.set(res.items),
        error: () => {
          /* Keep previous brands if secondary call fails; primary products query reports errors */
        },
      });

    if (selectedCategory) {
      this.api
        .getTechnicalFilters(selectedCategory)
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe({
          next: (res) => this.facets.set(res.facets),
          error: () => this.facets.set([]),
        });
    } else {
      this.facets.set([]);
    }

    this.applyFilters();
  }

  protected applyFilters(): void {
    this.validationNotice.set(null);
    const { min_price, max_price } = this.filterForm.getRawValue();
    if (min_price.trim() && max_price.trim()) {
      const minVal = Number(min_price);
      const maxVal = Number(max_price);
      if (!Number.isNaN(minVal) && !Number.isNaN(maxVal) && minVal > maxVal) {
        this.validationNotice.set('El precio mínimo no puede ser mayor que el precio máximo.');
        return;
      }
    }
    this.fetchProducts(1);
  }

  protected resetFilters(): void {
    this.filterForm.reset({
      q: '',
      scope: 'all',
      role: '',
      category: '',
      brand: '',
      min_price: '0',
      max_price: '10000',
      sort: 'random',
    });
    this.clearTechnicalSelections();
    this.facets.set([]);
    this.validationNotice.set(null);
    this.loadInitialData();
  }

  protected goToPage(targetPage: number): void {
    if (targetPage < 1 || targetPage > this.pagination().total_pages) {
      return;
    }
    this.fetchProducts(targetPage);
  }

  protected onTextFacetChange(code: string, value: string): void {
    this.selectedTextAttrs.update((curr) => ({ ...curr, [code]: value }));
    this.fetchProducts(1);
  }

  protected onBoolFacetChange(code: string, value: string): void {
    this.selectedBoolAttrs.update((curr) => ({ ...curr, [code]: value }));
    this.fetchProducts(1);
  }

  protected onMinFacetChange(code: string, value: string): void {
    this.selectedMinAttrs.update((curr) => ({ ...curr, [code]: value }));
  }

  protected onMaxFacetChange(code: string, value: string): void {
    this.selectedMaxAttrs.update((curr) => ({ ...curr, [code]: value }));
  }

  protected markImageBroken(imageId: string): void {
    this.brokenImageIds.update((prev) => {
      const next = new Set(prev);
      next.add(imageId);
      return next;
    });
  }

  protected isImageBroken(imageId: string): boolean {
    return this.brokenImageIds().has(imageId);
  }

  private clearTechnicalSelections(): void {
    this.selectedTextAttrs.set({});
    this.selectedBoolAttrs.set({});
    this.selectedMinAttrs.set({});
    this.selectedMaxAttrs.set({});
  }

  private fetchProducts(page: number): void {
    this.productsSub?.unsubscribe();
    this.state.set('loading');
    this.errorMessage.set(null);
    this.currentPage = page;

    this.productsSub = this.api
      .listProducts(this.buildQueryParams(page))
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (response) => {
          this.products.set(response.items);
          this.pagination.set(response.pagination);
          this.state.set('ready');
        },
        error: (err: unknown) => this.handleApiError(err),
      });
  }

  private buildQueryParams(page: number): CatalogQueryParams {
    const raw = this.filterForm.getRawValue();
    let onlyPc: boolean | null = null;
    if (raw.scope === 'pc') {
      onlyPc = true;
    } else if (raw.scope === 'peripherals') {
      onlyPc = false;
    }

    const attr_text = Object.entries(this.selectedTextAttrs())
      .filter(([, val]) => val.trim().length > 0)
      .map(([code, val]) => `${code}:${val.trim()}`);

    const attr_bool = Object.entries(this.selectedBoolAttrs())
      .filter(([, val]) => val === 'true' || val === 'false')
      .map(([code, val]) => `${code}:${val}`);

    const attr_min = Object.entries(this.selectedMinAttrs())
      .filter(([, val]) => val.trim().length > 0)
      .map(([code, val]) => `${code}:${val.trim()}`);

    const attr_max = Object.entries(this.selectedMaxAttrs())
      .filter(([, val]) => val.trim().length > 0)
      .map(([code, val]) => `${code}:${val.trim()}`);

    return {
      q: raw.q.trim() || null,
      category: raw.category || null,
      brand: raw.brand || null,
      role: (raw.role || null) as ComponentRole | null,
      only_pc_components: onlyPc,
      min_price: raw.min_price.trim() || null,
      max_price: raw.max_price.trim() || null,
      attr_text,
      attr_bool,
      attr_min,
      attr_max,
      sort: raw.sort,
      ...(raw.sort === 'random' ? { seed: this.randomSeed } : {}),
      page,
      page_size: this.pageSize(),
    };
  }

  private handleApiError(err: unknown): void {
    if (err instanceof HttpErrorResponse) {
      const apiCode = err.error?.error?.code as string | undefined;
      const apiMsg = err.error?.error?.message as string | undefined;
      if (err.status === 503 && apiCode === 'service_not_configured') {
        this.state.set('unconfigured');
        this.errorMessage.set(
          'El backend FastAPI está operativo, pero todavía no tiene DATABASE_URL configurada para leer el esquema privado smartpc.',
        );
        return;
      }
      this.state.set('error');
      this.errorMessage.set(
        apiMsg ??
          'No se pudo cargar el catálogo desde el backend. Verifica que FastAPI esté ejecutándose en el puerto 8000.',
      );
      return;
    }
    this.state.set('error');
    this.errorMessage.set('Error inesperado al consultar el catálogo.');
  }
}
