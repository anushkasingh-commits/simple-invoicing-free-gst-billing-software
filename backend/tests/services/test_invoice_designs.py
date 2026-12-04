"""The Modern and Classic A4 sales invoice designs (#1307).

Builders (HSN/SAC summary, tax split, serials, state lines, copy labels), the
choice of template, and the printed layout read back from WeasyPrint: nothing
runs off the page, no number cell wraps or spills out of its column, an 8-digit
HSN and an IMEI never break, and every number sits on its item-name line.
"""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

import pytest
import weasyprint

from src.models.company import CompanyProfile
from src.models.delivery_challan import DeliveryChallan
from src.models.invoice import Invoice, InvoiceItem
from src.models.product import Product
from src.services import pdf_paper
from src.services.invoice_design_sample import build_sample_invoice
from src.services.pdf_templates import _build_invoice_html, _build_multi_copy_invoice_html
from src.services.pdf_templates.design_parts import (
    RULE48_COPY_LABELS,
    bill_tax,
    build_hsn_summary,
    item_sub_lines_html,
    line_tax,
    rule48_copy_label,
    serials_by_line,
)
from src.services.pdf_templates.builders import line_tax_split
from src.services.pdf_templates.invoice_classic import CLASSIC_COLUMNS_INTER, CLASSIC_COLUMNS_INTRA
from src.services.pdf_templates.invoice_design import (
    INVOICE_ACCENTS,
    InvoiceDesign,
    design_for,
    resolve_design,
)
from src.services.pdf_templates.invoice_modern import (
    MODERN_COLUMNS_INTER,
    MODERN_COLUMNS_INTRA,
    MODERN_HSN_COLUMNS_INTER,
    MODERN_HSN_COLUMNS_INTRA,
)
from tests.services.test_pdf_paper import LOGO, _accounts, _overflows, _products, _walk, make_invoice

MODERN = InvoiceDesign("modern", "blue", "left")
CLASSIC = InvoiceDesign("classic", "blue", "left")
D = Decimal


def _item(product_id=1, hsn="1006", rate="5", taxable="100.00", cgst=None, sgst=None, igst="0", tax=None, **kw):
    taxable = D(taxable)
    if tax is None:
        tax = (taxable * D(rate) / 100).quantize(D("0.01"))
    if cgst is None:
        cgst = tax / 2
    if sgst is None:
        sgst = tax - D(cgst)
    return InvoiceItem(
        product_id=product_id, hsn_sac=hsn, quantity=D("1"), unit_price=taxable, gst_rate=D(rate),
        taxable_amount=taxable, tax_amount=D(tax), cgst_amount=D(cgst), sgst_amount=D(sgst), igst_amount=D(igst),
        line_total=taxable + D(tax), **kw,
    )


# ---------------------------------------------------------------------------
# Design settings
# ---------------------------------------------------------------------------

def test_the_six_accents_are_nainas_colours():
    assert INVOICE_ACCENTS == {
        "blue": ("#1a56db", "#eff6ff", "#afc4f2"),
        "maroon": ("#9f1239", "#fff1f2", "#ddacba"),
        "green": ("#15803d", "#f0fdf4", "#add3bb"),
        "orange": ("#c2410c", "#fff7ed", "#eabcaa"),
        "purple": ("#6d28d9", "#f5f3ff", "#ccb4f2"),
        "black": ("#111827", "#f3f4f6", "#acaeb3"),
    }


def test_missing_or_unknown_values_fall_back_to_the_defaults():
    assert design_for(None) == InvoiceDesign("standard", "blue", "left")
    assert design_for(CompanyProfile(name="x", address="")) == InvoiceDesign("standard", "blue", "left")
    assert resolve_design("minimal", "pink", "right") == InvoiceDesign("standard", "blue", "left")
    assert resolve_design("classic", "maroon", "centre") == InvoiceDesign("classic", "maroon", "centre")


@pytest.mark.parametrize("columns", [MODERN_COLUMNS_INTRA, MODERN_COLUMNS_INTER, MODERN_HSN_COLUMNS_INTRA,
                                     MODERN_HSN_COLUMNS_INTER, CLASSIC_COLUMNS_INTRA, CLASSIC_COLUMNS_INTER])
