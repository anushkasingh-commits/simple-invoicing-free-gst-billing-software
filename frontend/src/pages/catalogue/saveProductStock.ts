import type { Product } from '../../types/api';

/**
 * The save sequence for an existing product when counting was turned on (#1310),
 * kept apart from the form so it can be tested without a DOM: it takes the `api`
 * client and the form's saved state and returns the new saved state.
 */
export interface StockApi {
  get<T = unknown>(url: string, config?: { params?: Record<string, unknown> }): Promise<{ data: T }>;
  put<T = unknown>(url: string, body?: unknown): Promise<{ data: T }>;
  post<T = unknown>(url: string, body?: unknown): Promise<{ data: T }>;
}

/** What went to the server last time, and the product it answered with. */
export interface SavedProduct {
  key: string;
  product: Product;
}

export interface SaveOutcome {
  saved: SavedProduct;
  /** The stock step failed (the product itself did save); keep the form open. */
  stockError: unknown | null;
}

const round3 = (value: number) => Math.round(value * 1000) / 1000;

/** The quantity the server holds now. Read fresh each attempt so a retry never adds twice. */
export async function readStock(api: StockApi, product: Pick<Product, 'id' | 'sku'>): Promise<number> {
  const res = await api.get<{ items: { product_id: number; quantity: number }[] }>('/inventory/', {
    params: { search: product.sku, page_size: 500 },
  });
  const item = res.data.items.find((entry) => entry.product_id === product.id);
  if (!item) throw new Error('Could not read the current stock');
  return Number(item.quantity);
}

/**
 * Product update, then (when `stock` is a number) bring the stock to exactly that
 * number with one adjustment of `stock - current`, skipped when it is 0.
 *
 * The product calls are skipped only when this exact payload already saved; an edit
 * made after a failed stock step is sent again. A failed product call throws; a
 * failed stock step comes back as `stockError`, with the saved state to keep.
 */
export async function saveEditedProduct(args: {
  api: StockApi;
  productId: number;
  payload: object;
  extras: { purchase_price: number; reorder_level: number };
  /** The typed number as the resulting stock, or null when the form did not ask. */
  stock: number | null;
  saved: SavedProduct | null;
  note: string;
}): Promise<SaveOutcome> {
  const { api, productId, payload, extras, stock, note } = args;
  const key = JSON.stringify({ payload, extras });
  let saved = args.saved;
  if (!saved || saved.key !== key) {
    const updated = await api.put<Product>(`/products/${productId}`, payload);
    // The attribute endpoint does not carry these two, so they follow in the
    // catalogue update that owns them.
    await api.put(`/products/${productId}/with-inventory`, extras);
    saved = { key, product: updated.data };
  }
  if (stock === null) return { saved, stockError: null };
  try {
    const current = await readStock(api, saved.product);
    const change = round3(stock - current);
    if (change !== 0) await api.post('/inventory/adjust', { product_id: productId, quantity: change, note });
  } catch (stockError) {
    return { saved, stockError };
  }
  return { saved, stockError: null };
}
