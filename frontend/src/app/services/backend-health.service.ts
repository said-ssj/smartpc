import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../core/config/api.token';
import type { BackendHealthResponse } from '../models/health.model';

@Injectable({
  providedIn: 'root',
})
export class BackendHealthService {
  private readonly http = inject(HttpClient);
  private readonly apiBaseUrl = inject(API_BASE_URL);

  getHealthEndpointUrl(): string {
    const normalizedBase = this.apiBaseUrl.replace(/\/+$/, '');
    return `${normalizedBase}/api/v1/health`;
  }

  checkHealth(): Observable<BackendHealthResponse> {
    return this.http.get<BackendHealthResponse>(this.getHealthEndpointUrl());
  }
}