def test_column_widths_add_up_to_the_page(columns):
    assert abs(sum(columns) - 100) < 0.01


def test_classic_widths_are_nainas_table():
    assert CLASSIC_COLUMNS_INTRA == [4, 27, 8, 6, 10, 9, 5, 11, 10, 10]
    assert CLASSIC_COLUMNS_INTER == [4, 31, 8, 6, 10, 10, 5, 13, 13]


# ---------------------------------------------------------------------------
# Template choice: existing invoices keep their exact PDF
# ---------------------------------------------------------------------------

def test_standard_and_no_design_print_exactly_todays_invoice():
    invoice = make_invoice(3)
    today = _build_invoice_html(invoice, _products(), _accounts())
    assert _build_invoice_html(invoice, _products(), _accounts(), design=None) == today
    assert _build_invoice_html(invoice, _products(), _accounts(), design=InvoiceDesign("standard", "maroon", "centre")) == today
    assert "invoice-sheet--modern" not in today and "invoice-sheet--classic" not in today


@pytest.mark.parametrize("design", [MODERN, CLASSIC])
def test_a5_and_purchase_bills_keep_todays_layout(design):
    invoice = make_invoice(3)
    assert _build_invoice_html(invoice, _products(), _accounts(), paper="a5", design=design) == _build_invoice_html(
        invoice, _products(), _accounts(), paper="a5"
    )
    purchase = make_invoice(3, voucher_type="purchase")
    assert _build_invoice_html(purchase, _products(), [], design=design) == _build_invoice_html(purchase, _products(), [])


@pytest.mark.parametrize("design,marker", [(MODERN, "invoice-sheet--modern"), (CLASSIC, "invoice-sheet--classic")])
def test_an_a4_sales_invoice_prints_in_the_chosen_design(design, marker):
    html = _build_invoice_html(make_invoice(3), _products(), _accounts(), design=design)
    assert marker in html


# ---------------------------------------------------------------------------
# Tax split and the HSN/SAC-wise summary
# ---------------------------------------------------------------------------

def test_hsn_summary_merges_same_hsn_and_rate_and_keeps_order():
    products = {1: Product(id=1, name="a", hsn_sac="8517"), 2: Product(id=2, name="b", hsn_sac="3402")}
    items = [
        _item(1, hsn="8517", rate="18", taxable="19998.00"),
        _item(2, hsn="1006", rate="5", taxable="4500.00"),
        _item(2, hsn="1006", rate="5", taxable="3100.00"),
        _item(2, hsn="1006", rate="12", taxable="1000.00"),  # same HSN, another rate: its own row
        _item(2, hsn=None, rate="18", taxable="660.00"),  # falls back to the product's HSN
        _item(9, hsn=None, rate="18", taxable="50.00"),  # no HSN anywhere: N/A
    ]
    summary = build_hsn_summary(items, products, interstate_supply=False)
    assert [(r.hsn, r.gst_rate, r.taxable) for r in summary.rows] == [
        ("8517", D("18"), D("19998.00")),
        ("1006", D("5"), D("7600.00")),
        ("1006", D("12"), D("1000.00")),
        ("3402", D("18"), D("660.00")),
        ("N/A", D("18"), D("50.00")),
    ]
    rice = summary.rows[1]
    assert (rice.half_rate, rice.cgst, rice.sgst, rice.tax) == (D("2.5"), D("190.00"), D("190.00"), D("380.00"))
    total = summary.total
    assert total.taxable == sum(i.taxable_amount for i in items)
    assert total.tax == sum(i.tax_amount for i in items)
    assert total.cgst == sum(r.cgst for r in summary.rows)


def test_hsn_summary_on_an_interstate_bill_is_igst():
    items = [_item(1, rate="18", taxable="1000.00", cgst="0", sgst="0", igst="180.00", tax="180.00")]
    (row,) = build_hsn_summary(items, {}, interstate_supply=True).rows
    assert (row.igst_rate, row.igst, row.cgst, row.sgst, row.tax) == (D("18"), D("180.00"), 0, 0, D("180.00"))


