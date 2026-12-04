import { Location } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AccountService } from '../../services/account.service';
import { HardwareIconComponent } from '../../shared/components/hardware-icon/hardware-icon.component';

@Component({
  selector: 'app-account',
  imports: [ReactiveFormsModule, RouterLink, HardwareIconComponent],
  templateUrl: './account.component.html',
  styleUrl: './account.component.scss',
})
export class AccountComponent {
  readonly account = inject(AccountService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  readonly confirmationToken = signal<string | null>(null);
  readonly registering = signal(false);
  readonly passwordVisible = signal(false);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly message = signal<string | null>(null);
  readonly form = new FormGroup({
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    password: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(10), Validators.maxLength(128)],
    }),
  });
  constructor() {
    const fragment = new URLSearchParams(this.route.snapshot.fragment ?? '');
    const token = this.route.snapshot.queryParamMap.get('code');
    const hasError = this.route.snapshot.queryParamMap.has('error') || fragment.has('error');
    if (token || hasError || fragment.has('access_token')) {
      this.location.replaceState('/cuenta');
      if (token) {
        this.confirmationToken.set(token);
        this.confirmEmail();
        return;
      }
      if (hasError) {
        this.error.set('El enlace venció o ya se usó. Si confirmaste tu correo, inicia sesión.');
      } else if (fragment.get('type') === 'signup') {
        this.message.set('Tu correo está confirmado. Inicia sesión para continuar.');
      }
    }
    this.account
      .restore()
      .subscribe({
        error: () =>
          this.error.set('No se pudo comprobar la sesión. Reintenta cuando haya conexión.'),
      });
  }
  confirmEmail(): void {
    const token = this.confirmationToken();
    if (!token || this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    this.account.confirmEmail(token).subscribe({
      next: () => {
        this.confirmationToken.set(null);
        this.busy.set(false);
        void this.router.navigateByUrl('/', { replaceUrl: true });
      },
      error: (err) => {
        this.busy.set(false);
        if (err.status === 401) this.confirmationToken.set(null);
        this.error.set(err.error?.error?.message || 'No se pudo confirmar tu correo. Reintenta.');
      },
    });
  }

  switchMode(): void {
    if (this.busy()) return;
    this.registering.update((value) => !value);
    this.passwordVisible.set(false);
    this.form.controls.password.reset();
    this.error.set(null);
    this.message.set(null);
  }
  submit(): void {
    if (this.form.invalid || this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    this.message.set(null);
    const registering = this.registering();
    const { email, password } = this.form.getRawValue();
    this.account.login(email, password, registering).subscribe({
      next: (s) => {
        this.form.controls.password.reset();
        this.busy.set(false);
        if (s.user) {
          void this.router.navigateByUrl('/', { replaceUrl: true });
          return;
        }
        this.message.set(s.message || 'Revisa tu correo para confirmar el registro.');
      },
      error: (err) => {
        this.error.set(
          err.error?.error?.message ||
            (registering ? 'No se pudo crear la cuenta.' : 'No se pudo iniciar sesión.'),
        );
        this.busy.set(false);
        this.form.controls.password.reset();
      },
    });
  }
  logout(): void {
    this.busy.set(true);
    this.error.set(null);
    this.account.logout().subscribe({
      next: (result) => {
        this.busy.set(false);
        this.message.set(result.message || 'Sesión cerrada.');
      },
      error: () => {
        this.busy.set(false);
        this.error.set('No se pudo cerrar la sesión. Reintenta.');
      },
    });
  }
}
