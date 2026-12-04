import { HttpClient, HttpContext, HttpContextToken, HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, catchError, finalize, map, of, shareReplay, switchMap, tap, throwError } from 'rxjs';
import { API_BASE_URL } from '../core/config/api.token';

export interface AccountUser {
  readonly id: string;
  readonly email: string | null;
  readonly is_admin?: boolean;
}
export interface AccountSession { readonly user: AccountUser | null; readonly message?: string | null; }
const RETRIED = new HttpContextToken<boolean>(() => false);

@Injectable({ providedIn: 'root' })
export class AccountService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);
  readonly user = signal<AccountUser | null>(null);
  private refreshing: Observable<AccountSession> | null = null;
  private loaded = false;

  restore(): Observable<AccountUser | null> {
    if (this.loaded) return of(this.user());
    return this.http.get<AccountSession>(`${this.base}/api/v1/auth/session`).pipe(
      catchError((err: HttpErrorResponse) => err.status === 401 ? this.refresh() : throwError(() => err)),
      tap(s => { this.user.set(s.user); this.loaded = true; }),
      map(s => s.user),
      catchError((err: HttpErrorResponse) => {
        if (err.status !== 401) return throwError(() => err);
        this.user.set(null); this.loaded = true; return of(null);
      }),
    );
  }

  login(email: string, password: string, register = false): Observable<AccountSession> {
    return this.http.post<AccountSession>(`${this.base}/api/v1/auth/${register ? 'register' : 'login'}`, { email, password }).pipe(
      tap(s => { this.user.set(s.user); this.loaded = true; }),
    );
  }

  confirmEmail(code: string): Observable<AccountSession> {
    return this.http.post<AccountSession>(`${this.base}/api/v1/auth/confirm`, { auth_code: code }).pipe(
      tap(s => { this.user.set(s.user); this.loaded = true; }),
    );
  }

  refresh(): Observable<AccountSession> {
    if (!this.refreshing) {
      this.refreshing = this.http.post<AccountSession>(`${this.base}/api/v1/auth/refresh`, {}).pipe(
        tap(s => this.user.set(s.user)),
        catchError((err: HttpErrorResponse) => { if (err.status === 401) this.user.set(null); return throwError(() => err); }),
        finalize(() => { this.refreshing = null; }), shareReplay({ bufferSize: 1, refCount: false }),
      );
    }
    return this.refreshing;
  }

  logout(): Observable<AccountSession> {
    return this.http.post<AccountSession>(`${this.base}/api/v1/auth/logout`, {}).pipe(
      tap(() => { this.user.set(null); this.loaded = true; }),
    );
  }
}

export const accountInterceptor: HttpInterceptorFn = (request, next) => {
  const base = inject(API_BASE_URL);
  const isApi = request.url.startsWith(`${base}/api/v1/`);
  if (!isApi) return next(request);
  const account = inject(AccountService);
  const req = request.clone({ withCredentials: true, setHeaders: { 'X-SmartPC-Request': '1' } });
  return next(req).pipe(catchError((err: HttpErrorResponse) => {
    if (err.status !== 401 || req.context.get(RETRIED) || req.url.includes('/auth/')) return throwError(() => err);
    return account.refresh().pipe(switchMap(() => next(req.clone({ context: new HttpContext().set(RETRIED, true) }))));
  }));
};