def test_old_lines_with_only_a_tax_amount_are_split():
    # Lines saved before the split columns existed: CGST + SGST halves, or all IGST.
    old = _item(1, rate="18", taxable="100.00", cgst="0", sgst="0", tax="18.01")
    (row,) = build_hsn_summary([old], {}, interstate_supply=False).rows
    assert (row.cgst, row.sgst, row.half_rate) == (D("9.01"), D("9.00"), D("9"))
    (row,) = build_hsn_summary([old], {}, interstate_supply=True).rows
    assert (row.igst, row.igst_rate) == (D("18.01"), D("18"))


def test_a_zero_rated_line_shows_zero_rates():
    (row,) = build_hsn_summary([_item(1, rate="0", taxable="100.00", tax="0", cgst="0", sgst="0")], {}, False).rows
    assert (row.half_rate, row.tax) == (0, 0)


# ---------------------------------------------------------------------------
# Item rows: description, IMEI/SN, serials once
# ---------------------------------------------------------------------------

def test_a_product_on_two_lines_shares_its_serials_over_them_each_printed_once():
    items = [_item(1), _item(2), _item(1)]
    # Lines of quantity 1: the first takes one serial, the last takes the rest (#1369).
    assert serials_by_line(items, {1: ["A1", "A2"], 2: ["B1"]}) == [["A1"], ["B1"], ["A2"]]
    assert serials_by_line(items, None) == [[], [], []]
    # A line's own record is used when the records share nothing.
    items[0].billed_serials = ["A2"]
    items[2].billed_serials = ["A1"]
    assert serials_by_line(items, {1: ["A1", "A2"], 2: ["B1"]}) == [["A2"], ["B1"], ["A1"]]


def test_item_sub_lines_are_description_then_imei_numbers_each_unbreakable():
    item = _item(1, description='Colour: Black <b>"1 yr"</b>')
    html = item_sub_lines_html(item, Product(id=1, name="p", sku="SKU-9"), ["861234567890123", "8612<x>"], "INR",
                               tax_inclusive=False, show_sku=True)
    assert html.index("SKU: SKU-9") < html.index("Colour") < html.index("IMEI/SN:")
    assert "&lt;b&gt;&quot;1 yr&quot;&lt;/b&gt;" in html
    assert 'IMEI/SN: <span class="sn">861234567890123</span>, <span class="sn">8612&lt;x&gt;</span>' in html
    assert "SKU" not in item_sub_lines_html(item, Product(id=1, name="p", sku="SKU-9"), [], "INR",
                                             tax_inclusive=False, show_sku=False)


# ---------------------------------------------------------------------------
# Copy labels, fixed lines, states
# ---------------------------------------------------------------------------

def test_rule48_copy_labels():
    assert [rule48_copy_label(n) for n in (1, 2, 3, 4)] == [*RULE48_COPY_LABELS, "4th Copy"]
    assert RULE48_COPY_LABELS == ("Original for recipient", "Duplicate for transporter", "Triplicate for supplier")


@pytest.mark.parametrize("design", [MODERN, CLASSIC])
def test_new_designs_use_rule48_labels_and_today_keeps_its_own(design):
    invoice = make_invoice(2)
    html = "".join(_build_multi_copy_invoice_html(invoice, _products(), [], 3, design=design))
    for label in RULE48_COPY_LABELS:
        assert label in html
    today = _build_multi_copy_invoice_html(invoice, _products(), [], 3)
    assert "Original for recipient" not in today
    assert all(f">{label}<" in today for label in ("Original", "Duplicate", "Triplicate"))


@pytest.mark.parametrize("design", [MODERN, CLASSIC])
def test_reverse_charge_is_a_fixed_no(design):
    html = _build_invoice_html(make_invoice(2), _products(), [], design=design)
    assert re.search(r"Reverse [Cc]harge</(p|span)>\s*<(div|span) class=\"v\">No<", html)


@pytest.mark.parametrize("design,seller,buyer", [
    (MODERN, "State: Karnataka (29)", "State: Karnataka (29)"),
    (CLASSIC, "State Name : Karnataka, Code : 29", "State Name : Karnataka, Code : 29"),
])
def test_state_lines_for_seller_and_buyer(design, seller, buyer):
    invoice = make_invoice(2)
    assert _build_invoice_html(invoice, _products(), [], design=design).count(seller) == 2
    # A walk-in customer with no GSTIN gets no empty "State" line; the seller keeps theirs.
    invoice.ledger_gst = None
    assert _build_invoice_html(invoice, _products(), [], design=design).count(seller) == 1


