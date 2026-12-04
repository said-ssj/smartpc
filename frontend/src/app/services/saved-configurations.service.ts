import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { API_BASE_URL } from '../core/config/api.token';
import { ConfiguratorEvaluateRequest } from '../models/configurator.model';

export interface SavedConfiguration {
  readonly id: string;
  readonly name: string;
  readonly selection: ConfiguratorEvaluateRequest;
  readonly created_at: string;
  readonly updated_at: string;
}

@Injectable({ providedIn: 'root' })
export class SavedConfigurationsService {
  private readonly http = inject(HttpClient);
  private readonly url = `${inject(API_BASE_URL)}/api/v1/configurations`;
  list(offset = 0) { return this.http.get<readonly SavedConfiguration[]>(this.url, { params: { offset } }); }
  save(name: string, selection: ConfiguratorEvaluateRequest, id?: string | null) {
    return id ? this.http.put<SavedConfiguration>(`${this.url}/${id}`, { name, selection }) : this.http.post<SavedConfiguration>(this.url, { name, selection });
  }
  update(config: SavedConfiguration, name: string) { return this.http.put<SavedConfiguration>(`${this.url}/${config.id}`, { name, selection: config.selection }); }
  remove(id: string) { return this.http.delete<void>(`${this.url}/${id}`); }
}
