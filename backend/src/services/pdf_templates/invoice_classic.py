"""The Classic A4 sales invoice (#1307): the whole bill in one ruled box, black on
white, the way accountants know it from Tally prints. Per-line CGST and SGST (or
IGST) amounts, totals inside the item table, an HSN/SAC-wise tax summary and
"for <Company> / Authorised Signatory". Layout and values from Naina's v2/v3
mockups on #1307.

The accent colour never applies here: Classic prints in black and white. The
logo keeps its own colours.
"""

from __future__ import annotations

from src.core.currency import resolve_currency_code
from src.models.company_account import CompanyAccount
from src.models.invoice import Invoice
from src.models.product import Product
from src.services.pdf_paper import page_css

from .builders import (
    _build_pdf_payment_details_html,
    _e,
    _pdf_display_quantity,
    _pdf_display_unit,
    _pdf_unit_price,
    invoice_cancellation_html,
)
from .design_parts import (
    after_tax_lines,
    amount_in_words,
    bill_tax,
    build_hsn_summary,
    buyer_state_code,
    invoice_date_text,
    item_sub_lines_html,
    line_tax,
    logo_img,
    money,
    multiline_html,
    page_footer_css,
    rate,
    rule48_copy_label,
    seller_state_code,
    serials_by_line,
    source_challan_text,
    state_name,
    terms_lines,
)
from .invoice_design import InvoiceDesign
from .purchase_template import _extract_pan_from_gstin

# Column widths (%), from Naina's v3 answer 7. Each list sums to 100.
# Sl, Description, HSN/SAC, GST %, Quantity, Rate, per, Taxable Value, <tax amount columns>
CLASSIC_COLUMNS_INTRA = [4, 27, 8, 6, 10, 9, 5, 11, 10, 10]
CLASSIC_COLUMNS_INTER = [4, 31, 8, 6, 10, 10, 5, 13, 13]


# 10mm at the foot (was 6mm) so the page number sits where a printer can reach it.
CLASSIC_A4_MARGIN = "8mm 9mm 10mm"


def _colgroup(widths: list[float]) -> str:
    return "<colgroup>" + "".join(f'<col style="width: {w}%;" />' for w in widths) + "</colgroup>"


