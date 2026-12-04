import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { API_BASE_URL } from '../../core/config/api.token';
import { AccountService, accountInterceptor } from '../../services/account.service';
import { SavedConfigurationsService } from '../../services/saved-configurations.service';
import { ConfiguratorDraftTransferService } from '../../services/configurator-draft-transfer.service';
import { SavedConfigurationsComponent } from './saved-configurations.component';
import { AccountComponent } from './account.component';

describe('Account and saved configurations', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      imports: [SavedConfigurationsComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([accountInterceptor])),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '' },
      ],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('toggles password visibility without submitting or changing its value', () => {
    const fixture = TestBed.createComponent(AccountComponent);
    TestBed.inject(HttpTestingController).expectOne('/api/v1/auth/session').flush({ user: null });
    fixture.componentInstance.form.controls.password.setValue('private-example');
    fixture.detectChanges();
    const toggle = fixture.nativeElement.querySelector('.password-toggle') as HTMLButtonElement;
    toggle.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('#account-password').type).toBe('text');
    expect(toggle.getAttribute('aria-label')).toBe('Ocultar contraseña');
    expect(fixture.componentInstance.form.controls.password.value).toBe('private-example');
    fixture.componentInstance.switchMode();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('#account-password').type).toBe('password');
    expect(fixture.componentInstance.form.controls.password.value).toBe('');
    expect(fixture.nativeElement.querySelector('#account-password').autocomplete).toBe(
      'new-password',
    );
  });

  it('submits the login once and navigates to Inicio after authentication', () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const fixture = TestBed.createComponent(AccountComponent);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/v1/auth/session').flush({ user: null });
    fixture.componentInstance.form.setValue({
      email: 'owner@example.test',
      password: 'private-example',
    });
    fixture.componentInstance.submit();
    fixture.componentInstance.submit();
    const req = http.expectOne('/api/v1/auth/login');
    expect(req.request.body).toEqual({ email: 'owner@example.test', password: 'private-example' });
    req.flush({ user: { id: 'a', email: 'owner@example.test' } });
    fixture.detectChanges();
    expect(navigate).toHaveBeenCalledWith('/', { replaceUrl: true });
    expect(fixture.componentInstance.form.controls.password.value).toBe('');
  });

  it('exchanges an email confirmation and then navigates to Inicio', () => {
    TestBed.overrideProvider(ActivatedRoute, { useValue: { snapshot: { fragment: null, queryParamMap: convertToParamMap({ code: 'test-code' }) } } });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const fixture = TestBed.createComponent(AccountComponent);
    const http = TestBed.inject(HttpTestingController);
    const request = http.expectOne('/api/v1/auth/confirm');
    expect(request.request.body).toEqual({ auth_code: 'test-code' });
    request.flush({ user: { id: 'a', email: 'owner@example.test' } });
    expect(fixture.componentInstance.confirmationToken()).toBeNull();
    expect(navigate).toHaveBeenCalledWith('/', { replaceUrl: true });
  });

  it('uses cookies and CSRF header; login response stores only public user info', () => {
    const account = TestBed.inject(AccountService);
    account.login('owner@example.test', 'password-test').subscribe();
    const req = TestBed.inject(HttpTestingController).expectOne('/api/v1/auth/login');
    expect(req.request.withCredentials).toBe(true);
    expect(req.request.headers.get('X-SmartPC-Request')).toBe('1');
    req.flush({ user: { id: 'a', email: 'owner@example.test' } });
    expect(account.user()?.id).toBe('a');
  });

  it('refreshes once and retries a protected request after expired session', () => {
    const http = TestBed.inject(HttpTestingController);
    const api = TestBed.inject(SavedConfigurationsService);
    let result: unknown;
    api.list().subscribe((value) => (result = value));
    http
      .expectOne('/api/v1/configurations?offset=0')
      .flush({}, { status: 401, statusText: 'Expired' });
    http.expectOne('/api/v1/auth/refresh').flush({ user: { id: 'a', email: null } });
    http.expectOne('/api/v1/configurations?offset=0').flush([]);
    expect(result).toEqual([]);
  });

  it('transfers saved IDs and quantities to the configurator without carrying prices', () => {
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const fixture = TestBed.createComponent(SavedConfigurationsComponent);
    const selection = {
      items: [{ product_id: 'p', role: 'RAM' as const, quantity: 2 }],
      budget_pen: '3500.00',
    };
    fixture.componentInstance.open({
      id: 'saved-a',
      name: 'PC',
      selection,
      created_at: '',
      updated_at: '',
    });
    const staged = TestBed.inject(ConfiguratorDraftTransferService).consume();
    expect(staged?.items).toEqual(selection.items);
    expect(staged?.savedId).toBe('saved-a');
    expect(staged?.budgetPen).toBe('3500.00');
    expect(TestBed.inject(ConfiguratorDraftTransferService).consume()).toBeNull();
  });

  it('updates existing selections instead of creating a duplicate when editing', () => {
    const api = TestBed.inject(SavedConfigurationsService);
    api.save('Edited', { items: [] }, 'saved-a').subscribe();
    const req = TestBed.inject(HttpTestingController).expectOne('/api/v1/configurations/saved-a');
    expect(req.request.method).toBe('PUT');
    expect(req.request.body).toEqual({ name: 'Edited', selection: { items: [] } });
    req.flush({ id: 'saved-a' });
  });
});
