"""Settings → Company → Invoice design (#1307): the saved choice, its checks, the
sample-bill preview, and that every invoice PDF follows the saved design."""

from __future__ import annotations

import pytest

from app_main import app
from src.api.deps import get_current_user
from src.models.invoice import Invoice
from src.models.user import User, UserRole
from src.services.pdf_templates import invoice_design as design_module
from src.services.pdf_templates.invoice_design import DEFAULT_INVOICE_DESIGN
from tests.api.tds_helpers import create_invoice, create_ledger

COMPANY = {
    "name": "Sharma Mobiles",
    "address": "Shop 12, Karol Bagh Market",
    "gst": "07ABCDE1234F1Z2",
    "phone_number": "",
    "currency_code": "INR",
    "email": "",
    "website": "",
}
DESIGN = {"invoice_design": "modern", "invoice_accent": "maroon", "invoice_logo_position": "centre"}


@pytest.fixture
def company(client):
    response = client.put("/api/company/", json=COMPANY)
    assert response.status_code == 200, response.text
    return response.json()


def _pdf_text(content: bytes) -> str:
    from io import BytesIO

    import pypdf

    return "\n".join(page.extract_text() for page in pypdf.PdfReader(BytesIO(content)).pages)


def test_a_company_that_never_picked_a_design_gets_todays_layout(client, company):
    assert DEFAULT_INVOICE_DESIGN == "standard"  # D1 (#1307) is open: today's layout stays the default.
    assert (company["invoice_design"], company["invoice_accent"], company["invoice_logo_position"]) == (
        "standard", "blue", "left",
    )


def test_the_default_design_is_one_constant(client, company, monkeypatch):
    # Switching D1 to Modern is this one constant: a company that never picked
    # a design follows it.
    monkeypatch.setattr(design_module, "DEFAULT_INVOICE_DESIGN", "modern")
    assert design_module.design_for(None).name == "modern"


def test_saving_a_design_returns_and_keeps_it(client, company):
    response = client.put("/api/company/invoice-design", json=DESIGN)
    assert response.status_code == 200, response.text
    assert {k: response.json()[k] for k in DESIGN} == DESIGN
    assert {k: client.get("/api/company/").json()[k] for k in DESIGN} == DESIGN


def test_the_company_form_save_never_resets_the_design(client, company):
    client.put("/api/company/invoice-design", json=DESIGN)
    # The company form sends its whole form back, which has no design fields.
    response = client.put("/api/company/", json={**COMPANY, "name": "Sharma Mobiles & Co"})
    assert response.status_code == 200, response.text
    assert {k: response.json()[k] for k in DESIGN} == DESIGN


@pytest.mark.parametrize(
    "bad",
    [
        {"invoice_design": "minimal"},
        {"invoice_accent": "pink"},
        {"invoice_accent": "#ff0000"},
        {"invoice_logo_position": "right"},
        {"invoice_design": None},
    ],
)
def test_unknown_values_are_refused(client, company, bad):
    response = client.put("/api/company/invoice-design", json={**DESIGN, **bad})
    assert response.status_code == 422


def test_all_three_values_are_needed(client, company):
    response = client.put("/api/company/invoice-design", json={"invoice_design": "classic"})
    assert response.status_code == 422


def test_staff_cannot_change_the_design(client, company, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides, get_current_user, lambda: User(id=1, email="staff@example.com", role=UserRole.staff)
    )
    assert client.put("/api/company/invoice-design", json=DESIGN).status_code == 403


def test_the_preview_is_a_sample_bill_and_creates_nothing(client, company, db_session):
    before = db_session.query(Invoice).count()
    response = client.get(
        "/api/company/invoice-design/preview",
        params={"invoice_design": "classic", "invoice_accent": "green", "invoice_logo_position": "left"},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    text = _pdf_text(response.content)
    assert "SAMPLE-001" in text
    assert "Sample Customer" in text
    # In the company's own state (07), with the dummy PAN, so CGST + SGST.
    assert "07ABCDE1234F1Z5" in text
    assert "CGST" in text and "IGST" not in text
    assert "Original for recipient" in text  # Classic's Rule 48 label
    assert db_session.query(Invoice).count() == before
    # Previewing changes nothing saved.
    assert client.get("/api/company/").json()["invoice_design"] == "standard"


def test_the_preview_refuses_unknown_values(client, company):
    response = client.get("/api/company/invoice-design/preview", params={"invoice_design": "minimal"})
    assert response.status_code == 422


def test_the_preview_falls_back_to_the_saved_design(client, company):
    client.put("/api/company/invoice-design", json=DESIGN)
    response = client.get("/api/company/invoice-design/preview")
    assert response.status_code == 200
    text = _pdf_text(response.content)
    assert "HSN/SAC-wise tax summary".upper() in text.upper()
    assert "SAMPLE-001" in text


def test_the_downloaded_invoice_follows_the_saved_design(client, company):
    invoice = create_invoice(client, create_ledger(client, "Buyer", gst="07AAACM1234A1ZA"), 1000, "2026-05-10")
    url = f"/api/invoices/{invoice['id']}/pdf"

    standard = _pdf_text(client.get(url).content)
    assert "Total tax" in standard  # today's footer
    assert "Authorised Signatory" not in standard

    client.put("/api/company/invoice-design", json=DESIGN)
    modern = _pdf_text(client.get(url).content)
    assert "Authorised Signatory" in modern
    assert "ORIGINAL FOR RECIPIENT" in modern.upper()

    client.put("/api/company/invoice-design", json={**DESIGN, "invoice_design": "classic"})
    classic = client.get(url, params={"copies": 3})
    text = _pdf_text(classic.content)
    for label in ("Original for recipient", "Duplicate for transporter", "Triplicate for supplier"):
        assert label in text
    # Each copy is numbered on its own: "Page 1 of 1" three times, not "Page 2 of 3".
    assert text.count(f"{invoice['invoice_number']} · Page 1 of 1") == 3
    assert "of 3" not in text

    # A5 keeps today's layout whatever the design.
    a5 = _pdf_text(client.get(url, params={"paper": "a5"}).content)
    assert "Authorised Signatory" not in a5