CLASSIC_CSS = """
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    font-family: -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, 'Noto Sans', 'Noto Sans Devanagari', sans-serif;
    font-size: 9px; color: #000000; line-height: 1.4;
  }
  .box { border: 1px solid #000000; }
  .title { position: relative; text-align: center; font-size: 15px; font-weight: 700; letter-spacing: 0.12em; padding: 5px 0 4px; border-bottom: 1px solid #000000; }
  .title .copy { position: absolute; right: 8px; top: 8px; font-size: 8px; font-weight: 400; letter-spacing: 0; font-style: italic; }
  .title img.logo { display: block; margin: 0 auto 4px; max-height: 40px; max-width: 160px; object-fit: contain; }
  table { border-collapse: collapse; width: 100%; }
  th, td { padding: 3px 5px; vertical-align: top; }
  table.head { table-layout: fixed; border-bottom: 1px solid #000000; }
  table.head > tbody > tr > td.parties { width: 51%; border-right: 1px solid #000000; padding: 0; }
  table.head > tbody > tr > td.metacell { padding: 0; }
  .blk { padding: 4px 7px 5px; }
  .blk + .blk { border-top: 1px solid #000000; }
  .blk .lab { font-size: 7.5px; font-style: italic; margin-bottom: 1px; }
  .blk .nm { font-size: 11px; font-weight: 700; }
  .blk p { font-size: 9px; overflow-wrap: anywhere; }
  table.seller { table-layout: auto; }
  table.seller td { padding: 0; }
  table.seller td.logocell { width: 1%; padding-right: 9px; }
  table.seller img.logo { max-height: 40px; max-width: 100px; object-fit: contain; display: block; margin-top: 1px; }
  table.meta { table-layout: fixed; }
  table.meta td { padding: 3px 7px; border-bottom: 1px solid #000000; }
  table.meta td.odd { border-right: 1px solid #000000; }
  table.meta tr.last td { border-bottom: 0; }
  table.meta .k { font-size: 7.5px; display: block; }
  table.meta .v { font-size: 10px; font-weight: 700; overflow-wrap: anywhere; }
  table.lines { table-layout: fixed; }
  .lines th { border-bottom: 1px solid #000000; text-align: center; font-weight: 400; font-size: 8.5px; padding: 4px 5px; line-height: 1.2; }
  .lines td, .lines th { border-left: 1px solid #000000; }
  .lines td:first-child, .lines th:first-child { border-left: 0; }
  .lines tr.li { break-inside: avoid; page-break-inside: avoid; }
  .lines tr.li td { padding-bottom: 5px; }
  .lines td.r, .lines td.c { white-space: nowrap; }
  .lines td.item { overflow-wrap: anywhere; }
  .lines td.item b { display: block; }
  .lines .sub { display: block; font-size: 8px; line-height: 1.35; margin-top: 1px; }
  .lines .sub.desc { font-style: italic; }
  .sn { white-space: nowrap; }
  .lines tr.sum td { padding: 2px 5px; }
  .lines tr.sum.first td { border-top: 1px solid #000000; }
  .lines tr.grand td { border-top: 1px solid #000000; font-size: 11px; font-weight: 700; padding: 4px 5px; }
  .lines .tax-lab { text-align: right; font-style: italic; font-weight: 700; }
  .lines .tot-lab { text-align: right; font-weight: 700; }
  .r { text-align: right; } .c { text-align: center; }
  .words { border-top: 1px solid #000000; padding: 4px 7px; }
  .words table td { padding: 0; }
  .words .lab { font-size: 7.5px; }
  .words b { font-size: 10.5px; }
  .words .eoe { font-size: 8px; font-style: italic; text-align: right; vertical-align: top; width: 60px; }
  table.hsn { table-layout: fixed; break-inside: avoid; page-break-inside: avoid; }
  .hsn th, .hsn td { border-left: 1px solid #000000; border-top: 1px solid #000000; padding: 2px 5px; font-size: 8.5px; }
  .hsn th:first-child, .hsn td:first-child { border-left: 0; }
  .hsn th { font-weight: 400; text-align: center; line-height: 1.2; }
  .hsn td.r { white-space: nowrap; }
  .hsn tr.tot td { font-weight: 700; }
  .taxwords { border-top: 1px solid #000000; padding: 3px 7px; font-size: 8.5px; }
  .refnotes { border-top: 1px solid #000000; padding: 3px 7px 4px; font-size: 8.5px; overflow-wrap: anywhere; }
  .refnotes .lab { text-decoration: underline; }
  table.bottom { table-layout: fixed; border-top: 1px solid #000000; break-inside: avoid; page-break-inside: avoid; }
  table.bottom td.decl { width: 57%; padding: 4px 7px 6px; border-right: 1px solid #000000; }
  .decl h5 { font-size: 8.5px; text-decoration: underline; font-weight: 400; margin-bottom: 1px; }
  .decl .terms div { font-size: 8.5px; overflow-wrap: anywhere; }
  .decl .pay { margin-top: 7px; padding-top: 5px; border-top: 1px dashed #000000; }
  .decl .pay h5 { margin-bottom: 2px; }
  .invoice-sheet__pay-panel { display: flex; align-items: flex-start; }
  .invoice-sheet__pay-accounts { flex: 1 1 auto; min-width: 0; }
  .invoice-sheet__bank-account + .invoice-sheet__bank-account { margin-top: 4px; padding-top: 4px; border-top: 1px dotted #000000; }
  .invoice-sheet__bank-rows { border-collapse: collapse; }
  .invoice-sheet__bank-rows th { text-align: left; font-weight: 400; font-size: 8.5px; padding: 0 8px 0 0; width: 62px; vertical-align: top; }
  .invoice-sheet__bank-rows td { font-size: 9px; padding: 0; overflow-wrap: anywhere; }
  .invoice-sheet__bank-key { font-weight: 700; }
  .pay-qr { flex: 0 0 104px; text-align: center; margin-left: 6px; }
  .pay-qr__title { font-size: 8.5px; font-weight: 700; margin-bottom: 2px; }
  /* About 26mm: above the ~25mm a printed QR needs to scan. */
  .pay-qr__img { width: 100px; height: 100px; display: block; margin: 0 auto 2px; border: 1px solid #000000; image-rendering: pixelated; }
  .pay-qr__hint { font-size: 7px; line-height: 1.25; }
  table.bottom td.sign { padding: 5px 7px; text-align: right; height: 150px; vertical-align: top; }
  .sign .for { font-size: 10px; overflow-wrap: anywhere; }
  .sign .for b { font-size: 10.5px; }
  .sign .space { height: 90px; }
  .sign .auth { border-top: 1px solid #000000; padding-top: 3px; font-size: 9px; margin-left: 30px; text-align: center; }
  .foot { text-align: center; font-size: 8px; padding-top: 4px; }
"""


