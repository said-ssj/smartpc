import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../core/config/api.token';
import type {
  AdvisorProfilesResponse,
  AdvisorRecommendRequest,
  AdvisorRecommendResponse,
} from '../models/advisor.model';

@Injectable({
  providedIn: 'root',
})
export class AdvisorApiService {
  private readonly http = inject(HttpClient);
  private readonly apiBaseUrl = inject(API_BASE_URL);

  private advisorUrl(path: string): string {
    const normalizedBase = this.apiBaseUrl.replace(/\/+$/, '');
    return `${normalizedBase}/api/v1/advisor${path}`;
  }

  getProfiles(): Observable<AdvisorProfilesResponse> {
    return this.http.get<AdvisorProfilesResponse>(this.advisorUrl('/profiles'));
  }

  recommend(request: AdvisorRecommendRequest): Observable<AdvisorRecommendResponse> {
    return this.http.post<AdvisorRecommendResponse>(this.advisorUrl('/recommend'), request);
  }
}
