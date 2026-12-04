import { beforeEach, describe, expect, test } from 'vitest';
import {
  DEFAULT_PRODUCT_FORM_PREFS,
  isAdvancedFieldVisible,
  pinAdvancedFields,
  readProductFormPrefs,
  updateProductFormPrefs,
  usedAdvancedFields,
  type AdvancedValues,
} from './productFormPrefs';

let store: Record<string, string> = {};
Object.defineProperty(globalThis, 'localStorage', {
  configurable: true,
  value: {
    getItem: (key: string) => (key in store ? store[key] : null),
    setItem: (key: string, value: string) => {
      store[key] = String(value);
    },
    removeItem: (key: string) => {
      delete store[key];
    },
    clear: () => {
      store = {};
    },
  },
});

const blank: AdvancedValues = {
  purchase_price: '',
  reorder_level: '0',
  description: '',
  maintain_inventory: true,
  allow_decimal: false,
  track_serials: false,
  is_producable: false,
};

describe('product form prefs', () => {
  beforeEach(() => localStorage.clear());

  test('falls back to closed with nothing remembered', () => {
    expect(readProductFormPrefs()).toEqual(DEFAULT_PRODUCT_FORM_PREFS);
  });

  test('round-trips, and keeps one part when the other is updated', () => {
    updateProductFormPrefs({ used: ['purchase_price'] });
    updateProductFormPrefs({ showAdvanced: true });
    expect(readProductFormPrefs()).toEqual({ showAdvanced: true, used: ['purchase_price'] });
  });

  test('ignores malformed or unknown stored values', () => {
    localStorage.setItem('product_form_prefs', '{not json');
    expect(readProductFormPrefs()).toEqual(DEFAULT_PRODUCT_FORM_PREFS);

    localStorage.setItem('product_form_prefs', JSON.stringify({ showAdvanced: 'yes', used: ['description', 'bogus', 3] }));
    expect(readProductFormPrefs()).toEqual({ showAdvanced: false, used: ['description'] });
  });

  test('a field counts as used only when it differs from a new product', () => {
    expect(usedAdvancedFields(blank)).toEqual([]);
    expect(usedAdvancedFields({ ...blank, purchase_price: '0', description: '  ' })).toEqual([]);
    expect(
      usedAdvancedFields({ ...blank, purchase_price: '60', maintain_inventory: false, is_producable: true }),
    ).toEqual(['purchase_price', 'maintain_inventory', 'is_producable']);
  });
});

describe('fields in the open part are decided once (#1310)', () => {
  const closed = DEFAULT_PRODUCT_FORM_PREFS;
  const off = { ...blank, maintain_inventory: false };

  test('a product that does not count stock opens with the checkbox in the open part', () => {
    const pinned = pinAdvancedFields(new Set(), off, closed);
    expect(isAdvancedFieldVisible('maintain_inventory', pinned, closed)).toBe(true);
  });

  test('ticking it, or unticking it again, never moves it out', () => {
    const pinned = pinAdvancedFields(new Set(), off, closed);
    const ticked = pinAdvancedFields(pinned, blank, closed);
    expect(isAdvancedFieldVisible('maintain_inventory', ticked, closed)).toBe(true);
    expect(pinAdvancedFields(ticked, off, closed)).toBe(ticked);
  });

  test('a counted product keeps it behind More options, which still opens and closes', () => {
    const pinned = pinAdvancedFields(new Set(), blank, closed);
    expect(isAdvancedFieldVisible('maintain_inventory', pinned, closed)).toBe(false);
    expect(isAdvancedFieldVisible('maintain_inventory', pinned, { ...closed, showAdvanced: true })).toBe(true);
  });

  test('a field that later holds a value joins the open part and stays', () => {
    const pinned = pinAdvancedFields(new Set(), blank, closed);
    const typed = pinAdvancedFields(pinned, { ...blank, description: 'x' }, closed);
    expect(isAdvancedFieldVisible('description', typed, closed)).toBe(true);
    expect(isAdvancedFieldVisible('description', pinAdvancedFields(typed, blank, closed), closed)).toBe(true);
  });
});
