import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../core/config/api.token';
import type {
  ComponentRole,
  CatalogSortOption,
  ProductListResponse,
} from '../models/catalog.model';
import type {
  ConfiguratorEvaluateRequest,
  ConfiguratorEvaluateResponse,
} from '../models/configurator.model';

@Injectable({
  providedIn: 'root',
})
export class ConfiguratorApiService {
  private readonly http = inject(HttpClient);
  private readonly apiBaseUrl = inject(API_BASE_URL);

  candidates(
    request: ConfiguratorEvaluateRequest & {
      role: ComponentRole;
      q: string;
      sort: CatalogSortOption;
      page: number;
      page_size: number;
    },
  ): Observable<ProductListResponse & { hidden_incompatible_count: number }> {
    return this.http.post<ProductListResponse & { hidden_incompatible_count: number }>(
      `${this.apiBaseUrl.replace(/\/+$/, '')}/api/v1/configurator/candidates`,
      request,
    );
  }

  evaluate(request: ConfiguratorEvaluateRequest): Observable<ConfiguratorEvaluateResponse> {
    const normalizedBase = this.apiBaseUrl.replace(/\/+$/, '');
    return this.http.post<ConfiguratorEvaluateResponse>(
      `${normalizedBase}/api/v1/configurator/evaluate`,
      request,
    );
  }
}