def test_classic_has_no_accent_colour():
    for accent in INVOICE_ACCENTS:
        html = _build_invoice_html(make_invoice(2), _products(), [], design=InvoiceDesign("classic", accent, "left"))
        for colour in INVOICE_ACCENTS[accent]:
            assert colour not in html


@pytest.mark.parametrize("accent", sorted(INVOICE_ACCENTS))
def test_modern_prints_the_accent_without_color_mix(accent):
    html = _build_invoice_html(make_invoice(2), _products(), [], design=InvoiceDesign("modern", accent, "left"))
    for colour in INVOICE_ACCENTS[accent]:
        assert colour in html
    assert "color-mix" not in html and "var(--" not in html


@pytest.mark.parametrize("design", [MODERN, CLASSIC])
def test_logo_position_and_no_logo(design):
    invoice = make_invoice(2)
    left = _build_invoice_html(invoice, _products(), [], design=design)
    centre = _build_invoice_html(invoice, _products(), [], design=InvoiceDesign(design.name, "blue", "centre"))
    assert "invoice-sheet--logo-left" in left and "invoice-sheet--logo-centre" in centre
    assert left.count("Company logo") == centre.count("Company logo") == 1
    invoice.company_logo_data = None
    # No logo: nothing is drawn, not an initials tile.
    assert "<img" not in _build_invoice_html(invoice, _products(), [], design=design)


def test_classic_shows_the_challan_only_when_made_from_one():
    invoice = make_invoice(2)
    assert "Delivery Note / Challan No." not in _build_invoice_html(invoice, _products(), [], design=CLASSIC)
    invoice.source_challan = DeliveryChallan(challan_number="DC-2026-031", challan_date=datetime(2026, 12, 1))
    html = _build_invoice_html(invoice, _products(), [], design=CLASSIC)
    assert "Delivery Note / Challan No." in html and "DC-2026-031 dt 01 Dec 2026" in html
    assert "Buyer's Order" not in html


def test_classic_per_line_tax_columns_intrastate():
    invoice, products, serials = _sample()
    html = _build_invoice_html(invoice, products, [], serials=serials, design=CLASSIC)
    assert "<th>Taxable Value</th><th>CGST Amount</th><th>SGST Amount</th>" in html
    assert "IGST Amount" not in html
    # The phone line: 19,998.00 taxable, 1,799.82 CGST and SGST on the same row.
    assert re.search(r"<b>19,998.00</b></td><td class=\"r\">1,799.82</td><td class=\"r\">1,799.82</td></tr>", html)
    # Total row: taxable, CGST, SGST sums in their own columns; no separate Output rows.
    assert re.search(r"Total</td>(<td></td>){5}<td class=\"r\"><b>33,052.00</b></td><td class=\"r\"><b>2,480.68</b></td>"
                     r"<td class=\"r\"><b>2,480.68</b></td>", html)
    assert "(Output)" not in html
    assert "Total (incl. GST)" in html and 'colspan="3">₹38,013.00' in html


def test_classic_per_line_tax_columns_interstate():
    invoice, products, serials = _sample(interstate=True)
    html = _build_invoice_html(invoice, products, [], serials=serials, design=CLASSIC)
    assert "<th>Taxable Value</th><th>IGST Amount</th></tr>" in html
    assert "CGST Amount" not in html
    assert re.search(r"<b>19,998.00</b></td><td class=\"r\">3,599.64</td></tr>", html)
    assert 'colspan="2">₹38,013.00' in html


def test_modern_has_the_hsn_summary_and_totals_card():
    invoice, products, serials = _sample()
    html = _build_invoice_html(invoice, products, [], serials=serials, design=MODERN)
    assert "HSN/SAC-wise tax summary" in html
    assert "Tax breakup" not in html
    # Two rice lines on HSN 1006 @ 5% merge into one row.
    assert html.count("<td>1006</td>") == 1
    assert "Totals" in html and "Total due" in html and "Authorised Signatory" in html


# ---------------------------------------------------------------------------
# Sample bill
# ---------------------------------------------------------------------------

