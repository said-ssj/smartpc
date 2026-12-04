import { Component, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AccountService } from '../../services/account.service';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { HardwareIconComponent } from '../../shared/components/hardware-icon/hardware-icon.component';

@Component({
  selector: 'app-main-layout',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, HardwareIconComponent],
  template: `
    <div class="layout">
      <header class="layout__header">
        <div class="layout__container layout__header-inner">
          <div class="layout__brand-group">
            <a routerLink="/" class="layout__brand"><app-hardware-icon kind="monitor" />SmartPC</a>
          </div>

          <nav class="layout__nav" aria-label="Navegación principal">
            <a
              routerLink="/"
              routerLinkActive="layout__nav-link--active"
              [routerLinkActiveOptions]="{ exact: true }"
              class="layout__nav-link"
            >
              Inicio
            </a>
            <a
              routerLink="/catalogo"
              routerLinkActive="layout__nav-link--active"
              class="layout__nav-link"
            >
              Catálogo
            </a>
            <a
              routerLink="/configurador"
              routerLinkActive="layout__nav-link--active"
              class="layout__nav-link"
            >
              Configurador
            </a>
            <a
              routerLink="/asesor"
              routerLinkActive="layout__nav-link--active"
              class="layout__nav-link"
            >
              Asesor
            </a>
            @if (account.user()?.is_admin === true) {
              <a
                routerLink="/admin"
                routerLinkActive="layout__nav-link--active"
                class="layout__nav-link"
                >Administración</a
              >
            }
          </nav>
          <details class="account-menu">
            <summary aria-label="Abrir menú de cuenta">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.6"
                aria-hidden="true"
              >
                <circle cx="12" cy="8" r="3.5" />
                <path d="M5 21v-3a7 7 0 0 1 14 0v3" />
              </svg>
            </summary>
            <div>
              <a routerLink="/cuenta" (click)="closeMenu($event)">Mi cuenta</a
              ><a routerLink="/mis-configuraciones" (click)="closeMenu($event)"
                >Mis configuraciones</a
              >
            </div>
          </details>
        </div>
      </header>

      <main class="layout__main">
        <div class="layout__container">
          <router-outlet />
        </div>
      </main>

      <footer class="layout__footer">
        <div class="layout__container">
          <span>SmartPC © 2026</span>
        </div>
      </footer>
    </div>
  `,
  styleUrl: './main-layout.component.scss',
})
export class MainLayoutComponent {
  protected readonly account = inject(AccountService);

  constructor() {
    this.account
      .restore()
      .pipe(takeUntilDestroyed())
      .subscribe({ error: () => undefined });
  }

  closeMenu(event: Event): void {
    (event.target as HTMLElement).closest('details')?.removeAttribute('open');
  }
}
