import type { CSSProperties, ReactNode } from 'react';
import { Check } from 'lucide-react';
import type { InvoiceAccent, InvoiceDesign, InvoiceDesignChoice, InvoiceLogoPosition } from '../types/api';
import { accentInfo, INVOICE_ACCENTS, INVOICE_DESIGNS, INVOICE_LOGO_POSITIONS } from '../utils/invoiceDesign';

type InvoiceDesignCardProps = {
  value: InvoiceDesignChoice;
  onChange: (next: InvoiceDesignChoice) => void;
  hasLogo: boolean;
  saving: boolean;
  dirty: boolean;
  onPreview: () => void;
  onSave: () => void;
};

// Thumbnails are small CSS sketches of an A4 sheet. `i` is a text line,
// `b` is a block (box, band or logo tile). Positions are percentages of the sheet.
const line = (key: string, style: CSSProperties) => <i key={key} style={style} />;
const block = (key: string, style: CSSProperties) => <b key={key} style={style} />;

const INK = 'var(--invoice-design-ink)';
const RULE = 'var(--invoice-design-rule)';

function StandardSheet({ accent }: { accent: string }) {
  return (
    <div className="invoice-design__sheet" aria-hidden="true">
      {block('logo', { left: '8%', width: '9%', top: '6%', height: '7%', background: 'var(--invoice-design-fill)', borderRadius: 2 })}
      {line('tag', { right: '8%', width: '16%', top: '7%', height: 3, background: accent })}
      {line('t2', { right: '8%', width: '14%', top: '12%' })}
      {line('t3', { right: '8%', width: '14%', top: '15%' })}
      {line('h1', { left: '8%', width: '22%', top: '22%', background: INK, height: 3 })}
      {line('h2', { left: '8%', width: '16%', top: '26%' })}
      {line('h3', { left: '8%', width: '12%', top: '29%' })}
      {block('bill', { left: '10%', width: '34%', top: '33%', height: '9%', border: '1px solid var(--invoice-design-soft)', borderRadius: 2 })}
      {line('rule', { left: '8%', right: '8%', top: '45%', height: 1, background: 'var(--invoice-design-soft)' })}
      {block('th', { left: '8%', right: '8%', top: '47%', height: '5%', background: 'var(--invoice-design-fill)' })}
      {[0, 1, 2, 3].map((r) => (
        <span key={r}>
          {line(`a${r}`, { left: '10%', width: '34%', top: `${56 + r * 5.5}%` })}
          {line(`b${r}`, { right: '10%', width: '12%', top: `${56 + r * 5.5}%` })}
        </span>
      ))}
      {block('tot', { right: '8%', width: '34%', top: '81%', height: '8%', border: '1px solid var(--invoice-design-soft)', borderRadius: 2 })}
      {line('t4', { right: '11%', width: '14%', top: '85%', background: INK, height: 3 })}
      {line('f1', { left: '8%', width: '24%', top: '94%' })}
    </div>
  );
}

function ModernSheet({ accent, centre }: { accent: string; centre: boolean }) {
  return (
    <div className="invoice-design__sheet" aria-hidden="true">
      {block('band', { left: 0, right: 0, top: 0, height: '21%', background: accent })}
      {centre ? (
        <>
          {block('logo', { left: '41%', width: '18%', top: '3.5%', height: '10%', background: 'var(--invoice-design-paper)', opacity: 0.9, borderRadius: 2 })}
          {line('n', { left: '30%', width: '40%', top: '16%', background: 'var(--invoice-design-paper)', opacity: 0.85 })}
        </>
      ) : (
        <>
          {block('logo', { left: '7%', width: '12%', top: '5%', height: '11%', background: 'var(--invoice-design-paper)', opacity: 0.9, borderRadius: 2 })}
          {line('n1', { left: '23%', width: '30%', top: '8%', background: 'var(--invoice-design-paper)' })}
          {line('n2', { left: '23%', width: '22%', top: '12.5%', background: 'var(--invoice-design-paper)', opacity: 0.8 })}
          {line('tx', { right: '8%', width: '20%', top: '9%', background: 'var(--invoice-design-paper)', height: 3 })}
        </>
      )}
      {line('b1', { left: '8%', width: '26%', top: '27%', background: RULE })}
      {line('b2', { left: '8%', width: '20%', top: '31%' })}
      {line('b3', { right: '8%', width: '22%', top: '27%' })}
      {line('b4', { right: '8%', width: '16%', top: '31%' })}
      {block('th', { left: '8%', right: '8%', top: '38%', height: '7%', background: accent, opacity: 0.18, borderRadius: 2 })}
      {[0, 1, 2, 3].map((r) => (
        <span key={r}>
          {line(`a${r}`, { left: '11%', width: '34%', top: `${50 + r * 7}%` })}
          {line(`b${r}`, { right: '11%', width: '14%', top: `${50 + r * 7}%` })}
          {line(`r${r}`, { left: '8%', right: '8%', top: `${53 + r * 7}%`, height: 1, background: 'var(--invoice-design-fill)' })}
        </span>
      ))}
      {block('total', { right: '8%', width: '44%', top: '80%', height: '8%', background: accent, borderRadius: 3 })}
      {line('tl', { right: '11%', width: '20%', top: '83%', background: 'var(--invoice-design-paper)' })}
    </div>
  );
}

