"""Local validation."""

from __future__ import annotations

from mcp_eracun_hr.validators import documents


def hr__validate_invoice(xml: str) -> documents.InvoiceValidation:
    """Validate a UBL Invoice or CreditNote against CIUS-HR, on this machine.

    Runs the Croatian rules (from HR_CIUS_2026_RULES_DIR, or HR_CIUS_2027_RULES_DIR for issue
    dates from 2027-01-01), the CEN EN 16931 rules, and the UBL 2.1 schema with the HR
    extension (from HR_UBL_XSD_DIR). When the invoice has an HR VAT breakdown, this package
    also compares it with the lines (check "hr-vat-breakdown", not an official rule). When a
    check did not run, or the Croatian rules are of another release than the issue date
    needs, status is "unavailable" and valid is never true. Nothing leaves the machine.
    """
    return documents.validate_invoice(xml.encode("utf-8"))