def test_the_sample_bill_is_fake_and_in_the_companys_state():
    company = CompanyProfile(id=1, name="Shop", address="Road", gst="29AAABB1234C1Z5", currency_code="INR")
    company.terms = []
    invoice, products, serials = build_sample_invoice(company)
    assert invoice.invoice_number == "SAMPLE-001"
    assert invoice.ledger_name == "Sample Customer"
    assert invoice.ledger_gst == "29ABCDE1234F1Z5"
    assert invoice.place_of_supply == "29"
    assert (str(invoice.taxable_amount), str(invoice.total_tax_amount), str(invoice.total_amount)) == (
        "33052.00", "4961.36", "38013",
    )
    assert invoice.company_name == "Shop"
    assert sorted(serials) == [1, 2]


# ---------------------------------------------------------------------------
# Layout, read back from WeasyPrint
# ---------------------------------------------------------------------------

def _sample(interstate=False, imeis=2, crore=False):
    company = CompanyProfile(id=1, name="Sharma Mobiles & General Store", address="Shop 12, Karol Bagh Market",
                             gst="07ABCDE1234F1Z2", phone_number="98100 00000", currency_code="INR",
                             logo_data=LOGO, logo_mime_type="image/png")
    company.terms = []
    invoice, products, serials = build_sample_invoice(company)
    if imeis != 2:
        serials[1] = [f"86123456789{k:04d}" for k in range(imeis)]
    if crore:
        item = invoice.items[0]
        item.quantity = D("1200")
        item.taxable_amount = D("11998800.00")
        item.cgst_amount = item.sgst_amount = D("1079892.00")
        item.tax_amount = D("2159784.00")
        item.line_total = D("14158584.00")
        item.hsn_sac = "85171300"
    if interstate:
        invoice.ledger_gst = "27ABCDE1234F1Z0"
        invoice.place_of_supply = "27"
        for item in invoice.items:
            item.igst_amount = item.cgst_amount + item.sgst_amount
            item.cgst_amount = item.sgst_amount = D("0")
        invoice.igst_amount = invoice.cgst_amount + invoice.sgst_amount
        invoice.cgst_amount = invoice.sgst_amount = D("0")
    return invoice, products, serials


def _layout(design, **kw):
    invoice, products, serials = _sample(**kw)
    html = _build_invoice_html(invoice, products, _accounts(), serials=serials, design=design)
    return weasyprint.HTML(string=html, url_fetcher=pdf_paper.safe_url_fetcher).render(), serials


def _class(box) -> str:
    element = getattr(box, "element", None)
    return (element.get("class") or "") if element is not None else ""


def _item_rows(document):
    for page in document.pages:
        for box in _walk(page._page_box):
            if type(box).__name__ == "TableRowBox" and "li" in _class(box).split():
                yield [c for c in box.children if type(c).__name__ == "TableCellBox"]


def _lines(cell):
    """The cell's line boxes, top to bottom."""
    return sorted((b for b in _walk(cell) if type(b).__name__ == "LineBox"), key=lambda b: b.position_y)


def _line_text(line) -> str:
    return "".join(b.text for b in sorted(_walk(line), key=lambda b: b.position_x) if getattr(b, "text", None))


CASES = [
    pytest.param(MODERN, {}, id="modern"),
    pytest.param(MODERN, {"interstate": True}, id="modern-igst"),
    pytest.param(MODERN, {"crore": True}, id="modern-crore"),
    pytest.param(MODERN, {"imeis": 12}, id="modern-12-imei"),
    pytest.param(InvoiceDesign("modern", "maroon", "centre"), {}, id="modern-centre"),
    pytest.param(CLASSIC, {}, id="classic"),
    pytest.param(CLASSIC, {"interstate": True}, id="classic-igst"),
    pytest.param(CLASSIC, {"crore": True}, id="classic-crore"),
    pytest.param(CLASSIC, {"crore": True, "interstate": True}, id="classic-igst-crore"),
    pytest.param(InvoiceDesign("classic", "blue", "centre"), {"imeis": 12}, id="classic-centre-12-imei"),
]


@pytest.mark.parametrize("design,kw", CASES)
def test_nothing_runs_off_the_page(design, kw):
    document, _ = _layout(design, **kw)
    assert _overflows(document) == []