/** Black and white on purpose: Classic has no accent colour. */
function ClassicSheet({ centre }: { centre: boolean }) {
  const col = (x: number) => block(`c${x}`, { left: `${x}%`, top: '31%', height: '42%', borderLeft: `1px solid ${RULE}` });
  return (
    <div className="invoice-design__sheet" aria-hidden="true">
      {block('frame', { inset: '5%', border: `1.5px solid ${INK}` })}
      {block('head', { left: '5%', right: '5%', top: '5%', height: '15%', borderBottom: `1.5px solid ${INK}` })}
      {centre ? (
        <>
          {block('logo', { left: '41%', width: '18%', top: '7%', height: '8%', background: 'var(--invoice-design-soft)', borderRadius: 2 })}
          {line('n', { left: '12%', width: '22%', top: '9%', background: INK })}
          {line('n2', { left: '12%', width: '18%', top: '13%' })}
          {line('tx', { left: '38%', width: '24%', top: '17%', background: INK, height: 3 })}
        </>
      ) : (
        <>
          {block('logo', { left: '7%', width: '11%', top: '7%', height: '11%', background: 'var(--invoice-design-soft)', borderRadius: 2 })}
          {line('n', { left: '21%', width: '28%', top: '9%', background: INK })}
          {line('n2', { left: '21%', width: '22%', top: '13%' })}
          {line('tx', { right: '9%', width: '22%', top: '11%', background: INK, height: 3 })}
        </>
      )}
      {block('meta', { left: '5%', right: '5%', top: '20%', height: '11%', borderBottom: `1px solid ${RULE}` })}
      {block('metav', { left: '50%', top: '20%', height: '11%', borderLeft: `1px solid ${RULE}` })}
      {line('m1', { left: '9%', width: '24%', top: '24%' })}
      {line('m2', { left: '55%', width: '22%', top: '24%' })}
      {block('th', { left: '5%', right: '5%', top: '31%', height: '8%', background: 'var(--invoice-design-fill)', borderBottom: `1px solid ${RULE}` })}
      {[14, 34, 64, 80].map(col)}
      {block('foot', { left: '5%', right: '5%', top: '73%', height: '8%', borderTop: `1px solid ${RULE}`, borderBottom: `1px solid ${RULE}` })}
      {[0, 1, 2].map((r) => (
        <span key={r}>
          {line(`a${r}`, { left: '17%', width: '30%', top: `${42 + r * 7}%` })}
          {line(`b${r}`, { left: '83%', width: '11%', top: `${42 + r * 7}%` })}
        </span>
      ))}
      {line('tot', { left: '67%', width: '26%', top: '76%', background: INK })}
      {line('d1', { left: '9%', width: '30%', top: '85%' })}
      {line('d2', { left: '9%', width: '22%', top: '89%' })}
    </div>
  );
}

function Sheet({ design, accentHex, centre }: { design: InvoiceDesign; accentHex: string; centre: boolean }) {
  if (design === 'modern') return <ModernSheet accent={accentHex} centre={centre} />;
  if (design === 'classic') return <ClassicSheet centre={centre} />;
  return <StandardSheet accent={accentInfo('blue').hex} />;
}

