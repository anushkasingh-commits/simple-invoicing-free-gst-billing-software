from sqlalchemy import Boolean, CheckConstraint, Column, Integer, Numeric, String, Text, text
from sqlalchemy.orm import relationship

from src.db.base import Base


class CompanyProfile(Base):
    __tablename__ = "company_profiles"
    __table_args__ = (
        CheckConstraint(
            "default_pdf_paper IN ('a4', 'a5', 'thermal80', 'thermal58')",
            name="ck_company_profiles_default_pdf_paper",
        ),
        # Invoice design (#1307). NULL means "never picked": the design follows
        # DEFAULT_INVOICE_DESIGN in src/services/pdf_templates/invoice_design.py.
        CheckConstraint(
            "invoice_design IS NULL OR invoice_design IN ('standard', 'modern', 'classic')",
            name="ck_company_profiles_invoice_design",
        ),
        CheckConstraint(
            "invoice_accent IS NULL OR invoice_accent IN ('blue', 'maroon', 'green', 'orange', 'purple', 'black')",
            name="ck_company_profiles_invoice_accent",
        ),
        CheckConstraint(
            "invoice_logo_position IS NULL OR invoice_logo_position IN ('left', 'centre')",
            name="ck_company_profiles_invoice_logo_position",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    address = Column(String, nullable=False)
    gst = Column(String, nullable=True)
    pan = Column(String(10), nullable=True)
    tan = Column(String(10), nullable=True)
    # Off by default (#770): deduct TDS on payments to suppliers. Needs a TAN.
    enable_purchase_tds = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    phone_number = Column(String, nullable=True)
    currency_code = Column(String, nullable=True)
    email = Column(String, nullable=True)
    website = Column(String, nullable=True)
    bank_name = Column(String, nullable=True)
    branch_name = Column(String, nullable=True)
    account_name = Column(String, nullable=True)
    account_number = Column(String, nullable=True)
    ifsc_code = Column(String, nullable=True)
    logo_data = Column(Text, nullable=True)
    logo_mime_type = Column(String(50), nullable=True)
    additional_company_info = Column(Text, nullable=True)
    # server_default so create_all() emits a DB-level default — raw-SQL data
    # migrations (e.g. the company-scope backfill) INSERT without this column.
    show_sku_on_pdf = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    # The paper a PDF is laid out for when a print does not pick one: a4, a5,
    # thermal80 or thermal58 (src/services/pdf_paper.py). Emailed and share-link
    # PDFs always use it. server_default for the same reason as show_sku_on_pdf.
    default_pdf_paper = Column(String(16), nullable=False, default="a4", server_default=text("'a4'"))
    # server_default for the same reason as show_sku_on_pdf above.
    eway_enabled = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    # Guidance only, never a block. Rule 138(1) CGST Rules sets Rs 50,000; a State
    # may notify a different intra-state limit, which the company has to check.
    eway_local_threshold = Column(Numeric(12, 2), nullable=False, default=50000, server_default=text("50000"))
    eway_interstate_threshold = Column(Numeric(12, 2), nullable=False, default=50000, server_default=text("50000"))
    eway_always_show_button = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    # Off by default on purpose: switching it on makes printing an invoice mint a
    # publicly reachable share link for it, which is the owner's call to make.
    show_pay_qr_on_invoice = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    # Off by default: a tappable upi:// hand-off only goes through cleanly for a
    # registered merchant UPI ID, and only the owner knows whether theirs is one.
    show_upi_pay_button = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    # Off by default: TCS (s.394(1)) applies only to sellers of scrap, liquor, minerals,
    # forest produce, motor vehicles and similar goods (#769).
    enable_tcs = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    # How A4 sales invoices look (#1307): the design, Modern's accent colour (stored
    # by name, mapped to colours on the server) and the logo position. Read live
    # when a PDF is made, like show_sku_on_pdf. NULL = the default in invoice_design.py,
    # so every existing company keeps today's layout.
    invoice_design = Column(String(16), nullable=True)
    invoice_accent = Column(String(16), nullable=True)
    invoice_logo_position = Column(String(8), nullable=True)
    terms = relationship("CompanyTerm", back_populates="company", order_by="CompanyTerm.serial_number", cascade="all, delete-orphan")
