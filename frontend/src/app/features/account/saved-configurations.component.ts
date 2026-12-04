import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { AccountService } from '../../services/account.service';
import { SavedConfiguration, SavedConfigurationsService } from '../../services/saved-configurations.service';
import { ConfiguratorDraftTransferService } from '../../services/configurator-draft-transfer.service';

@Component({
  selector: 'app-saved-configurations', imports: [RouterLink, FormsModule, DatePipe],
  template: `
    <section aria-labelledby="saved-title">
      <h1 id="saved-title">Mis configuraciones</h1>
      <p>Se guardan tus selecciones. Los precios y la compatibilidad se consultan de nuevo al abrirlas.</p>
      @if (error()) { <p role="alert">{{ error() }}</p><button class="btn" (click)="load()">Reintentar</button> }
      @if (!account.user() && !busy()) { <p><a routerLink="/cuenta">Inicia sesión</a> para acceder a tus configuraciones.</p> }
      @if (busy()) { <p role="status">Cargando…</p> }
      @for (config of configs(); track config.id) {
        <article class="panel saved-card">
          <label class="field">Nombre<input #name [value]="config.name" maxlength="100" [disabled]="busy()"></label>
          <p>Actualizada: {{ config.updated_at | date:'short' }}</p>
          <div class="actions">
            <button class="btn" (click)="open(config)" [disabled]="busy()">Abrir y reevaluar</button>
            <button class="btn btn--secondary" (click)="rename(config, name.value)" [disabled]="busy() || !name.value.trim()">Guardar nombre</button>
            <button class="btn btn--secondary" (click)="pendingDelete.set(config.id)" [disabled]="busy()">Eliminar</button>
          </div>
          @if (pendingDelete() === config.id) {
            <p>¿Eliminar esta configuración?</p>
            <button class="btn" (click)="remove(config.id)" [disabled]="busy()">Confirmar eliminación</button>
            <button class="btn btn--secondary" (click)="pendingDelete.set(null)" [disabled]="busy()">Cancelar</button>
          }
        </article>
      } @empty { @if (account.user() && !busy() && !error()) { <p>Todavía no tienes configuraciones guardadas. <a routerLink="/configurador">Crear una</a>.</p> } }
      @if (account.user()) {
        <div class="actions">
          <button class="btn btn--secondary" (click)="page(-1)" [disabled]="busy() || offset() === 0">Anterior</button>
          <button class="btn btn--secondary" (click)="page(1)" [disabled]="busy() || configs().length < 20">Siguiente</button>
        </div>
      }
    </section>
  `,
  styles: [`.saved-card{padding:1rem;margin:1rem 0}.actions{display:flex;gap:.5rem;flex-wrap:wrap}input{max-width:100%;box-sizing:border-box}`],
})
export class SavedConfigurationsComponent implements OnInit {
  readonly account = inject(AccountService);
  private readonly api = inject(SavedConfigurationsService);
  private readonly transfer = inject(ConfiguratorDraftTransferService);
  private readonly router = inject(Router);
  readonly configs = signal<readonly SavedConfiguration[]>([]);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly offset = signal(0);
  readonly pendingDelete = signal<string | null>(null);
  ngOnInit(): void { this.busy.set(true); this.account.restore().subscribe({ next: user => { this.busy.set(false); if (user) this.load(); }, error: () => { this.busy.set(false); this.error.set('No se pudo comprobar la sesión.'); } }); }
  load(): void { this.busy.set(true); this.error.set(null); this.api.list(this.offset()).subscribe({ next: rows => { this.configs.set(rows); this.busy.set(false); }, error: err => this.fail(err) }); }
  page(delta: number): void { this.offset.update(n => Math.max(0, n + delta * 20)); this.load(); }
  open(config: SavedConfiguration): void {
    this.transfer.stage({ items: config.selection.items, budgetPen: config.selection.budget_pen || null, sourceLabel: `configuración guardada: ${config.name}`, savedId: config.id, savedName: config.name });
    void this.router.navigate(['/configurador']);
  }
  rename(config: SavedConfiguration, name: string): void { this.busy.set(true); this.api.update(config, name.trim()).subscribe({ next: () => this.load(), error: err => this.fail(err) }); }
  remove(id: string): void { this.busy.set(true); this.api.remove(id).subscribe({ next: () => { this.pendingDelete.set(null); this.load(); }, error: err => this.fail(err) }); }
  private fail(err: { error?: { error?: { message?: string } } }): void { this.busy.set(false); this.error.set(err.error?.error?.message || 'No se pudo acceder a tus configuraciones.'); }
}
