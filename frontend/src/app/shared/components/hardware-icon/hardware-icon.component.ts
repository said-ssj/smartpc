import { Component, computed, input } from '@angular/core';

const PATHS: Record<string, string> = {
  CPU: 'M7 7h10v10H7z M9 1v4m6-4v4M9 19v4m6-4v4M1 9h4m-4 6h4m14-6h4m-4 6h4 M10 10h4v4h-4z',
  PLACA: 'M4 3h16v18H4z M7 6h6v6H7z M16 6v9m-9 1h6m-6 3h10',
  RAM: 'M2 7h20v10H2z M6 10v4m4-4v4m4-4v4m4-4v4M5 17v3m4-3v3m6-3v3m4-3v3',
  ALMACENAMIENTO: 'M5 3h14v18H5z M8 6h8M8 16h8M8 19h1m4 0h3',
  GPU: 'M2 6h19v12H2z M21 9h2v6h-2M6 18v3m3-3v3 M10 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M6 9v6',
  FUENTE: 'M3 3h18v18H3z M13 6l-5 7h4l-1 5 5-8h-4z',
  GABINETE: 'M6 2h12v20H6z M9 5h6M9 8h6 M12 13v3 M10 19h4',
  monitor: 'M2 3h20v14H2z M12 17v4M7 21h10',
  budget: 'M3 6h18v15H3z M3 6l14-3v3 M16 11h5v5h-5z',
  sliders: 'M3 5h5m4 0h9M3 12h11m4 0h3M3 19h3m4 0h11 M8 3v4m6 3v4M6 17v4',
};

@Component({
  selector: 'app-hardware-icon',
  template: `<svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.6"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path [attr.d]="path()" />
  </svg>`,
  styles: [
    ':host{display:inline-flex;flex:none;width:1.25em;height:1.25em}svg{width:100%;height:100%}',
  ],
})
export class HardwareIconComponent {
  readonly kind = input('CPU');
  readonly path = computed(() => PATHS[this.kind()] || PATHS['CPU']);
}
