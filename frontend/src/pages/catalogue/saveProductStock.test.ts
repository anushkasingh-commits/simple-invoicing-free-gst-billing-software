import { describe, expect, test } from 'vitest';
import { saveEditedProduct, type SavedProduct, type StockApi } from './saveProductStock';

/** A small in-memory server: one product, one stock quantity, and the calls made. */
function fakeApi(opts: { stock?: number; failAdjust?: ('lost' | 'refuse' | null)[] } = {}) {
  const server = { stock: opts.stock ?? 0, counting: false, calls: [] as string[], product: { id: 7, sku: 'RICE', name: 'Rice' } as Record<string, unknown> };
  const failures = [...(opts.failAdjust ?? [])];
  const api: StockApi = {
    async get(url) {
      server.calls.push(`GET ${url}`);
      return { data: { items: [{ product_id: 7, quantity: server.stock }] } } as never;
    },
    async put(url, body) {
      server.calls.push(`PUT ${url}`);
      if (!url.endsWith('with-inventory')) {
        const payload = body as Record<string, unknown>;
        server.counting = Boolean(payload.maintain_inventory);
        server.product = { id: 7, sku: 'RICE', hsn_warning: 'HSN is not listed.', ...payload };
        return { data: server.product } as never;
      }
      return { data: {} } as never;
    },
    async post(url, body) {
      const { quantity } = body as { quantity: number };
      server.calls.push(`POST ${url} ${quantity}`);
      const fail = failures.shift();
      if (fail === 'refuse') throw Object.assign(new Error('Quantity must be a whole number for this product'), { status: 400 });
      server.stock += quantity;
      if (fail === 'lost') throw new Error('Network Error');
      return { data: {} } as never;
    },
  };
  return { api, server };
}

const extras = { purchase_price: 0, reorder_level: 0 };
const base = { name: 'Rice', price: 10, maintain_inventory: true };
const run = (api: StockApi, over: Partial<Parameters<typeof saveEditedProduct>[0]> = {}) =>
  saveEditedProduct({ api, productId: 7, payload: base, extras, stock: 25, saved: null, note: 'note', ...over });
const adjusts = (calls: string[]) => calls.filter((call) => call.startsWith('POST'));

describe('saveEditedProduct', () => {
  test('a product that never counted: stock 25 posts +25', async () => {
    const { api, server } = fakeApi({ stock: 0 });
    const out = await run(api);
    expect(out.stockError).toBeNull();
    expect(server.stock).toBe(25);
  });

  test('old stock still on the row: the typed number is the result, not an addition', async () => {
    const { api, server } = fakeApi({ stock: 10 });
    await run(api);
    expect(server.stock).toBe(25);
    expect(adjusts(server.calls)).toEqual(['POST /inventory/adjust 15']);
  });

  test('typed number equal to the old stock posts nothing', async () => {
    const { api, server } = fakeApi({ stock: 25 });
    await run(api);
    expect(adjusts(server.calls)).toEqual([]);
  });

  test('an empty field (0) clears old stock, and posts nothing when there is none', async () => {
    const old = fakeApi({ stock: 10 });
    await run(old.api, { stock: 0 });
    expect(old.server.stock).toBe(0);
    const none = fakeApi({ stock: 0 });
    await run(none.api, { stock: 0 });
    expect(adjusts(none.server.calls)).toEqual([]);
  });

  test('a fractional result is compared to 3 places', async () => {
    const { api, server } = fakeApi({ stock: 0.1 });
    await run(api, { stock: 0.3 });
    expect(adjusts(server.calls)).toEqual(['POST /inventory/adjust 0.2']);
  });

  test('adjust refused, then retry: one stock add, product calls not repeated', async () => {
    const { api, server } = fakeApi({ stock: 10, failAdjust: ['refuse'] });
    const first = await run(api);
    expect(first.stockError).toBeInstanceOf(Error);
    expect(server.stock).toBe(10);
    server.calls.length = 0;
    const second = await run(api, { saved: first.saved });
    expect(second.stockError).toBeNull();
    expect(server.stock).toBe(25);
    expect(server.calls.filter((call) => call.startsWith('PUT'))).toEqual([]);
  });

  test('a lost response (the adjust committed) does not add twice on retry', async () => {
    const { api, server } = fakeApi({ stock: 10, failAdjust: ['lost'] });
    const first = await run(api);
    expect(first.stockError).not.toBeNull();
    expect(server.stock).toBe(25);
    const second = await run(api, { saved: first.saved });
    expect(second.stockError).toBeNull();
    expect(server.stock).toBe(25);
    expect(adjusts(server.calls)).toHaveLength(1);
  });

  test('an edit between attempts is sent again, and keeps the product for the message', async () => {
    const { api, server } = fakeApi({ stock: 0, failAdjust: ['refuse'] });
    const first = await run(api);
    server.calls.length = 0;
    const second = await run(api, { saved: first.saved, payload: { ...base, price: 12 } });
    expect(server.calls.filter((call) => call.startsWith('PUT'))).toEqual(['PUT /products/7', 'PUT /products/7/with-inventory']);
    expect(second.saved.product).toMatchObject({ price: 12, hsn_warning: 'HSN is not listed.', sku: 'RICE' });
    expect(server.stock).toBe(25);
  });

  test('an unchanged retry reuses the saved product (hsn_warning, sku)', async () => {
    const { api } = fakeApi({ stock: 0, failAdjust: ['refuse'] });
    const first = await run(api);
    const second = await run(api, { saved: first.saved });
    expect(second.saved.product).toBe(first.saved.product);
    expect(second.saved.product.hsn_warning).toBe('HSN is not listed.');
  });

  test('unticking between attempts saves counting off and posts no stock', async () => {
    const { api, server } = fakeApi({ stock: 0, failAdjust: ['refuse'] });
    const first = await run(api);
    expect(server.counting).toBe(true);
    server.calls.length = 0;
    const second = await run(api, { saved: first.saved, payload: { ...base, maintain_inventory: false }, stock: null });
    expect(server.counting).toBe(false);
    expect(second.stockError).toBeNull();
    expect(server.calls).toEqual(['PUT /products/7', 'PUT /products/7/with-inventory']);
  });

  test('ticking Allow fractional between attempts sends the product again, then the stock', async () => {
    const { api, server } = fakeApi({ stock: 0, failAdjust: ['refuse'] });
    const first = await run(api, { stock: 2.5 });
    const second = await run(api, { saved: first.saved, payload: { ...base, allow_decimal: true }, stock: 2.5 });
    expect(second.stockError).toBeNull();
    expect(server.stock).toBe(2.5);
  });

  test('a failed product call throws and sends no stock', async () => {
    const { api, server } = fakeApi();
    api.put = async () => {
      throw new Error('boom');
    };
    await expect(run(api)).rejects.toThrow('boom');
    expect(adjusts(server.calls)).toEqual([]);
  });

  test('a form that does not ask posts no stock and reads none', async () => {
    const { api, server } = fakeApi({ stock: 10 });
    const saved: SavedProduct | null = null;
    await run(api, { stock: null, saved });
    expect(server.calls.some((call) => call.startsWith('GET') || call.startsWith('POST'))).toBe(false);
  });
});
