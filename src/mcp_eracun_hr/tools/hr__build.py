"""Build a CIUS-HR invoice or credit note."""

from __future__ import annotations

import re
from collections.abc import Iterator
from decimal import Decimal

from mcp_einvoicing_core.exceptions import DocumentGenerationError, ValidationError
from mcp_einvoicing_core.path_safety import safe_path_segment
from pydantic import BaseModel

from mcp_eracun_hr.constants import CIUS_HR_PROFILE, CREDIT_NOTE_TYPE_CODE, INVOICE_TYPE_CODES
from mcp_eracun_hr.models.invoice import HRCreditNoteInput, HRInvoice, HRInvoiceInput
from mcp_eracun_hr.standards.ubl import HRUBLSerializer
from mcp_eracun_hr.validators.documents import InvoiceValidation, validate_invoice

# Written in full by the serialiser. Every other number is an amount, written with two decimals.
_UNROUNDED = {
    "quantity",
    "unit_price",
    "unit_price_base_quantity",
    "rate",
    "tax_rate",
    "percentage",
}


class BuiltInvoice(BaseModel):
    """Finished XML. ``ready_to_send`` is true only when the rules ran and passed."""

    xml: str
    file_name: str
    xml_sha256: str
    ready_to_send: bool
    validation: InvoiceValidation
    next_step: str = (
        "Nothing was sent or signed. Hand this exact XML to your access point or provider, "
        "fiscalise it, and keep it."
    )


def _too_precise(value: object, path: str = "") -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            if key not in _UNROUNDED:
                yield from _too_precise(item, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _too_precise(item, f"{path}[{index}]")
    elif isinstance(value, Decimal) and value != round(value, 2):
        yield path


def _dropped(invoice: HRInvoice) -> Iterator[str]:
    """Fields that are set but that the XML cannot hold."""
    if payment := invoice.payment_means:
        if not payment.iban and (payment.account_name or payment.bic):
            yield "payment_means.account_name and bic need iban."
    if representative := invoice.tax_representative:
        extra = representative.model_dump(exclude={"name", "address", "vat_id"})
        if any(extra.values()):
            yield "tax_representative takes name, address and vat_id only."
    for attachment in invoice.attachments:
        if attachment.content_base64 is None and (attachment.mime_code or attachment.filename):
            yield f"attachments {attachment.id}: mime_code and filename need content_base64."
    if len(invoice.buyer.identifiers) > 1:
        yield "buyer.identifiers takes one identifier (BT-46)."
    for role, party in (("seller", invoice.seller), ("buyer", invoice.buyer)):
        for identifier in party.identifiers:
            if identifier.scheme_name is not None:
                yield f"{role}.identifiers: scheme_name is not in BT-29 or BT-46; use scheme_id."
            if identifier.scheme_id == "SEPA":
                yield (
                    f"{role}.identifiers: scheme SEPA is the creditor identifier, "
                    "set payment_means.creditor_id."
                )
            if identifier.scheme_id == "" or identifier.id != identifier.id.strip():
                yield f"{role}.identifiers: empty scheme_id or spaces around id."
        if party.electronic_address_scheme and not party.electronic_address:
            yield f"{role}.electronic_address_scheme needs electronic_address."


def _refusals(invoice: HRInvoice) -> list[str]:
    """Reasons why the XML would be written wrongly."""
    reasons = []
    if invoice.profile != CIUS_HR_PROFILE:
        reasons.append(f"profile must be {CIUS_HR_PROFILE}.")
    if fields := list(_too_precise(invoice.model_dump())):
        reasons.append(f"More than two decimals in {', '.join(fields)}: they would be rounded.")
    reasons.extend(_dropped(invoice))
    return reasons


def _file_name(invoice: HRInvoice) -> str:
    number = re.sub(r"[^A-Za-z0-9-]+", "_", invoice.invoice_number).strip("_") or "invoice"
    return safe_path_segment(f"{invoice.invoice_type_code}_{number[:80]}.xml", label="file_name")


def _build(invoice: HRInvoice, type_codes: tuple[str, ...]) -> BuiltInvoice:
    if invoice.invoice_type_code not in type_codes:
        raise ValidationError(f"Not built. invoice_type_code must be one of {type_codes}.")
    if reasons := _refusals(invoice):
        raise DocumentGenerationError("Not built. " + " ".join(reasons))
    xml = HRUBLSerializer().serialize(invoice)
    validation = validate_invoice(xml)
    return BuiltInvoice(
        xml=xml.decode("utf-8"),
        file_name=_file_name(invoice),
        xml_sha256=validation.xml_sha256,
        ready_to_send=validation.valid is True,
        validation=validation,
    )


def hr__generate_invoice(invoice: HRInvoiceInput) -> BuiltInvoice:
    """Build a CIUS-HR UBL Invoice (type 82, 326, 380, 383, 384, 386, 394) and validate it.

    Fields follow EN 16931 plus the Croatian ones. Required by the Croatian rules: issue_time,
    business_process (P1 to P12 or P99:label, see hr__list_business_processes), both
    electronic_address values (scheme 9934 is followed by the OIB), seller_contact with the
    operator's OIB (id) and name, and a KPD code per line (classifications with list_id CG).
    Lines in category E or O need hr_category and an exemption reason (hr__list_vat_categories);
    category E also needs hr_tax_total and hr_tax_lines. All totals are inputs, not calculated.
    The rules check them; this package also compares hr_tax_lines with the lines and document
    allowances and charges. ready_to_send needs both compiled rule sets and the UBL schemas.
    Business units go in seller.identifiers or buyer.identifiers as id "9934:OIB::HR99:code"
    without scheme_id; other identifiers may carry an ISO 6523 scheme_id; the buyer takes one.
    Amounts have at most two decimals. Unknown field names and invalid OIBs are refused. This
    tool sends and signs nothing.
    """
    return _build(invoice, INVOICE_TYPE_CODES)


def hr__generate_credit_note(credit_note: HRCreditNoteInput) -> BuiltInvoice:
    """Build a CIUS-HR UBL CreditNote (type 381) and validate it.

    Same fields as hr__generate_invoice. Amounts are positive. Name the invoice being credited
    in preceding_invoice_reference and preceding_invoice_date. This tool sends nothing.
    """
    return _build(credit_note, (CREDIT_NOTE_TYPE_CODE,))
