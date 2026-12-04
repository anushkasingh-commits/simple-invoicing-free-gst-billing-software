import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, test } from 'vitest';
import PreviewToolbar from './PreviewToolbar';

describe('PreviewToolbar title adornment', () => {
  test('renders a keyboard-accessible copy control beside the title', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar
        eyebrow="Invoice preview"
        title="Invoice INV-0007"
        titleId="invoice-preview-title"
        titleAdornment={<button type="button" title="Copy invoice number" aria-label="Copy invoice number">Copy</button>}
        primary={{ label: 'Share', icon: <span />, onClick: () => {} }}
        onClose={() => {}}
        closeLabel="Close invoice preview"
      />,
    );

    expect(html).toMatch(/preview-header__heading-row[\s\S]*<h2[^>]*>Invoice INV-0007<\/h2>[\s\S]*<button[^>]*aria-label="Copy invoice number"/);
  });

  test('keeps the existing heading markup without an adornment', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar
        eyebrow="Receipt preview"
        title="Receipt R-007"
        titleId="receipt-preview-title"
        primary={{ label: 'Share', icon: <span />, onClick: () => {} }}
        onClose={() => {}}
        closeLabel="Close receipt preview"
      />,
    );

    expect(html).toContain('<h2 id="receipt-preview-title" class="nav-panel__title">Receipt R-007</h2>');
    expect(html).not.toContain('preview-header__heading-row');
  });
});

describe('PreviewToolbar title with a document number', () => {
  const props = {
    eyebrow: 'Invoice preview',
    title: 'Purchase invoice PINV-2026-001',
    titleId: 'invoice-preview-title',
    titleNumber: 'PINV-2026-001',
    phoneNoun: 'Purchase',
    primary: { label: 'Share', icon: <span />, onClick: () => {} },
    onClose: () => {},
    closeLabel: 'Close invoice preview',
  };

  test('on a phone, splits the short noun from the number and keeps the full name', () => {
    const html = renderToStaticMarkup(<PreviewToolbar {...props} phone />);

    expect(html).toContain('aria-label="Purchase invoice PINV-2026-001"');
    expect(html).toMatch(
      /<span class="nav-panel__title-noun">Purchase<\/span> <span class="nav-panel__title-number">PINV-2026-001<\/span>/,
    );
  });

  test('on a phone without a short noun, uses the rest of the title as the noun', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar {...props} title="Invoice SI/2026-27/00123" titleNumber="SI/2026-27/00123" phoneNoun={undefined} phone />,
    );

    expect(html).toMatch(
      /<span class="nav-panel__title-noun">Invoice<\/span> <span class="nav-panel__title-number">SI\/2026-27\/00123<\/span>/,
    );
  });

  test('on desktop, keeps the full title as plain heading text', () => {
    const html = renderToStaticMarkup(<PreviewToolbar {...props} phone={false} />);

    expect(html).toMatch(/<h2 id="invoice-preview-title" class="nav-panel__title">Purchase invoice PINV-2026-001<\/h2>/);
    expect(html).not.toContain('nav-panel__title-number');
  });
});

