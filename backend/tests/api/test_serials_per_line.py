"""#1369: a product billed on two lines shows each serial on one line only."""
import pytest

from src.models.invoice import InvoiceItem
from tests.api.test_serials import (
    _create_invoice,
    _create_ledger,
    _create_product,
    _line_serials,
    _stock_of,
    assert_serial_invariant,
)

PAPERS = ["a4", "a5", "thermal80", "thermal58"]


@pytest.fixture
def pdf_html(client, monkeypatch):
    """Fetch an invoice PDF as the HTML that would be rendered."""
    def render(html, paper="a4"):
        text = "".join(html) if isinstance(html, (list, tuple)) else html
        return text.encode()

    monkeypatch.setattr("src.services.share_documents.render_pdf", render)

    def fetch(invoice_id, paper):
        response = client.get(f"/api/invoices/{invoice_id}/pdf", params={"paper": paper})
        assert response.status_code == 200, response.text
        return response.content.decode()

    return fetch


def _split_payload(ledger_id, product_id):
    return {
        "ledger_id": ledger_id,
        "voucher_type": "sales",
        "tax_inclusive": False,
        "apply_round_off": False,
        "items": [
            {"product_id": product_id, "quantity": 1, "unit_price": 100},
            {"product_id": product_id, "quantity": 1, "unit_price": 100},
        ],
    }


def _sold_then_split(client, db_session, sku):
    supplier = _create_ledger(client, name=f"Supplier {sku}")
    customer = _create_ledger(client, name=f"Customer {sku}", gst="27ABCDE9999F1ZW")
    product_id = _create_product(client, db_session, sku=sku)
    _stock_of(client, supplier, product_id, ["AAA1", "BBB2"])
    sale = _create_invoice(client, customer, "sales", product_id, 2, ["AAA1", "BBB2"])
    # Track serial numbers / IMEI switched off on the product, then the edit.
    from src.models.product import Product

    db_session.query(Product).filter(Product.id == product_id).update({"track_serials": False})
    db_session.commit()
    response = client.put(f"/api/invoices/{sale['id']}", json=_split_payload(customer, product_id))
    return product_id, sale, response


def test_split_into_two_lines_shows_each_serial_once(client, db_session, pdf_html):
    product_id, sale, response = _sold_then_split(client, db_session, "SER-1369-SPLIT")
    if response.status_code != 200:  # refusing the edit is the other acceptable answer
        assert "serial" in response.text.lower()
        return
    invoice = client.get(f"/api/invoices/{sale['id']}").json()
    assert _line_serials(invoice, 0) == ["AAA1"]
    assert _line_serials(invoice, 1) == ["BBB2"]
    for paper in PAPERS:
        html = pdf_html(sale["id"], paper)
        assert html.count("AAA1") == 1, paper
        assert html.count("BBB2") == 1, paper


def test_old_bill_with_both_serials_recorded_on_both_lines_shows_each_once(client, db_session, pdf_html):
    """A bill saved with the bug keeps its duplicated records; it still prints right."""
    _product_id, sale, response = _sold_then_split(client, db_session, "SER-1369-OLD")
    assert response.status_code == 200, response.text
    db_session.query(InvoiceItem).filter(InvoiceItem.invoice_id == sale["id"]).update(
        {InvoiceItem.billed_serials: ["AAA1", "BBB2"]}
    )
    db_session.commit()
    invoice = client.get(f"/api/invoices/{sale['id']}").json()
    assert sorted(_line_serials(invoice, 0) + _line_serials(invoice, 1)) == ["AAA1", "BBB2"]
    for paper in PAPERS:
        html = pdf_html(sale["id"], paper)
        assert html.count("AAA1") == 1, paper
        assert html.count("BBB2") == 1, paper


def test_old_bill_with_no_line_records_shares_serials_over_its_lines(client, db_session, pdf_html):
    _product_id, sale, response = _sold_then_split(client, db_session, "SER-1369-NULL")
    assert response.status_code == 200, response.text
    db_session.query(InvoiceItem).filter(InvoiceItem.invoice_id == sale["id"]).update(
        {InvoiceItem.billed_serials: None}
    )
    db_session.commit()
    invoice = client.get(f"/api/invoices/{sale['id']}").json()
    assert _line_serials(invoice, 0) == ["AAA1"]
    assert _line_serials(invoice, 1) == ["BBB2"]
    html = pdf_html(sale["id"], "a4")
    assert html.count("AAA1") == 1 and html.count("BBB2") == 1


def test_untouched_single_line_serial_bill_prints_its_serials(client, db_session, pdf_html):
    supplier = _create_ledger(client, name="Supplier single 1369")
    customer = _create_ledger(client, name="Customer single 1369", gst="27ABCDE9999F1ZW")
    product_id = _create_product(client, db_session, sku="SER-1369-ONE")
    _stock_of(client, supplier, product_id, ["AAA1", "BBB2"])
    sale = _create_invoice(client, customer, "sales", product_id, 2, ["AAA1", "BBB2"])
    assert _line_serials(sale) == ["AAA1", "BBB2"]
    for paper in PAPERS:
        html = pdf_html(sale["id"], paper)
        assert "AAA1" in html and "BBB2" in html, paper
        assert html.count("AAA1") == 1, paper
    assert assert_serial_invariant(db_session, product_id) == 0


def test_purchase_split_into_two_lines_prints_each_serial_once(client, db_session, pdf_html):
    supplier = _create_ledger(client, name="Supplier purchase 1369")
    product_id = _create_product(client, db_session, sku="SER-1369-PUR")
    payload = _split_payload(supplier, product_id)
    payload["voucher_type"] = "purchase"
    payload["items"][0]["serial_numbers"] = ["AAA1"]
    payload["items"][1]["serial_numbers"] = ["BBB2"]
    response = client.post("/api/invoices/", json=payload)
    if response.status_code != 200:
        assert "serial" in response.text.lower()
        return
    invoice = response.json()
    for paper in PAPERS:
        html = pdf_html(invoice["id"], paper)
        assert html.count("AAA1") == 1, paper
        assert html.count("BBB2") == 1, paper
