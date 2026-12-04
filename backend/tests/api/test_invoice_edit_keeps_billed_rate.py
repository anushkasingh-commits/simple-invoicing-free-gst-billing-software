"""Editing a bill keeps the GST rate and HSN/SAC it was billed with (#1381)."""

from datetime import date, timedelta

import pytest
from quotation_helpers import create_ledger, create_product, ok, seed_company


@pytest.fixture
def setup(client):
    seed_company(client)
    return create_ledger(client), create_product(client, gst_rate=18)


def change_product(client, product, **fields):
    ok(client.put(f"/api/products/{product['id']}/with-inventory", json=fields))


def line(product, **extra):
    return {"product_id": product["id"], "quantity": 1, "unit_price": 100, **extra}


def bill(ledger, items, **extra):
    return {"ledger_id": ledger["id"], "voucher_type": "sales", "items": items, **extra}


def due_in(days):
    return (date.today() + timedelta(days=days)).isoformat()


def test_due_date_edit_keeps_billed_rate_and_hsn(client, setup):
    ledger, product = setup
    invoice = ok(client.post("/api/invoices/", json=bill(ledger, [line(product)])))
    assert invoice["total_amount"] == 118
    change_product(client, product, gst_rate=12, hsn_sac="9988")

    edited = ok(client.put(f"/api/invoices/{invoice['id']}", json=bill(ledger, [line(product)], due_date=due_in(20))))

    assert edited["total_amount"] == 118
    assert edited["items"][0]["gst_rate"] == 18
    assert edited["items"][0]["hsn_sac"] == "84713010"


def test_explicit_gst_rate_and_hsn_win_over_the_billed_ones(client, setup):
    ledger, product = setup
    invoice = ok(client.post("/api/invoices/", json=bill(ledger, [line(product)])))

    edited = ok(client.put(
        f"/api/invoices/{invoice['id']}",
        json=bill(ledger, [line(product, gst_rate=5, hsn_sac="1234")]),
    ))

    assert edited["items"][0]["gst_rate"] == 5
    assert edited["items"][0]["hsn_sac"] == "1234"
    assert edited["total_amount"] == 105


def test_new_line_on_an_edited_bill_uses_the_current_product_rate(client, setup):
    ledger, product = setup
    other = create_product(client, sku="OTHER-1", gst_rate=18)
    invoice = ok(client.post("/api/invoices/", json=bill(ledger, [line(product)])))
    change_product(client, product, gst_rate=12)
    change_product(client, other, gst_rate=5)

    edited = ok(client.put(
        f"/api/invoices/{invoice['id']}", json=bill(ledger, [line(product), line(other)])
    ))

    rates = {item["product_id"]: item["gst_rate"] for item in edited["items"]}
    assert rates == {product["id"]: 18, other["id"]: 5}
    assert edited["total_amount"] == 118 + 105


def test_extra_line_of_the_same_product_uses_the_current_rate(client, setup):
    ledger, product = setup
    invoice = ok(client.post("/api/invoices/", json=bill(ledger, [line(product)])))
    change_product(client, product, gst_rate=12)

    edited = ok(client.put(
        f"/api/invoices/{invoice['id']}", json=bill(ledger, [line(product), line(product)])
    ))

    assert [item["gst_rate"] for item in edited["items"]] == [18, 12]


def test_same_product_on_two_lines_keeps_each_lines_rate(client, setup):
    ledger, product = setup
    first = ok(client.post("/api/invoices/", json=bill(ledger, [line(product), line(product, gst_rate=5)])))
    assert [item["gst_rate"] for item in first["items"]] == [18, 5]
    change_product(client, product, gst_rate=12)

    edited = ok(client.put(
        f"/api/invoices/{first['id']}",
        json=bill(ledger, [line(product), line(product)], due_date=due_in(10)),
    ))

    assert [item["gst_rate"] for item in edited["items"]] == [18, 5]
    assert edited["total_amount"] == 118 + 105


def test_purchase_edit_keeps_the_suppliers_rate(client, setup):
    ledger, product = setup
    purchase = ok(client.post(
        "/api/invoices/",
        json=bill(ledger, [line(product, gst_rate=5)], voucher_type="purchase", supplier_invoice_number="S-1"),
    ))
    change_product(client, product, gst_rate=12)

    edited = ok(client.put(
        f"/api/invoices/{purchase['id']}",
        json=bill(ledger, [line(product)], voucher_type="purchase", supplier_invoice_number="S-1"),
    ))

    assert edited["items"][0]["gst_rate"] == 5
    assert edited["total_amount"] == 105

