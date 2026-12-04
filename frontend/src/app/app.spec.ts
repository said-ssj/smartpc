import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { App } from './app';
import { routes } from './app.routes';
import { API_BASE_URL } from './core/config/api.token';
import { HomeComponent } from './features/home/home.component';
import { MainLayoutComponent } from './layouts/main-layout/main-layout.component';
import { AccountService } from './services/account.service';

describe('SmartPC Frontend Shell', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App, HomeComponent],
      providers: [
        provideRouter(routes),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: 'http://127.0.0.1:8000' },
      ],
    }).compileComponents();
  });

  it('should create the root application component', () => {
    const fixture = TestBed.createComponent(App);
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('shows the Administration link only while the session has the admin role', () => {
    const fixture = TestBed.createComponent(MainLayoutComponent);
    const http = TestBed.inject(HttpTestingController);
    const account = TestBed.inject(AccountService);
    const element = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
    expect(element.querySelector('a[href="/admin"]')).toBeNull();
    http.expectOne('http://127.0.0.1:8000/api/v1/auth/session').flush({
      user: { id: 'user', email: null, is_admin: false },
    });
    fixture.detectChanges();
    expect(element.querySelector('a[href="/admin"]')).toBeNull();
    account.user.set({ id: 'admin', email: null, is_admin: true });
    fixture.detectChanges();
    expect(element.querySelector('a[href="/admin"]')?.textContent?.trim()).toBe('Administración');
    account.user.set(null);
    fixture.detectChanges();
    expect(element.querySelector('a[href="/admin"]')).toBeNull();
    http.verify();
  });

  it('should render SmartPC title, catalog link without service status', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(HomeComponent);
    fixture.detectChanges();

    httpMock.expectNone('http://127.0.0.1:8000/api/v1/health');

    await fixture.whenStable();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('h1')?.textContent).toContain('SmartPC');
    expect(el.textContent).not.toContain('Estado de los servicios');
    expect(el.textContent).toContain('Explorar catálogo');
    httpMock.verify();
  });
});
