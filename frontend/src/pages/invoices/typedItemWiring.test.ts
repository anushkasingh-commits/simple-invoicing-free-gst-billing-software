import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { useInvoiceComposerStore } from '../../store/useInvoiceComposerStore';

/* #1297. The tests run without a DOM, so the wiring between the item box, the
   page and the add-item sheet is read from the source. */
const source = (file: string) => readFileSync(fileURLToPath(new URL(file, import.meta.url)), 'utf8');
const page = source('./InvoicesPageView.tsx');
const box = source('../../components/ProductCombobox.tsx');

describe('the bill line keeps what was typed in its item box', () => {
  it('hands the typed text to the page and says when the box is left with it', () => {
    expect(page).toContain('onQueryChange={(text) => setTypedName(item.id, text)}');
    expect(page).toContain('onLeaveUnpicked={(text) => runAfterPress(item.id, () => void checkTypedName(item.id, text, true))}');
    expect(box).toMatch(/if \(match\.kind === 'exact'\) handleSelect\(match\.product, 'typed'\);\s*else onLeaveUnpicked\?\.\(query\);/);
  });

  it('opens the list on the matches when a box holding typed text is focused', () => {
    expect(box).toContain('onFocus={handleFocus}');
    expect(box).toMatch(/const filter = filtersOnFocus\(query,/);
    expect(box).toContain('setSearching(filter);');
  });

  it('picks exact matches on Create invoice before the fields are checked', () => {
    const submit = page.slice(page.indexOf('async function handleSubmitInvoice'));
    const pick = submit.indexOf('matchTypedItem(item.typedName');
    const check = submit.indexOf('checkValidity()');
    expect(pick).toBeGreaterThan(0);
    expect(pick).toBeLessThan(check);
  });
});

/* Follow-up to #1298: the page must say "picked by the page" at every place it
   auto-picks, or a typed price is overwritten. Each call site is checked on its own. */
describe('auto-picks keep a typed price', () => {
  it('passes byPage when the box is left with an exact name', () => {
    expect(page).toContain('pickLineProduct(itemId, match.product, true);');
  });

  it('passes byPage when Create invoice picks exact names', () => {
    expect(page).toContain("if (match.kind === 'exact') pickLineProduct(item.id, match.product, true);");
  });

  it('passes byPage when the box picked the item by its typed text, not from the list', () => {
    expect(page).toContain("onChange={(_productId, newProduct, how) => pickLineProduct(item.id, newProduct, how === 'typed')}");
  });

  it('applies byPage through linePickedWith', () => {
    expect(page).toContain('? linePickedWith(item, product, byPage)');
  });

  it('keeps the typed cost on a purchase after Add', () => {
    expect(page).toContain('unit_price: priceAfterAdd(item.unit_price, product.price, isSaleLike, Boolean(item.productId))');
  });
});

describe('"Add … as a new item"', () => {
  it('opens the sheet with the line\'s price from the first-item button', () => {
    expect(page).toContain(
      '<FirstItemButton id={`invoice-product-${item.id}`} onClick={() => openProductCreateFromLine(\'\', item.id, sheetPriceFromLine(item, isSaleLike))} />',
    );
  });

  it('opens the sheet with the line\'s name and price, marked as the line\'s button', () => {
    expect(page).toContain("onAdd={() => openProductCreateFromLine(item.typedName?.trim() ?? '', item.id, sheetPriceFromLine(item, isSaleLike), true)}");
    useInvoiceComposerStore.getState().openProductCreateFromLine('Tata Salt 1kg', 2, ' 28 ', true);
    const state = useInvoiceComposerStore.getState();
    expect([state.productCreateName, state.productCreatePrice, state.productCreateLineId, state.productCreateFromFix])
      .toEqual(['Tata Salt 1kg', '28', 2, true]);
    useInvoiceComposerStore.getState().openProductCreateModal();
    expect(useInvoiceComposerStore.getState().productCreatePrice).toBe('');
    expect(useInvoiceComposerStore.getState().productCreateFromFix).toBe(false);
    useInvoiceComposerStore.getState().closeProductCreateModal();
  });

  it('moves on to the next unsaved line after Save, only when opened from the button', () => {
    expect(page).toContain('if (productCreateFromFix) focusNextUnsavedLine(itemId, rechecked.lines, rechecked.checks);');
    expect(page).toContain("document.getElementById(`invoice-product-${nextId}-fix`)");
    expect(page).toContain("scrollIntoView({ block: 'center'");
  });
});

/* #1374: typing over a picked item drops the pick, on every form that shares the box. */
describe('typing over a picked item drops the pick', () => {
  const modal = source('../../components/CreateInvoiceModal.tsx');
  const challan = source('../DeliveryChallanFormPage.tsx');

  it('the box tells the page on the key that makes the text differ, before the text is stored', () => {
    expect(box).toContain('onUnpick?: (previous: Product | null) => void;');
    expect(box).toMatch(/if \(onUnpick && typingDropsPick\(value, val, selectedProduct\)\) \{\s*unpickedRef\.current = \{ id: value, product: selectedProduct \?\? null \};\s*onUnpick\(selectedProduct \?\? null\);/);
  });

  it('Escape puts the picked item back, as typed so a typed price stays', () => {
    expect(box).toMatch(/if \(dropped && !value\) \{\s*if \(dropped\.product\) handleSelect\(dropped\.product, 'typed'\);\s*else restoreUnknownPick\(dropped\.id\);/);
  });

  it('leaving the box with the old name typed back keeps the pick; the memory goes when the box is left', () => {
    expect(box).toContain("if (previous?.product && !isTypedOver(query, previous.product)) { handleSelect(previous.product, 'typed'); return; }");
    expect(box).toContain('unpickedRef.current = null;');
  });

  it('the cleared pick does not wipe the typed text', () => {
    expect(box).toContain("if (next === '' && unpickedRef.current) return;");
  });

  it('the composer clears the item, the old catalogue price and the serials, keeping them aside', () => {
    expect(page).toContain('onUnpick={(previous) => unpickLine(item.id, previous)}');
    expect(page).toContain('function unpickLine(itemId: number, previous: Product | null) {');
    expect(page).toContain('{ ...lineUnpicked(item, previous?.price), autoFilled: false }');
  });

  it('the Create invoice window and the delivery challan clear the item and the old price, also for an unknown item', () => {
    expect(modal).toContain('onUnpick={(previous) => unpickItem(item.id, previous)}');
    expect(modal).toContain('setItems((c) => c.map((i) => (i.id === id ? lineUnpicked(i, previous?.price) : i)));');
    expect(challan).toContain('onUnpick={(previous) => updateLine(line.id, {');
    expect(challan).toContain('unitPrice: priceAfterUnpick(line.unitPrice, previous?.price),');
  });

  it('the other users of the box keep today\'s behaviour (no onUnpick)', () => {
    for (const file of ['../../components/BOMConfigModal.tsx', 'components/StockUpdateModal.tsx', 'components/SerialPickerModal.tsx', '../marketplace/components/ListingFormModal.tsx', '../analytics/AnalyticsFilters.tsx']) {
      expect(source(file)).not.toContain('onUnpick');
    }
  });
});

/* #1373: the hint waits for the press on a control below the box to end. */
describe('the "isn\'t saved" hint waits for a press to end', () => {
  it('the page holds the check while the box is left by a press, and checks the line again before it shows', () => {
    expect(page).toContain("import { runAfterPress, pressInProgress } from './afterPointerRelease';");
    expect(page).toContain('if (afterPress && !stillTyped()) return;');
  });

  it('a server answer that arrives during a press shows after it', () => {
    expect(page).toContain('if (pressInProgress()) {');
    expect(page).toContain('runAfterPress(itemId, () => { if (stillTyped()) applyTypedMatch(itemId, name, answered); });');
  });

  it('Create invoice checks the typed names at once, not after a press', () => {
    const submit = page.slice(page.indexOf('async function handleSubmitInvoice'));
    expect(submit).toContain('void checkTypedName(item.id, item.typedName ?? \'\')');
  });
});

/* Vikram's review of #1376. */
describe('a pick the page\'s products don\'t have (must 1)', () => {
  it('the box remembers what it picked and uses it when the page\'s products lack it', () => {
    expect(box).toContain('const [picked, setPicked] = useState<Product | null>(null);');
    expect(box).toContain('const selectedProduct = knownPick(products, value, picked);');
    expect(box).toMatch(/function handleSelect\(product: Product, how: 'list' \| 'typed' = 'list'\) \{\s*unpickedRef\.current = null;\s*setPicked\(product\);/);
  });

  it('Escape on an unknown saved item fetches it and puts it back only if nothing happened since', () => {
    expect(box).toContain('void api.get<Product>(`/products/${productId}`)');
    expect(box).toContain('if (latestRequest.current !== requestId || unpickedRef.current?.id !== productId) return;');
  });

  it('all three forms take an unknown previous item', () => {
    const modal = source('../../components/CreateInvoiceModal.tsx');
    const challan = source('../DeliveryChallanFormPage.tsx');
    expect(page).toContain('previous?.price');
    expect(modal).toContain('function unpickItem(id: number, previous: Product | null) {');
    expect(challan).toContain('previous?.price');
  });
});

describe('the challan and the Create invoice window keep a typed price when the box picks (must 2)', () => {
  it('the delivery challan uses autoPickedPrice when the pick is typed', () => {
    const challan = source('../DeliveryChallanFormPage.tsx');
    expect(challan).toContain('onChange={(productId, picked, how) => updateLine(line.id, {');
    expect(challan).toContain("unitPrice: how === 'typed' ? autoPickedPrice(line.unitPrice, picked.price) : String(picked.price),");
  });

  it('the Create invoice window uses autoPickedPrice when the pick is typed', () => {
    const modal = source('../../components/CreateInvoiceModal.tsx');
    expect(modal).toContain('onChange={(_productId, newProduct, how) => pickItem(item.id, newProduct, how)}');
    expect(modal).toContain("unit_price: how === 'typed' ? autoPickedPrice(i.unit_price, product.price) : String(product.price),");
  });
});

describe('serials come back with the same item (must 4)', () => {
  it('the composer puts items on a line through linePickedWith, which gives them back', () => {
    expect(page).toContain('? linePickedWith(item, product, byPage)');
  });

  it('a new item from the add sheet forgets the dropped item', () => {
    expect(page).toContain("typedName: '', autoFilled: false, droppedPick: undefined }");
  });

  it('the Create invoice window clears serials on a pick, except the dropped item\'s own', () => {
    const modal = source('../../components/CreateInvoiceModal.tsx');
    expect(modal).toMatch(/serials: \[\],\s*\.\.\.pickReturned\(i, String\(product\.id\)\),/);
  });
});

/* #1350 should-fix 2 and 3: the Customer box text and the composer load. */
describe('customer typed text and the composer load', () => {
  it('clears the typed text and its ref when the picked customer changes from outside', () => {
    expect(page).toMatch(/useEffect\(\(\) => \{\s*customerTextRef\.current = '';\s*setCustomerText\(''\);\s*\}, \[selectedLedgerId\]\);/);
  });

  it('keeps the picked ledger when the composer load replaces the list', () => {
    expect(page).toContain('keepPickedLedger(loadedLedgers, current, useInvoiceComposerStore.getState().selectedLedgerId)');
    expect(page).not.toContain('setLedgers(composerQuery.data.ledgers)');
  });

  it('asks the server whenever the list is partial and the page has no exact match', () => {
    expect(page).toContain('needsServerLookup(match, ledgersPartial)');
  });
});

/* #1350 must fix (#1252): a press on a save button runs before the Customer box's blur, which puts the
   picked name back and clears the page's text. The page notes the text at the press and refuses on it. */
describe('Create invoice with text typed over a picked customer', () => {
  const submit = page.slice(page.indexOf('async function handleSubmitInvoice'));

  it('notes the Customer box text when the pointer goes down on every save button', () => {
    expect(page.match(/onPointerDown=\{noteCustomerTextAtPress\} onMouseDown=\{noteCustomerTextAtPress\}/g)).toHaveLength(4);
    expect(page).toContain('customerTextAtPressRef.current = customerTextRef.current;');
  });

  it('reads the note, clears it, and refuses or picks before the fields are checked', () => {
    const read = submit.indexOf('typedOverPicked(selectedLedgerId, customerText, customerTextAtPressRef.current)');
    const clear = submit.indexOf("customerTextAtPressRef.current = '';");
    const refuse = submit.indexOf('setCustomerFocus(');
    const check = submit.indexOf('checkValidity()');
    expect(read).toBeGreaterThan(0);
    expect(clear).toBeGreaterThan(read);
    expect(refuse).toBeGreaterThan(clear);
    expect(refuse).toBeLessThan(check);
  });

  it('asks the server when the page may be partial, as the unpicked path does', () => {
    const branch = submit.slice(0, submit.indexOf('checkValidity()'));
    expect(branch).toContain('needsServerLookup(customerMatch, ledgersPartial)');
    expect(branch).toContain('lookUpLedgerName(typedOver)');
  });

  it('drops a stale note when the press is released elsewhere, cancelled, or the keyboard is used', () => {
    for (const event of ["'pointerdown'", "'pointerup'", "'pointercancel'", "'keydown'"]) {
      expect(page).toContain(`document.addEventListener(${event},`);
    }
  });
});
