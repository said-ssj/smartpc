import { Injectable } from '@angular/core';
import type { ConfiguratorItemRequest } from '../models/configurator.model';

/**
 * In-memory one-shot transfer payload from /asesor to /configurador.
 *
 * Security & authority invariants (Phase 5B):
 * - Transfers ONLY product IDs, canonical roles, quantities, and optional exact budget string.
 * - Never transfers advisor prices or compatibility verdicts as authoritative truth.
 * - Never persists to localStorage, sessionStorage, or any database.
 */
export interface ConfiguratorDraftTransfer {
  readonly items: readonly ConfiguratorItemRequest[];
  readonly budgetPen: string | null;
  readonly sourceLabel: string;
  readonly savedId?: string;
  readonly savedName?: string;
}

@Injectable({
  providedIn: 'root',
})
export class ConfiguratorDraftTransferService {
  private pending: ConfiguratorDraftTransfer | null = null;

  stage(transfer: ConfiguratorDraftTransfer): void {
    this.pending = {
      items: transfer.items.map((item) => ({
        product_id: item.product_id,
        role: item.role,
        quantity: item.quantity,
      })),
      budgetPen: transfer.budgetPen,
      sourceLabel: transfer.sourceLabel,
      savedId: transfer.savedId,
      savedName: transfer.savedName,
    };
  }

  peek(): ConfiguratorDraftTransfer | null {
    return this.pending;
  }

  consume(): ConfiguratorDraftTransfer | null {
    const current = this.pending;
    this.pending = null;
    return current;
  }
}
