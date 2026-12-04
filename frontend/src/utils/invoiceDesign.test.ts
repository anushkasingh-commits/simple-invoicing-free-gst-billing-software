import { describe, expect, it } from 'vitest';
import {
  DEFAULT_INVOICE_DESIGN,
  INVOICE_ACCENTS,
  INVOICE_DESIGNS,
  invoiceDesignFromProfile,
  invoiceDesignPreviewParams,
  isInvoiceDesignDirty,
} from './invoiceDesign';

const base = { invoice_design: 'modern', invoice_accent: 'blue', invoice_logo_position: 'left' } as const;

describe('invoiceDesign', () => {
  it('lists the six accents with their colours', () => {
    expect(INVOICE_ACCENTS.map((a) => [a.label, a.hex])).toEqual([
      ['Blue', '#1a56db'], ['Maroon', '#9f1239'], ['Green', '#15803d'],
      ['Orange', '#c2410c'], ['Purple', '#6d28d9'], ['Black', '#111827'],
    ]);
  });

  it('lists Standard, Modern, Classic in that order', () => {
    expect(INVOICE_DESIGNS.map((d) => d.value)).toEqual(['standard', 'modern', 'classic']);
  });

  it('falls back to the standard design when the response lacks the fields', () => {
    expect(DEFAULT_INVOICE_DESIGN).toBe('standard');
    expect(invoiceDesignFromProfile({})).toEqual({
      invoice_design: 'standard', invoice_accent: 'blue', invoice_logo_position: 'left',
    });
    expect(invoiceDesignFromProfile(base)).toEqual(base);
  });

  it('is dirty when any of the three differs', () => {
    expect(isInvoiceDesignDirty(base, { ...base })).toBe(false);
    expect(isInvoiceDesignDirty({ ...base, invoice_design: 'classic' }, base)).toBe(true);
    expect(isInvoiceDesignDirty({ ...base, invoice_accent: 'green' }, base)).toBe(true);
    expect(isInvoiceDesignDirty({ ...base, invoice_logo_position: 'centre' }, base)).toBe(true);
  });

  it('builds the preview params', () => {
    expect(invoiceDesignPreviewParams({ ...base, invoice_accent: 'maroon' })).toEqual({
      invoice_design: 'modern', invoice_accent: 'maroon', invoice_logo_position: 'left',
    });
  });
});