describe('PreviewToolbar busy action', () => {
  const base = {
    eyebrow: 'Invoice preview',
    title: 'Invoice INV-0007',
    titleId: 'invoice-preview-title',
    onClose: () => {},
    closeLabel: 'Close invoice preview',
  };
  const download = {
    label: 'Download',
    icon: <svg data-icon="download" />,
    onClick: () => {},
    title: 'Download invoice PDF',
  };
  const share = { label: 'Share', icon: <span />, onClick: () => {} };

  test('a busy ghost button is aria-disabled (not disabled), aria-busy, has a spinner and the busy words', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar
        {...base}
        phone={false}
        primary={share}
        secondary={[{ ...download, busy: true, busyLabel: 'Preparing…', busyTitle: 'Preparing PDF' }]}
      />,
    );
    const button = html.match(/<button[^>]*aria-label="Preparing PDF"[^>]*>[\s\S]*?<\/button>/)?.[0] ?? '';
    expect(button).toContain('button button--ghost is-busy');
    expect(button).toContain('aria-disabled="true"');
    expect(button).not.toMatch(/\sdisabled(=|\s|>)/);
    expect(button).toContain('aria-busy="true"');
    expect(button).toContain('title="Preparing PDF"');
    expect(button).toContain('button__spinner');
    expect(button).toContain('aria-hidden="true"');
    expect(button).toContain('Preparing…');
    expect(button).not.toContain('data-icon="download"');
    expect(button).not.toContain('>Download<');
  });

  test('the same on a phone, and the other buttons stay usable', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar
        {...base}
        phone
        primary={share}
        secondary={[{ ...download, busy: true, busyLabel: 'Preparing…', busyTitle: 'Preparing PDF' }]}
      />,
    );
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain('Preparing…');
    const shareButton = html.match(/<button[^>]*aria-label="Share"[^>]*>/)?.[0] ?? '';
    expect(shareButton).not.toContain('disabled');
    expect(shareButton).not.toContain('is-busy');
  });

  test('a busy primary button gets the same markup', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar {...base} phone={false} primary={{ ...download, busy: true, busyLabel: 'Preparing…', busyTitle: 'Preparing PDF' }} />,
    );
    expect(html).toContain('button button--primary is-busy');
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain('Preparing…');
  });

  test('a button that is not busy is unchanged: icon, label, no aria-busy', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar {...base} phone={false} primary={share} secondary={[{ ...download, busyLabel: 'Preparing…', busyTitle: 'Preparing PDF' }]} />,
    );
    const button = html.match(/<button[^>]*aria-label="Download invoice PDF"[^>]*>[\s\S]*?<\/button>/)?.[0] ?? '';
    expect(button).toContain('data-icon="download"');
    expect(button).toContain('Download');
    expect(button).not.toContain('aria-busy');
    expect(button).not.toContain('is-busy');
    expect(button).not.toContain('disabled');
  });

  test('a busy item in the phone menu shows Preparing… and is aria-disabled', () => {
    const html = renderToStaticMarkup(
      <PreviewToolbar
        {...base}
        phone
        primary={share}
        menu={[{ ...download, busy: true, busyLabel: 'Preparing…', busyTitle: 'Preparing PDF' }]}
        menuOpen
      />,
    );
    const item = html.match(/<button[^>]*role="menuitem"[^>]*>[\s\S]*?<\/button>/)?.[0] ?? '';
    expect(item).toContain('aria-disabled="true"');
    expect(item).not.toMatch(/\sdisabled(=|\s|>)/);
    expect(item).toContain('aria-busy="true"');
    expect(item).toContain('Preparing…');
  });
});

describe('PreviewToolbar busy action', () => {
  const props = {
    eyebrow: 'Invoice preview',
    title: 'Invoice INV-0007',
    titleId: 'invoice-preview-title',
    onClose: () => {},
    closeLabel: 'Close invoice preview',
  };
  const download = (busy: boolean) => ({
    label: 'Download',
    icon: <span />,
    onClick: () => {},
    busy,
    busyLabel: 'Preparing…',
    busyTitle: 'Preparing PDF',
  });

  test('a busy Download stays focusable: aria-disabled, no disabled attribute, keeps its width', () => {
    const html = renderToStaticMarkup(<PreviewToolbar {...props} phone={false} primary={{ label: 'Share', icon: <span />, onClick: () => {} }} secondary={[download(true)]} />);
    const button = html.match(/<button[^>]*aria-busy="true"[^>]*>/)?.[0] ?? '';
    expect(button).toContain('aria-disabled="true"');
    expect(button).toContain('aria-busy="true"');
    expect(button).toContain('button--keep-width');
    expect(button).toContain('is-busy');
    expect(button).not.toMatch(/\sdisabled(=|\s|>)/);
    expect(html).toMatch(/<span class="sr-only" role="status" aria-live="polite">Preparing PDF<\/span>/);
  });

  test('an idle Download is enabled, has the same width class, and the live region is empty', () => {
    const html = renderToStaticMarkup(<PreviewToolbar {...props} phone={false} primary={{ label: 'Share', icon: <span />, onClick: () => {} }} secondary={[download(false)]} />);
    const button = html.match(/<button[^>]*aria-label="Download"[^>]*>/)?.[0] ?? '';
    expect(button).toContain('button--keep-width');
    expect(button).not.toContain('aria-disabled');
    expect(html).toMatch(/<span class="sr-only" role="status" aria-live="polite"><\/span>/);
  });

  test('a really disabled action (Print with no PDF) still uses disabled', () => {
    const html = renderToStaticMarkup(<PreviewToolbar {...props} phone={false} primary={{ label: 'Share', icon: <span />, onClick: () => {} }} secondary={[{ label: 'Print', icon: <span />, onClick: () => {}, disabled: true }]} />);
    expect(html.match(/<button[^>]*aria-label="Print"[^>]*>/)?.[0]).toMatch(/\sdisabled(=|\s|>)/);
  });

  test('the live region is there on a phone too', () => {
    const html = renderToStaticMarkup(<PreviewToolbar {...props} phone primary={download(true)} />);
    expect(html).toContain('>Preparing PDF</span>');
    expect(html.match(/<button[^>]*aria-busy="true"[^>]*>/)?.[0]).not.toMatch(/\sdisabled(=|\s|>)/);
  });
});