@pytest.mark.parametrize("design,kw", CASES)
def test_number_cells_stay_on_one_line_inside_their_column(design, kw):
    document, _ = _layout(design, **kw)
    rows = list(_item_rows(document))
    assert len(rows) == 5
    for cells in rows:
        for cell in cells[2:]:  # every cell after the item name: HSN, rates, quantities, amounts
            lines = _lines(cell)
            assert len(lines) <= 1, f"wrapped: {[_line_text(line) for line in lines]}"
            right = cell.content_box_x() + cell.width
            for line in lines:
                for text in (b for b in _walk(line) if getattr(b, "text", None)):
                    assert text.position_x + text.width <= right + 0.5, f"{text.text!r} spills out of its column"


@pytest.mark.parametrize("design,kw", CASES)
def test_every_number_sits_on_the_item_name_line(design, kw):
    document, _ = _layout(design, **kw)
    for cells in _item_rows(document):
        name_line = _lines(cells[1])[0]
        for cell in cells[2:]:
            lines = _lines(cell)
            if lines:
                assert abs(lines[0].position_y - name_line.position_y) <= 0.5


@pytest.mark.parametrize("design,kw", CASES)
def test_imei_numbers_never_break(design, kw):
    document, serials = _layout(design, **kw)
    texts = [_line_text(line) for cells in _item_rows(document) for line in _lines(cells[1])]
    for number in [n for nums in serials.values() for n in nums]:
        assert any(number in text for text in texts), f"{number} broken across lines"


# ---------------------------------------------------------------------------
# Page footer: "<invoice no.> · Page n of N" (Naina's must on #1358)
# ---------------------------------------------------------------------------

FOOTER = '"INV-2026-0000118 · Page " counter(page) " of " counter(pages)'


@pytest.mark.parametrize("design", [MODERN, CLASSIC, InvoiceDesign("modern", "green", "centre")])
def test_modern_and_classic_print_the_invoice_number_and_page_count(design):
    html = _build_invoice_html(make_invoice(3), _products(), _accounts(), design=design)
    assert FOOTER in html
    assert "@bottom-right" in html


def test_the_page_footer_is_grey_in_modern_and_black_in_classic():
    modern = _build_invoice_html(make_invoice(3), _products(), [], design=MODERN)
    classic = _build_invoice_html(make_invoice(3), _products(), [], design=CLASSIC)
    assert re.search(r"counter\(pages\);[^}]*font-size: 7\.5pt; color: #6b7280;", modern)
    assert re.search(r"counter\(pages\);[^}]*font-size: 7\.5pt; color: #000000;", classic)


@pytest.mark.parametrize("paper", ["a4", "a5"])
def test_standard_a5_and_purchase_bills_print_no_page_footer(paper):
    invoice = make_invoice(3)
    for html in (
        _build_invoice_html(invoice, _products(), _accounts(), paper=paper),
        _build_invoice_html(invoice, _products(), _accounts(), paper=paper, design=InvoiceDesign("standard", "blue", "left")),
        _build_invoice_html(make_invoice(3, voucher_type="purchase"), _products(), [], paper=paper, design=MODERN),
    ):
        assert "· Page" not in html and "counter(pages)" not in html
    if paper == "a5":
        assert "· Page" not in _build_invoice_html(invoice, _products(), [], paper=paper, design=CLASSIC)


def test_the_invoice_number_cannot_break_out_of_the_page_footer():
    invoice = make_invoice(2)
    invoice.invoice_number = 'INV/25-26/"7"\\</style><script>x</script>&\n'
    html = _build_invoice_html(invoice, _products(), [], design=MODERN)
    assert '"INV/25-26/\\22 7\\22 \\5c \\3c /style\\3e \\3c script\\3e x\\3c /script\\3e \\26 \\a  · Page "' in html
    assert html.count("</style>") == 1 and "<script>" not in html


def _pdf_footers(pdf: bytes) -> list[str]:
    pypdf = pytest.importorskip("pypdf")
    from io import BytesIO

    footers = []
    for page in pypdf.PdfReader(BytesIO(pdf)).pages:
        lines = [line.strip() for line in page.extract_text().splitlines() if " · Page " in line]
        assert len(lines) == 1, lines
        footers.append(lines[0])
    return footers


