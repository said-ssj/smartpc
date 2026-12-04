import { Component, input } from '@angular/core';

export type BadgeTone = 'ok' | 'warning' | 'error' | 'info';

@Component({
  selector: 'app-status-badge',
  template: `
    <span class="badge" [class]="'badge badge--' + tone()">
      {{ label() }}
    </span>
  `,
  styles: `
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      padding: 0.25rem 0.75rem;
      border-radius: 6px;
      font-size: 0.85rem;
      font-weight: 600;
    }

    .badge--ok {
      background-color: var(--status-ok-bg);
      color: var(--status-ok-text);
    }

    .badge--warning {
      background-color: var(--status-warn-bg);
      color: var(--status-warn-text);
    }

    .badge--error {
      background-color: var(--status-err-bg);
      color: var(--status-err-text);
    }

    .badge--info {
      background-color: var(--status-info-bg);
      color: var(--status-info-text);
    }
  `,
})
export class StatusBadgeComponent {
  readonly label = input.required<string>();
  readonly tone = input<BadgeTone>('info');
}
