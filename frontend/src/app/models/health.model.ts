export type SubsystemState =
  | 'ready'
  | 'pending_configuration'
  | 'available'
  | 'unavailable';

export interface SubsystemHealth {
  readonly configured: boolean;
  readonly status: SubsystemState;
  readonly detail: string;
}

export interface BackendHealthResponse {
  readonly status: 'ok' | 'degraded';
  readonly service: string;
  readonly version: string;
  readonly environment: string;
  readonly timestamp: string;
  readonly subsystems: Readonly<Record<string, SubsystemHealth>>;
}