def _sample_bill(design, lines=5, copies=1):
    invoice, products, serials = _sample()
    invoice.invoice_number = "INV-2026-014"
    base = list(invoice.items)
    for k in range(lines - len(base)):
        line = base[2 + k % 3]
        invoice.items.append(InvoiceItem(
            product_id=line.product_id, hsn_sac=line.hsn_sac, quantity=line.quantity, unit_price=line.unit_price,
            gst_rate=line.gst_rate, taxable_amount=line.taxable_amount, tax_amount=line.tax_amount,
            cgst_amount=line.cgst_amount, sgst_amount=line.sgst_amount, igst_amount=D("0"), line_total=line.line_total,
        ))
    from src.services.share_documents import build_pay_qr_card_html

    html = _build_multi_copy_invoice_html(invoice, products, _accounts(), copies, serials=serials,
                                          pay_qr_html=build_pay_qr_card_html("https://app.example.com/s/t"),
                                          design=design)
    return pdf_paper.render_pdf(html, "a4")


@pytest.mark.parametrize("design", [MODERN, CLASSIC, InvoiceDesign("modern", "green", "centre")])
@pytest.mark.parametrize("lines", [5, 40])
def test_every_page_says_which_bill_and_which_page_it_is(design, lines):
    footers = _pdf_footers(_sample_bill(design, lines))
    pages = len(footers)
    assert footers == [f"INV-2026-014 · Page {n} of {pages}" for n in range(1, pages + 1)]
    if lines == 40:
        assert pages >= 2


@pytest.mark.parametrize("design", [MODERN, CLASSIC])
def test_each_copy_counts_its_own_pages(design):
    one = _pdf_footers(_sample_bill(design, 40))
    three = _pdf_footers(_sample_bill(design, 40, copies=3))
    assert len(one) >= 2
    assert three == one * 3  # "Page 1 of 2", "Page 2 of 2" per copy, not "Page 3 of 6"


def test_copies_are_one_document_each_only_for_modern_and_classic():
    invoice = make_invoice(2)
    copies = _build_multi_copy_invoice_html(invoice, _products(), [], 3, design=CLASSIC)
    assert isinstance(copies, list) and len(copies) == 3
    assert isinstance(_build_multi_copy_invoice_html(invoice, _products(), [], 3), str)
    assert isinstance(_build_multi_copy_invoice_html(invoice, _products(), [], 3, paper="a5", design=CLASSIC), str)


# ---------------------------------------------------------------------------
# Totals on old bills (Vikram's must on #1358)
# ---------------------------------------------------------------------------

def _old_bill(interstate=False):
    """A bill saved before the GST split columns (April 2026), as the
    20260416000002 backfill left it: the invoice has only its total tax (60.01, an
    odd paisa) and 0 CGST / SGST / IGST; the lines were split afterwards, and on an
    intrastate bill the last line took the odd paisa up (tax 30.01 split 15.01 +
    15.01, so the lines add up to 30.01 + 30.01)."""
    invoice, products, _ = _sample(interstate=interstate)
    if interstate:
        lines = [("166.69", "30.00", "0", "0", "30.00"), ("166.70", "30.01", "0", "0", "30.01")]
    else:
        lines = [("166.69", "30.00", "15.00", "15.00", "0"), ("166.70", "30.01", "15.01", "15.01", "0")]
    invoice.items = [
        InvoiceItem(product_id=pid, hsn_sac="8517", quantity=D("1"), unit_price=D(t), gst_rate=D("18"),
                    taxable_amount=D(t), tax_amount=D(tax), cgst_amount=D(c), sgst_amount=D(s), igst_amount=D(i),
                    line_total=D(t) + D(tax))
        for pid, (t, tax, c, s, i) in zip((1, 3), lines)
    ]
    invoice.taxable_amount = D("333.39")
    invoice.total_tax_amount = D("60.01")
    invoice.cgst_amount = invoice.sgst_amount = invoice.igst_amount = D("0")
    invoice.apply_round_off = False
    invoice.round_off_amount = D("0")
    invoice.total_amount = D("393.40")
    return invoice, products


def _number(text: str) -> D:
    return D(re.sub(r"[^\d.-]", "", text))