def build_classic_invoice_html(
    invoice: Invoice,
    products: list[Product],
    bank_accounts: list[CompanyAccount],
    *,
    design: InvoiceDesign,
    copy_number: int = 1,
    show_sku: bool = True,
    serials: dict[int, list[str]] | None = None,
    pay_qr_html: str = "",
    interstate_supply: bool,
) -> str:
    currency = resolve_currency_code(invoice.company_currency_code)
    cancelled = getattr(invoice, "status", None) == "cancelled"
    tax_inclusive = bool(invoice.tax_inclusive)
    product_map = {p.id: p for p in products}
    items = list(invoice.items or [])
    line_serials = serials_by_line(items, serials)
    inv_number = invoice.invoice_number or f"#{invoice.id}"
    title = "TAX INVOICE" if invoice.ledger_gst else "SALES INVOICE"
    company_name = _e(invoice.company_name) or "Company not set"
    m = lambda v: money(v, currency, symbol=False)  # noqa: E731

    centre_logo = logo_img(invoice, "logo") if design.logo_position == "centre" else ""
    left_logo = logo_img(invoice, "logo") if design.logo_position != "centre" else ""

    # --- seller / buyer / consignee -------------------------------------
    seller_lines = []
    if (invoice.company_address or "").strip():
        seller_lines.append(_e(invoice.company_address.strip()))
    if invoice.company_additional_info:
        seller_lines.append(multiline_html(invoice.company_additional_info))
    if invoice.company_gst:
        pan = _extract_pan_from_gstin(invoice.company_gst)
        seller_lines.append(
            f"GSTIN/UIN: <b>{_e(invoice.company_gst)}</b>" + (f" &nbsp; PAN: {_e(pan)}" if pan else "")
        )
    seller_state = seller_state_code(invoice)
    if seller_state:
        seller_lines.append(f"State Name : {_e(state_name(seller_state))}, Code : {seller_state}")
    contact = []
    if invoice.company_phone:
        contact.append(f"Phone: {_e(invoice.company_phone)}")
    if invoice.company_email:
        contact.append(f"E-Mail: {_e(invoice.company_email)}")
    if contact:
        seller_lines.append(" &nbsp; ".join(contact))
    if invoice.company_website:
        seller_lines.append(_e(invoice.company_website))
    seller_body = f'<div class="nm">{company_name}</div>' + "".join(f"<p>{x}</p>" for x in seller_lines)
    if left_logo:
        seller_body = (
            f'<table class="seller"><tr><td class="logocell">{left_logo}</td><td>{seller_body}</td></tr></table>'
        )
    seller = f'<div class="blk">{seller_body}</div>'

    buyer_lines = []
    if (invoice.ledger_address or "").strip():
        buyer_lines.append(_e(invoice.ledger_address.strip()))
    if invoice.ledger_gst:
        buyer_lines.append(f"GSTIN/UIN: <b>{_e(invoice.ledger_gst)}</b>")
    buyer_state = buyer_state_code(invoice)
    if buyer_state:
        buyer_lines.append(f"State Name : {_e(state_name(buyer_state))}, Code : {buyer_state}")
    if invoice.ledger_phone:
        buyer_lines.append(f"Phone: {_e(invoice.ledger_phone)}")
    buyer = (
        f'<div class="blk"><div class="lab">Buyer (Bill to)</div><div class="nm">{_e(invoice.ledger_name) or "Unknown ledger"}</div>'
        + "".join(f"<p>{x}</p>" for x in buyer_lines) + "</div>"
    )
    consignee = ""
    if invoice.shipping_address:
        ship_name = f'<div class="nm">{_e(invoice.shipping_address_label)}</div>' if invoice.shipping_address_label else ""
        consignee = (
            f'<div class="blk"><div class="lab">Consignee (Ship to)</div>{ship_name}<p>{_e(invoice.shipping_address)}</p></div>'
        )

    # --- meta grid -------------------------------------------------------
    pos = getattr(invoice, "place_of_supply", None) or buyer_state
    cells = [("Invoice No.", _e(inv_number)), ("Dated", invoice_date_text(invoice))]
    if invoice.due_date:
        cells.append(("Due date", f"{invoice.due_date:%d %b %Y}"))
    if pos:
        cells.append(("Place of Supply", f"{_e(state_name(pos))} ({_e(pos)})"))
    # Fixed until the invoice has a reverse-charge field (Naina, #1307 v3).
    cells.append(("Reverse Charge", "No"))
    if currency != "INR":
        cells.append(("Currency", _e(currency)))
    if len(cells) % 2:
        cells.append(("", "&nbsp;"))
    meta_rows = []
    for i in range(0, len(cells), 2):
        (k1, v1), (k2, v2) = cells[i], cells[i + 1]
        meta_rows.append(
            f'<tr><td class="odd"><span class="k">{k1}</span><span class="v">{v1}</span></td>'
            f'<td><span class="k">{k2}</span><span class="v">{v2}</span></td></tr>'
        )
    challan = source_challan_text(invoice)
    if challan:
        meta_rows.append(
            f'<tr><td colspan="2"><span class="k">Delivery Note / Challan No.</span><span class="v">{_e(challan)}</span></td></tr>'
        )
    meta_rows[-1] = meta_rows[-1].replace("<tr>", '<tr class="last">', 1)
    meta = f'<table class="meta">{"".join(meta_rows)}</table>'

    head = f"""
  <table class="head"><tr>
    <td class="parties">{seller}{buyer}{consignee}</td>
    <td class="metacell">{meta}</td>
  </tr></table>"""

    # --- item lines ------------------------------------------------------
    ntax = 1 if interstate_supply else 2
    rows = []
    for idx, (item, item_serials) in enumerate(zip(items, line_serials), start=1):
        prod = product_map.get(item.product_id)
        name = _e(prod.name) if prod else f"Product #{item.product_id}"
        hsn = _e(item.hsn_sac or (prod.hsn_sac if prod else None) or "N/A")
        unit = _e(_pdf_display_unit(getattr(prod, "unit", None) if prod else None))
        qty = _pdf_display_quantity(item.quantity, getattr(prod, "allow_decimal", None) if prod else None)
        split = line_tax(item, interstate_supply)
        tax_cells = (
            f'<td class="r">{m(split.igst)}</td>' if interstate_supply
            else f'<td class="r">{m(split.cgst)}</td><td class="r">{m(split.sgst)}</td>'
        )
        sub = item_sub_lines_html(item, prod, item_serials, currency, tax_inclusive=tax_inclusive, show_sku=show_sku)
        rows.append(
            f'<tr class="li"><td class="c">{idx}</td><td class="item"><b>{name}</b>{sub}</td><td class="c">{hsn}</td>'
            f'<td class="c">{rate(item.gst_rate or 0)}</td><td class="r"><b>{qty} {unit}</b></td>'
            f'<td class="r">{m(_pdf_unit_price(item, tax_inclusive=tax_inclusive))}</td><td class="c">{unit}</td>'
            f'<td class="r"><b>{m(item.taxable_amount or 0)}</b></td>{tax_cells}</tr>'
        )
    summary = build_hsn_summary(items, product_map, interstate_supply)
    tot = summary.total
    blank6 = "<td></td>" * 5
    # The Total row is the bill's own taxable value and tax, as saved, so it and the
    # rows below always add up to Total (incl. GST), old bills included (bill_tax).
    tax = bill_tax(invoice, interstate_supply)
    total_tax_cells = (
        f'<td class="r"><b>{m(tax.igst)}</b></td>' if interstate_supply
        else f'<td class="r"><b>{m(tax.cgst)}</b></td><td class="r"><b>{m(tax.sgst)}</b></td>'
    )
    sum_rows = [
        f'<tr class="sum first"><td></td><td class="tot-lab">Total</td>{blank6}'
        f'<td class="r"><b>{m(invoice.taxable_amount or 0)}</b></td>{total_tax_cells}</tr>'
    ]
    for line in after_tax_lines(invoice):
        sum_rows.append(
            f'<tr class="sum"><td></td><td class="tax-lab">{_e(line.label)}</td>{blank6}'
            f'<td class="r" colspan="{1 + ntax}"><b>{m(line.amount)}</b></td></tr>'
        )
    grand_label = "Cancelled invoice total" if cancelled else "Total (incl. GST)"
    sum_rows.append(
        f'<tr class="grand"><td></td><td class="r">{grand_label}</td>{blank6}'
        f'<td class="r" colspan="{1 + ntax}">{_e(money(invoice.total_amount or 0, currency))}</td></tr>'
    )
    if interstate_supply:
        columns = CLASSIC_COLUMNS_INTER
        tax_heads = "<th>IGST Amount</th>"
    else:
        columns = CLASSIC_COLUMNS_INTRA
        tax_heads = "<th>CGST Amount</th><th>SGST Amount</th>"
    rate_head = "Rate (incl. tax)" if tax_inclusive else "Rate"
    lines_table = f"""
  <table class="lines">
    {_colgroup(columns)}
    <thead><tr><th>Sl No.</th><th>Description of Goods</th><th>HSN/SAC</th><th>GST %</th><th>Quantity</th><th>{rate_head}</th><th>per</th><th>Taxable Value</th>{tax_heads}</tr></thead>
    <tbody>{"".join(rows)}{"".join(sum_rows)}</tbody>
  </table>"""

    words = f"""
  <div class="words"><table><tr>
    <td><span class="lab">Amount Chargeable (in words)</span><br><b>{_e(amount_in_words(invoice.total_amount or 0, currency))}</b></td>
    <td class="eoe">E. &amp; O.E</td>
  </tr></table></div>"""

    # --- HSN summary -----------------------------------------------------
    hsn_rows = []
    for row in summary.rows:
        if interstate_supply:
            t = f'<td class="r">{rate(row.igst_rate)}</td><td class="r">{m(row.igst)}</td>'
        else:
            t = (f'<td class="r">{rate(row.half_rate)}</td><td class="r">{m(row.cgst)}</td>'
                 f'<td class="r">{rate(row.half_rate)}</td><td class="r">{m(row.sgst)}</td>')
        hsn_rows.append(f'<tr><td>{_e(row.hsn)}</td><td class="r">{m(row.taxable)}</td>{t}<td class="r">{m(row.tax)}</td></tr>')
    if interstate_supply:
        hsn_head = ('<tr><th rowspan="2">HSN/SAC</th><th rowspan="2">Taxable Value</th><th colspan="2">Integrated Tax (IGST)</th>'
                    '<th rowspan="2">Total Tax Amount</th></tr><tr><th>Rate</th><th>Amount</th></tr>')
        hsn_total = (f'<tr class="tot"><td class="r">Total</td><td class="r">{m(tot.taxable)}</td><td></td>'
                     f'<td class="r">{m(tot.igst)}</td><td class="r">{m(tot.tax)}</td></tr>')
        hsn_cols = [20, 22, 14, 22, 22]
    else:
        hsn_head = ('<tr><th rowspan="2">HSN/SAC</th><th rowspan="2">Taxable Value</th><th colspan="2">Central Tax (CGST)</th>'
                    '<th colspan="2">State Tax (SGST)</th><th rowspan="2">Total Tax Amount</th></tr>'
                    '<tr><th>Rate</th><th>Amount</th><th>Rate</th><th>Amount</th></tr>')
        hsn_total = (f'<tr class="tot"><td class="r">Total</td><td class="r">{m(tot.taxable)}</td><td></td><td class="r">{m(tot.cgst)}</td>'
                     f'<td></td><td class="r">{m(tot.sgst)}</td><td class="r">{m(tot.tax)}</td></tr>')
        hsn_cols = [14, 17, 9, 15, 9, 15, 21]
    hsn = f"""
  <table class="hsn">{_colgroup(hsn_cols)}<thead>{hsn_head}</thead><tbody>{"".join(hsn_rows)}{hsn_total}</tbody></table>
  <div class="taxwords">Tax Amount (in words) : <b>{_e(amount_in_words(tot.tax, currency))}</b></div>"""

    reference_notes = ""
    if invoice.reference_notes:
        reference_notes = (
            f'<div class="refnotes"><span class="lab">Reference notes</span>: {_e(invoice.reference_notes)}</div>'
        )

    # --- declaration, bank, signature ------------------------------------
    terms = terms_lines(invoice)
    terms_html = (
        '<h5>Declaration / Terms &amp; Conditions</h5><div class="terms">'
        + "".join(f"<div>{_e(line)}</div>" for line in terms) + "</div>"
        if terms else ""
    )
    payment = _build_pdf_payment_details_html(bank_accounts, "" if cancelled else pay_qr_html)
    pay_html = f'<div class="pay"><h5>Company\'s Bank Details</h5>{payment}</div>' if payment else ""
    if pay_html and not terms_html:
        pay_html = pay_html.replace('class="pay"', 'class="pay" style="margin-top: 0; padding-top: 0; border-top: 0;"', 1)
    bottom = f"""
  <table class="bottom"><tr>
    <td class="decl">{terms_html}{pay_html}</td>
    <td class="sign"><div class="for">for <b>{company_name}</b></div><div class="space"></div><div class="auth">Authorised Signatory</div></td>
  </tr></table>"""

    logo_class = "invoice-sheet--logo-centre" if design.logo_position == "centre" else "invoice-sheet--logo-left"
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  {page_css("a4", a4_margin=CLASSIC_A4_MARGIN)}
  {page_footer_css(inv_number, "#000000")}
{CLASSIC_CSS}</style>
</head>
<body>
<div class="invoice-sheet invoice-sheet--classic {logo_class}">
{invoice_cancellation_html(invoice)}
<div class="box">
  <div class="title">{centre_logo}{title}<span class="copy">{_e(rule48_copy_label(copy_number))}</span></div>
  {head}
  {lines_table}
  {words}
  {hsn}
  {reference_notes}
  {bottom}
</div>
<div class="foot">This is a Computer Generated Invoice</div>
</div>
</body>
</html>"""
