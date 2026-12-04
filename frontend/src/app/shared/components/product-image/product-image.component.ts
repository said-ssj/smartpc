import { Component, ElementRef, input, signal, ViewChild } from '@angular/core';

@Component({
  selector: 'app-product-image',
  template: `
    <button
      class="thumbnail"
      type="button"
      [disabled]="!src() || brokenSrc() === src()"
      [attr.aria-label]="'Ampliar imagen de ' + name()"
      aria-haspopup="dialog"
      (click)="open()"
    >
      @if (src() && brokenSrc() !== src()) {
        <img [src]="src()" [alt]="name()" (error)="brokenSrc.set(src())" />
      } @else {
        <span aria-label="Imagen no disponible">—</span>
      }
    </button>
    <dialog #viewer [attr.aria-label]="'Imagen de ' + name()" (click)="closeBackdrop($event)">
      <button
        class="close"
        type="button"
        aria-label="Cerrar imagen ampliada"
        (click)="viewer.close()"
      >
        ×
      </button>
      @if (src()) {
        <img [src]="src()" [alt]="name()" />
      }
      <p>{{ name() }}</p>
    </dialog>
  `,
  styles: `
    :host {
      display: inline-flex;
      flex: none;
      width: 44px;
      height: 44px;
    }
    .thumbnail {
      width: 44px;
      height: 44px;
      border: 1px solid var(--border-subtle);
      border-radius: 6px;
      background: white;
      padding: 3px;
      cursor: zoom-in;
      display: grid;
      place-items: center;
    }
    .thumbnail:disabled {
      cursor: default;
      color: var(--text-muted);
    }
    .thumbnail img {
      width: 100%;
      height: 100%;
      object-fit: contain;
      min-height: 0;
    }
    dialog {
      width: min(90vw, 800px);
      max-height: 90dvh;
      border: 1px solid var(--border-subtle);
      border-radius: 14px;
      padding: 2.5rem 1.5rem 1rem;
      background: white;
      color: var(--text-primary);
    }
    dialog::backdrop {
      background: #18212fb3;
    }
    dialog > img {
      width: 100%;
      height: min(60dvh, 550px);
      object-fit: contain;
      background: white;
    }
    dialog p {
      text-align: center;
      font-size: 0.85rem;
      overflow-wrap: anywhere;
    }
    .close {
      position: absolute;
      top: 0.5rem;
      right: 0.5rem;
      width: 36px;
      height: 36px;
      border: 0;
      background: var(--bg-page);
      border-radius: 6px;
      font-size: 1.5rem;
      cursor: pointer;
    }
  `,
})
export class ProductImageComponent {
  readonly src = input<string | null>(null);
  readonly name = input('Producto');
  readonly brokenSrc = signal<string | null>(null);
  @ViewChild('viewer') private viewer?: ElementRef<HTMLDialogElement>;
  open(): void {
    this.viewer?.nativeElement.showModal?.();
  }
  closeBackdrop(event: MouseEvent): void {
    if (event.target === this.viewer?.nativeElement) this.viewer?.nativeElement.close();
  }
}