export default function InvoiceDesignCard({
  value,
  onChange,
  hasLogo,
  saving,
  dirty,
  onPreview,
  onSave,
}: InvoiceDesignCardProps) {
  const design = value.invoice_design;
  const accent = accentInfo(value.invoice_accent);
  const centre = value.invoice_logo_position === 'centre';
  const set = (patch: Partial<InvoiceDesignChoice>) => onChange({ ...value, ...patch });

  let accentSection: ReactNode;
  if (design === 'modern') {
    accentSection = (
      <div>
        <span className="invoice-design__label" id="invoice-design-accent-label">Accent colour: {accent.label}</span>
        <div className="invoice-design__swatches" role="radiogroup" aria-labelledby="invoice-design-accent-label">
          {INVOICE_ACCENTS.map((a) => {
            const selected = a.value === value.invoice_accent;
            return (
              <button
                key={a.value}
                type="button"
                role="radio"
                aria-checked={selected}
                aria-label={a.label}
                title={a.label}
                className={`invoice-design__swatch${selected ? ' is-selected' : ''}`}
                onClick={() => set({ invoice_accent: a.value as InvoiceAccent })}
              >
                <span className="invoice-design__swatch-dot" style={{ background: a.hex }} />
                <Check size={18} strokeWidth={3.2} aria-hidden="true" />
              </button>
            );
          })}
        </div>
      </div>
    );
  } else {
    accentSection = (
      <p className="invoice-design__note">
        {design === 'classic'
          ? 'Classic prints in black and white, so it has no accent colour.'
          : 'Standard keeps the logo on the left and has no accent colour.'}
      </p>
    );
  }

  return (
    <article className="panel stack invoice-design">
      <div>
        <p className="eyebrow">Invoice design</p>
        <h3 className="nav-panel__title">How your bills look</h3>
        <p className="muted-text invoice-design__intro">
          Pick a look for printed and downloaded invoices. Your customers see it on PDFs, emails and share links.
        </p>
      </div>

      <div className="invoice-design__grid" role="radiogroup" aria-label="Invoice design">
        {INVOICE_DESIGNS.map((d) => {
          const selected = d.value === design;
          return (
            <label key={d.value} className={`invoice-design__card${selected ? ' is-selected' : ''}`}>
              <input
                type="radio"
                name="invoice-design"
                value={d.value}
                checked={selected}
                onChange={() => set({ invoice_design: d.value })}
                aria-label={`${d.label}. ${d.description}`}
              />
              <Sheet design={d.value} accentHex={accent.hex} centre={centre} />
              <span className="invoice-design__name">{d.label}</span>
              <span className="invoice-design__desc">{d.description}</span>
              <span className={`invoice-design__selected${selected ? '' : ' invoice-design__selected--off'}`}>
                {selected ? <Check size={16} strokeWidth={3.2} aria-hidden="true" /> : null}
                {selected ? 'Selected' : ''}
              </span>
            </label>
          );
        })}
      </div>

      {accentSection}

      {design !== 'standard' ? (
        <div>
          <span className="invoice-design__label" id="invoice-design-logo-label">Logo position</span>
          <div className="invoice-feed-view__view-tabs invoice-design__segmented" role="radiogroup" aria-labelledby="invoice-design-logo-label">
            {INVOICE_LOGO_POSITIONS.map((p) => {
              const selected = p.value === value.invoice_logo_position;
              return (
                <button
                  key={p.value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  className={`button button--small ${selected ? 'button--primary' : 'button--ghost'}`}
                  onClick={() => set({ invoice_logo_position: p.value as InvoiceLogoPosition })}
                >
                  {p.label}
                </button>
              );
            })}
          </div>
          {!hasLogo ? <p className="invoice-design__note invoice-design__hint">Add a logo above to see it here.</p> : null}
        </div>
      ) : null}

      <div className="invoice-design__actions">
        <button type="button" className="button button--secondary" onClick={onPreview}>
          Preview with sample bill
        </button>
      </div>

      <p className="invoice-design__note">A4 bills only. A5 and roll-printer (thermal) bills keep today&apos;s look.</p>

      <div className="form-save-bar">
        <button
          type="button"
          className={`button button--primary${saving ? ' is-busy' : ''}`}
          onClick={onSave}
          disabled={!dirty || saving}
          aria-busy={saving}
        >
          {saving ? 'Saving…' : 'Save invoice design'}
        </button>
        <span className="form-save-bar__status" role="status">
          {dirty ? 'You have unsaved changes' : 'All changes saved'}
        </span>
      </div>
    </article>
  );
}