def _classic_sum(html: str) -> D:
    """The Total row and every row under it down to Total (incl. GST), added up."""
    rows = re.findall(r'<tr class="sum[^"]*">(.*?)</tr>', html)
    return sum((_number(n) for row in rows for n in re.findall(r"<b>([^<]+)</b>", row)), D("0"))


def _modern_sum(html: str) -> D:
    rows = re.findall(r'<div class="row[^"]*"><span>[^<]*</span><b>([^<]+)</b></div>', html)
    return sum((_number(n) for n in rows), D("0"))


def _grand(html: str) -> D:
    if 'class="grand"><td>' in html:  # Classic
        return _number(re.search(r'<tr class="grand">.*?colspan="\d">([^<]+)</td>', html).group(1))
    return _number(re.search(r'<span class="v">([^<]+)</span>', html).group(1))


@pytest.mark.parametrize("interstate", [False, True], ids=["cgst-sgst", "igst"])
def test_old_bills_add_up_to_their_total_in_both_designs(interstate):
    invoice, products = _old_bill(interstate)
    classic = _build_invoice_html(invoice, products, [], design=CLASSIC)
    modern = _build_invoice_html(invoice, products, [], design=MODERN)
    assert _grand(classic) == _grand(modern) == D("393.40")
    assert _classic_sum(classic) == D("393.40")
    assert _modern_sum(modern) == D("393.40")
    if interstate:
        assert '<b>333.39</b></td><td class="r"><b>60.01</b></td></tr>' in classic
        assert "<span>IGST</span><b>₹60.01</b>" in modern
    else:
        # The bill's 60.01 split as a line is: the odd paisa on CGST.
        assert '<b>333.39</b></td><td class="r"><b>30.01</b></td><td class="r"><b>30.00</b></td></tr>' in classic
        assert "<span>CGST</span><b>₹30.01</b>" in modern and "<span>SGST</span><b>₹30.00</b>" in modern
        # The line that took the paisa is split from its own tax again (15.01 + 15.00),
        # so the SGST column adds up to the Total row too.
        assert '<td class="r">15.01</td><td class="r">15.00</td></tr>' in classic
    for html in (classic, modern):
        # The HSN/SAC summary and the tax in words come to the bill's 60.01, not 60.02.
        assert re.search(r'<td class="r">60\.01</td></tr>', html)
        assert "60.02" not in html
        assert "Sixty Rupees and One Paise Only" in html


@pytest.mark.parametrize("interstate", [False, True], ids=["cgst-sgst", "igst"])
@pytest.mark.parametrize("design", [MODERN, CLASSIC])
def test_a_bill_saved_today_adds_up_from_its_saved_split(design, interstate):
    invoice, products, serials = _sample(interstate=interstate)
    html = _build_invoice_html(invoice, products, [], serials=serials, design=design)
    added = _classic_sum(html) if design is CLASSIC else _modern_sum(html)
    assert added == _grand(html) == D(str(invoice.total_amount))


def test_line_tax_adds_up_to_the_lines_own_tax():
    backfilled = _item(1, rate="18", taxable="166.70", tax="30.01", cgst="15.01", sgst="15.01")
    split = line_tax(backfilled, False)
    assert (split.cgst, split.sgst, split.half_rate) == (D("15.01"), D("15.00"), D("9"))
    igst = _item(1, rate="18", taxable="166.70", tax="30.01", cgst="0", sgst="0", igst="30.02")
    assert (line_tax(igst, True).igst, line_tax(igst, True).igst_rate) == (D("30.01"), D("18"))
    today = _item(1, rate="18", taxable="166.70", tax="30.00", cgst="15.00", sgst="15.00")
    assert line_tax(today, False) == line_tax_split(today, False)


def test_bill_tax_uses_the_saved_split_and_splits_only_a_bill_without_one():
    invoice, _ = _old_bill()
    assert (bill_tax(invoice, False).cgst, bill_tax(invoice, False).sgst) == (D("30.01"), D("30.00"))
    assert bill_tax(invoice, True).igst == D("60.01")
    invoice.cgst_amount, invoice.sgst_amount = D("30.00"), D("30.01")  # saved: kept as saved
    assert (bill_tax(invoice, False).cgst, bill_tax(invoice, False).sgst, bill_tax(invoice, False).igst) == (
        D("30.00"), D("30.01"), 0)
