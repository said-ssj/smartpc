import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import type {
  ProductDetailResponse,
  ProductImage,
  PublicTechnicalAttribute,
} from '../../../models/catalog.model';
import { CatalogApiService } from '../../../services/catalog-api.service';
import { StatusBadgeComponent } from '../../../shared/components/status-badge/status-badge.component';

type DetailLoadState = 'loading' | 'ready' | 'not_found' | 'unconfigured' | 'error';

@Component({
  selector: 'app-product-detail',
  imports: [RouterLink, StatusBadgeComponent],
  templateUrl: './product-detail.component.html',
  styleUrl: './product-detail.component.scss',
})
export class ProductDetailComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(CatalogApiService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly state = signal<DetailLoadState>('loading');
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly product = signal<ProductDetailResponse | null>(null);
  protected readonly selectedImageIndex = signal(0);
  protected readonly brokenImageIds = signal<ReadonlySet<string>>(new Set());

  protected readonly activeImage = computed<ProductImage | null>(() => {
    const prod = this.product();
    if (!prod || prod.galeria.length === 0) {
      return null;
    }
    const idx = this.selectedImageIndex();
    return prod.galeria[idx] ?? prod.galeria[0] ?? null;
  });

  ngOnInit(): void {
    this.route.paramMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => {
      const identifier = params.get('identifier');
      if (!identifier) {
        this.state.set('not_found');
        return;
      }
      this.loadProduct(identifier);
    });
  }

  protected loadProduct(identifier: string): void {
    this.state.set('loading');
    this.errorMessage.set(null);
    this.selectedImageIndex.set(0);
    this.brokenImageIds.set(new Set());

    this.api
      .getProductDetail(identifier)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (detail) => {
          this.product.set(detail);
          this.state.set('ready');
        },
        error: (err: unknown) => this.handleError(err),
      });
  }

  protected selectImage(index: number): void {
    this.selectedImageIndex.set(index);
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

  protected formatAttributeValue(attr: PublicTechnicalAttribute): string {
    if (typeof attr.valor_normalizado === 'boolean') {
      return attr.valor_normalizado ? 'Sí' : 'No';
    }
    const valueText = String(attr.valor_normalizado);
    return attr.unidad_normalizada ? `${valueText} ${attr.unidad_normalizada}` : valueText;
  }

  private handleError(err: unknown): void {
    this.product.set(null);
    if (err instanceof HttpErrorResponse) {
      const apiCode = err.error?.error?.code as string | undefined;
      const apiMsg = err.error?.error?.message as string | undefined;
      if (err.status === 404) {
        this.state.set('not_found');
        this.errorMessage.set(apiMsg ?? 'No se encontró el producto solicitado.');
        return;
      }
      if (err.status === 503 && apiCode === 'service_not_configured') {
        this.state.set('unconfigured');
        this.errorMessage.set(
          'El backend todavía no tiene DATABASE_URL configurada para consultar smartpc.'
        );
        return;
      }
      this.state.set('error');
      this.errorMessage.set(apiMsg ?? 'Error al cargar el detalle del producto.');
      return;
    }
    this.state.set('error');
    this.errorMessage.set('Error inesperado al consultar el detalle del producto.');
  }
}
