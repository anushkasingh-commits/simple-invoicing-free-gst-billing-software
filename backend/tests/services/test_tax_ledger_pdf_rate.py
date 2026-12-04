"""The tax ledger PDF rate column keeps fractional GST rates."""

import sys
import types
from datetime import date, datetime
from types import SimpleNamespace

def _allow_missing_weasyprint() -> None:
    """The HTML builder does not render, so a machine without WeasyPrint's libraries can still import it."""
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError):
        for name in [key for key in sys.modules if key == "weasyprint" or key.startswith("weasyprint.")]:
            del sys.modules[name]
        weasyprint = types.ModuleType("weasyprint")
        weasyprint.__path__ = []
        urls = types.ModuleType("weasyprint.urls")
        urls.default_url_fetcher = lambda *args, **kwargs: None
        weasyprint.urls = urls
        sys.modules["weasyprint"] = weasyprint
        sys.modules["weasyprint.urls"] = urls


_allow_missing_weasyprint()

from src.api.routes.ledgers import _build_tax_ledger_pdf_html, _build_tax_ledger_totals
from src.schemas.ledger import TaxLedgerEntry, TaxLiability


def _entry(rate: float) -> TaxLedgerEntry:
    return TaxLedgerEntry(
        entry_id=1,
        entry_type="invoice",
        date=datetime(2026, 4, 1),
        voucher_type="Sales",
        source_voucher_type="sales",
        reference_number="INV-1",
        ledger_name="Acme Stores",
        particulars="goods",
        gst_rate=rate,
        taxable_amount=1000,
        debit_cgst=0,
        debit_sgst=0,
        debit_igst=0,
        debit_total_tax=0,
        credit_cgst=0,
        credit_sgst=0,
        credit_igst=0,
        credit_total_tax=0,
    )


def _html(rates: list[float]) -> str:
    entries = [_entry(rate) for rate in rates]
    return _build_tax_ledger_pdf_html(
        company=SimpleNamespace(name="Respawn Pvt Ltd"),
        from_date=date(2026, 4, 1),
        to_date=date(2026, 4, 30),
        entries=entries,
        totals=_build_tax_ledger_totals(entries),
        liability=TaxLiability(output_tax=1.0),
        currency="INR",
    )


def test_tax_ledger_pdf_keeps_fractional_rates_and_whole_rates():
    html = _html([0.1, 0.25, 1.5, 7.5, 18])
    assert "<td>0.1%</td>" in html
    assert "<td>0.25%</td>" in html
    assert "<td>1.5%</td>" in html
    assert "<td>7.5%</td>" in html
    assert "<td>18%</td>" in html
    assert "18.00%" not in html
    assert "<td>0%</td>" not in html
    assert "<td>2%</td>" not in html
    assert "<td>8%</td>" not in html
