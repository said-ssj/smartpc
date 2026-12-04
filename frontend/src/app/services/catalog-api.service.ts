import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../core/config/api.token';
import type {
  BrandListResponse,
  CatalogQueryParams,
  CategoryListResponse,
  ProductDetailResponse,
  ProductListResponse,
  TechnicalFiltersResponse,
} from '../models/catalog.model';

@Injectable({
  providedIn: 'root',
})
export class CatalogApiService {
  private readonly http = inject(HttpClient);
  private readonly apiBaseUrl = inject(API_BASE_URL);

  private catalogUrl(path: string): string {
    const normalizedBase = this.apiBaseUrl.replace(/\/+$/, '');
    return `${normalizedBase}/api/v1/catalog${path}`;
  }

  getCategories(): Observable<CategoryListResponse> {
    return this.http.get<CategoryListResponse>(this.catalogUrl('/categories'));
  }

  getBrands(category?: string | null): Observable<BrandListResponse> {
    let params = new HttpParams();
    if (category && category.trim()) {
      params = params.set('category', category.trim());
    }
    return this.http.get<BrandListResponse>(this.catalogUrl('/brands'), { params });
  }

  getTechnicalFilters(category?: string | null): Observable<TechnicalFiltersResponse> {
    let params = new HttpParams();
    if (category && category.trim()) {
      params = params.set('category', category.trim());
    }
    return this.http.get<TechnicalFiltersResponse>(this.catalogUrl('/filters'), { params });
  }

  listProducts(query: CatalogQueryParams): Observable<ProductListResponse> {
    let params = new HttpParams();

    if (query.q && query.q.trim()) {
      params = params.set('q', query.q.trim());
    }
    if (query.category && query.category.trim()) {
      params = params.set('category', query.category.trim());
    }
    if (query.brand && query.brand.trim()) {
      params = params.set('brand', query.brand.trim());
    }
    if (query.role) {
      params = params.set('role', query.role);
    }
    if (query.only_pc_components !== null && query.only_pc_components !== undefined) {
      params = params.set('only_pc_components', String(query.only_pc_components));
    }
    if (query.min_price && query.min_price.trim()) {
      params = params.set('min_price', query.min_price.trim());
    }
    if (query.max_price && query.max_price.trim()) {
      params = params.set('max_price', query.max_price.trim());
    }
    if (query.sort) {
      params = params.set('sort', query.sort);
    }
    if (query.seed !== undefined) params = params.set('seed', String(query.seed));
    if (query.page) {
      params = params.set('page', String(query.page));
    }
    if (query.page_size) {
      params = params.set('page_size', String(query.page_size));
    }

    for (const pair of query.attr_text ?? []) {
      params = params.append('attr_text', pair);
    }
    for (const pair of query.attr_bool ?? []) {
      params = params.append('attr_bool', pair);
    }
    for (const pair of query.attr_min ?? []) {
      params = params.append('attr_min', pair);
    }
    for (const pair of query.attr_max ?? []) {
      params = params.append('attr_max', pair);
    }

    return this.http.get<ProductListResponse>(this.catalogUrl('/products'), { params });
  }

  getProductDetail(identifier: string): Observable<ProductDetailResponse> {
    return this.http.get<ProductDetailResponse>(
      this.catalogUrl(`/products/${encodeURIComponent(identifier)}`),
    );
  }
}
