"""Which design a company's A4 sales invoices print in (#1307).

``standard`` is today's layout. ``modern`` (a colour band with the logo) and
``classic`` (one ruled box, black on white, like a Tally print) are the two new
designs. The accent is stored by name and mapped to colours here, so the PDF
only ever prints one of the six tested pairs (every pair is 4.5:1 or better).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

InvoiceDesignName = Literal["standard", "modern", "classic"]
InvoiceAccentName = Literal["blue", "maroon", "green", "orange", "purple", "black"]
InvoiceLogoPosition = Literal["left", "centre"]

INVOICE_DESIGNS: tuple[str, ...] = ("standard", "modern", "classic")
INVOICE_LOGO_POSITIONS: tuple[str, ...] = ("left", "centre")

# name -> (accent, tint, rule). "rule" is the thin line under the grouped CGST /
# SGST headers: the accent at 35% over white, worked out in advance because
# WeasyPrint has no color-mix(). Values from Naina's v3 answer on #1307.
INVOICE_ACCENTS: dict[str, tuple[str, str, str]] = {
    "blue": ("#1a56db", "#eff6ff", "#afc4f2"),
    "maroon": ("#9f1239", "#fff1f2", "#ddacba"),
    "green": ("#15803d", "#f0fdf4", "#add3bb"),
    "orange": ("#c2410c", "#fff7ed", "#eabcaa"),
    "purple": ("#6d28d9", "#f5f3ff", "#ccb4f2"),
    "black": ("#111827", "#f3f4f6", "#acaeb3"),
}

# D1 on #1307 is still open: whether Modern becomes everyone's default A4 bill.
# Until it is decided, today's layout stays the default. A company that never
# picked a design (NULL in company_profiles.invoice_design) follows this
# constant, so changing it to "modern" switches every such company at once.
DEFAULT_INVOICE_DESIGN: InvoiceDesignName = "standard"
DEFAULT_INVOICE_ACCENT: InvoiceAccentName = "blue"
DEFAULT_INVOICE_LOGO_POSITION: InvoiceLogoPosition = "left"


@dataclass(frozen=True)
class InvoiceDesign:
    name: str = DEFAULT_INVOICE_DESIGN
    accent: str = DEFAULT_INVOICE_ACCENT
    logo_position: str = DEFAULT_INVOICE_LOGO_POSITION

    @property
    def colours(self) -> tuple[str, str, str]:
        """``(accent, tint, rule)`` hex colours."""
        return INVOICE_ACCENTS[self.accent]


def resolve_design(name: str | None, accent: str | None, logo_position: str | None) -> InvoiceDesign:
    """Stored values to a design; a missing or unknown value takes its default."""
    return InvoiceDesign(
        name=name if name in INVOICE_DESIGNS else DEFAULT_INVOICE_DESIGN,
        accent=accent if accent in INVOICE_ACCENTS else DEFAULT_INVOICE_ACCENT,
        logo_position=logo_position if logo_position in INVOICE_LOGO_POSITIONS else DEFAULT_INVOICE_LOGO_POSITION,
    )


def design_for(company) -> InvoiceDesign:
    """The design a company's A4 sales invoices print in, read live (not snapshotted)."""
    if company is None:
        return resolve_design(None, None, None)
    return resolve_design(
        getattr(company, "invoice_design", None),
        getattr(company, "invoice_accent", None),
        getattr(company, "invoice_logo_position", None),
    )
