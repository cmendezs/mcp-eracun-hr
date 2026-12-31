"""Local validation."""

from __future__ import annotations

from mcp_eracun_hr.validators import documents


def hr__validate_invoice(xml: str) -> documents.InvoiceValidation:
    """Validate a UBL Invoice or CreditNote against CIUS-HR, on this machine.

    Runs the Croatian rules (from HR_CIUS_2026_RULES_DIR, or HR_CIUS_2027_RULES_DIR for issue
    dates from 2027-01-01), the CEN EN 16931 rules, and the UBL 2.1 schema with the HR
    extension when HR_UBL_XSD_DIR is set. Without the Croatian rules status is "unavailable"
    and valid is never true. Nothing leaves the machine.
    """
    return documents.validate_invoice(xml.encode("utf-8"))
