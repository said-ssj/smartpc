import { Component, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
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
    this.account
      .restore()
      .subscribe({
        error: () =>
          this.error.set('No se pudo comprobar la sesión. Reintenta cuando haya conexión.'),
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
    const { email, password } = this.form.getRawValue();
    this.account.login(email, password, this.registering()).subscribe({
      next: (s) => {
        this.form.controls.password.reset();
        this.message.set(s.message || 'Sesión iniciada.');
        this.busy.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.error?.message || 'No se pudo iniciar sesión.');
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
