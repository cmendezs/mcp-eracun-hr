"""UBL 2.1 serialiser and parser for CIUS-HR with the HR extension.

Adds to the shared EN 16931 UBL mapping: ``hrextac:HRFISK20Data``, the HR category label and
exemption reason of a line or document allowance or charge, and the legal (BT-30 / BT-47) and
non-VAT tax registration (BT-32) of a party.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from lxml import etree
from mcp_einvoicing_core.en16931 import (
    EN16931AllowanceCharge,
    EN16931ExtendedInvoice,
    EN16931LineItem,
    EN16931Party,
)
from mcp_einvoicing_core.wire_formats import (
    EN16931ExtendedUBLParser,
    EN16931ExtendedUBLSerializer,
)
from mcp_einvoicing_core.xml_utils import format_amount, safe_fromstring

from mcp_eracun_hr.constants import HR_EXTENSION_NS
from mcp_eracun_hr.models.invoice import HRInvoice

CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
EXT = "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"
NS = {"cac": CAC, "cbc": CBC, "ext": EXT, "hr": HR_EXTENSION_NS}


def exact(value: Decimal) -> str:
    """A rate or percentage written unrounded, without an exponent."""
    return format(value, "f")


def _add(parent: etree._Element, ns: str, local: str, text: str | None = None) -> etree._Element:
    element = etree.SubElement(parent, f"{{{ns}}}{local}")
    if text is not None:
        element.text = text
    return element


def _national_category(category: etree._Element, item: Any) -> None:
    """Add cbc:Name and the exemption reason to a TaxCategory, in schema order."""
    if name := getattr(item, "hr_category", None):
        element = etree.Element(f"{{{CBC}}}Name")
        element.text = name
        category.insert(1, element)
    scheme = category.find(f"{{{CAC}}}TaxScheme")
    if scheme is None:
        return
    for local, attribute in (
        ("TaxExemptionReasonCode", "exemption_reason_code"),
        ("TaxExemptionReason", "exemption_reason"),
    ):
        if value := getattr(item, attribute, None):
            element = etree.Element(f"{{{CBC}}}{local}")
            element.text = value
            scheme.addprevious(element)


class HRUBLSerializer(EN16931ExtendedUBLSerializer):
    """CIUS-HR UBL output."""

    def _get_party_legal_entity_company_id(
        self, party: EN16931Party
    ) -> tuple[str, str | None] | None:
        value = getattr(party, "legal_registration_id", None)
        return (value, None) if value else None

    def _get_party_tax_schemes(self, party: EN16931Party) -> list[tuple[str, str]]:
        schemes = super()._get_party_tax_schemes(party)
        if registration := getattr(party, "tax_registration_id", None):
            schemes.append((registration, getattr(party, "tax_registration_scheme", "FRE")))
        return schemes

    def _build_allowance_charge(
        self, parent: etree._Element, ac: EN16931AllowanceCharge, currency: str
    ) -> None:
        super()._build_allowance_charge(parent, ac, currency)
        category = parent[-1].find(f"{{{CAC}}}TaxCategory")
        if category is not None:
            _national_category(category, ac)

    def _build_line(
        self,
        parent: etree._Element,
        line: EN16931LineItem,
        currency: str,
        line_tag: str,
        is_credit_note: bool,
    ) -> None:
        super()._build_line(parent, line, currency, line_tag, is_credit_note)
        category = parent[-1].find(f"{{{CAC}}}Item/{{{CAC}}}ClassifiedTaxCategory")
        if category is not None:
            _national_category(category, line)

    def _get_ubl_extensions(self, invoice: EN16931ExtendedInvoice) -> list[etree._Element]:
        others = super()._get_ubl_extensions(invoice)
        data = self._hr_data(invoice) if isinstance(invoice, HRInvoice) else None
        return [data, *others] if data is not None else others

    @staticmethod
    def _hr_data(invoice: HRInvoice) -> etree._Element | None:
        root = etree.Element(
            f"{{{HR_EXTENSION_NS}}}HRFISK20Data", nsmap={"hrextac": HR_EXTENSION_NS}
        )

        def amount(parent: etree._Element, ns: str, local: str, value: Decimal) -> None:
            _add(parent, ns, local, format_amount(value)).set("currencyID", invoice.currency_code)

        if invoice.cash_accounting_note:
            _add(root, HR_EXTENSION_NS, "HRObracunPDVPoNaplati", invoice.cash_accounting_note)
        if invoice.hr_tax_total is not None:
            total = _add(root, HR_EXTENSION_NS, "HRTaxTotal")
            amount(total, CBC, "TaxAmount", invoice.hr_tax_total)
            for line in invoice.hr_tax_lines:
                subtotal = _add(total, HR_EXTENSION_NS, "HRTaxSubtotal")
                amount(subtotal, CBC, "TaxableAmount", line.taxable_amount)
                amount(subtotal, CBC, "TaxAmount", line.tax_amount)
                category = _add(subtotal, HR_EXTENSION_NS, "HRTaxCategory")
                _add(category, CBC, "ID", line.category)
                if line.name:
                    _add(category, CBC, "Name", line.name)
                if line.rate is not None:
                    _add(category, CBC, "Percent", exact(line.rate))
                if line.exemption_reason_code:
                    _add(category, CBC, "TaxExemptionReasonCode", line.exemption_reason_code)
                if line.exemption_reason:
                    _add(category, CBC, "TaxExemptionReason", line.exemption_reason)
                scheme = _add(category, HR_EXTENSION_NS, "HRTaxScheme")
                _add(scheme, CBC, "ID", line.tax_scheme)
        if invoice.hr_tax_exclusive_amount is not None and invoice.out_of_scope_amount is not None:
            monetary = _add(root, HR_EXTENSION_NS, "HRLegalMonetaryTotal")
            amount(monetary, CBC, "TaxExclusiveAmount", invoice.hr_tax_exclusive_amount)
            amount(monetary, HR_EXTENSION_NS, "OutOfScopeOfVATAmount", invoice.out_of_scope_amount)
        return root if len(root) else None


def _text(element: etree._Element, path: str) -> str | None:
    found = element.find(path, NS)
    value = found.text.strip() if found is not None and found.text else ""
    return value or None


def _category_fields(category: etree._Element | None) -> dict[str, str | None]:
    if category is None:
        return {}
    return {
        "hr_category": _text(category, "cbc:Name"),
        "exemption_reason_code": _text(category, "cbc:TaxExemptionReasonCode"),
        "exemption_reason": _text(category, "cbc:TaxExemptionReason"),
    }


def _hr_extension(data: etree._Element) -> dict[str, Any]:
    lines = []
    for subtotal in data.findall("hr:HRTaxTotal/hr:HRTaxSubtotal", NS):
        category = "hr:HRTaxCategory"
        lines.append(
            {
                "category": _text(subtotal, f"{category}/cbc:ID") or "",
                "name": _text(subtotal, f"{category}/cbc:Name"),
                "rate": _text(subtotal, f"{category}/cbc:Percent"),
                "taxable_amount": _text(subtotal, "cbc:TaxableAmount"),
                "tax_amount": _text(subtotal, "cbc:TaxAmount"),
                "exemption_reason_code": _text(subtotal, f"{category}/cbc:TaxExemptionReasonCode"),
                "exemption_reason": _text(subtotal, f"{category}/cbc:TaxExemptionReason"),
                "tax_scheme": _text(subtotal, f"{category}/hr:HRTaxScheme/cbc:ID") or "VAT",
            }
        )
    return {
        "cash_accounting_note": _text(data, "hr:HRObracunPDVPoNaplati"),
        "hr_tax_total": _text(data, "hr:HRTaxTotal/cbc:TaxAmount"),
        "hr_tax_lines": lines,
        "hr_tax_exclusive_amount": _text(data, "hr:HRLegalMonetaryTotal/cbc:TaxExclusiveAmount"),
        "out_of_scope_amount": _text(data, "hr:HRLegalMonetaryTotal/hr:OutOfScopeOfVATAmount"),
    }


class HRUBLParser(EN16931ExtendedUBLParser):
    """Reads a UBL Invoice or CreditNote, including the HR fields."""

    _invoice_model = HRInvoice

    def parse(self, xml_bytes: bytes) -> HRInvoice:
        root = safe_fromstring(xml_bytes)
        parsed = self._extract(root).model_dump()

        for field, wrapper in (
            ("seller", "AccountingSupplierParty"),
            ("buyer", "AccountingCustomerParty"),
        ):
            party = root.find(f"cac:{wrapper}/cac:Party", NS)
            if party is None:
                continue
            parsed[field]["legal_registration_id"] = _text(
                party, "cac:PartyLegalEntity/cbc:CompanyID"
            )
            for scheme in party.findall("cac:PartyTaxScheme", NS):
                code = _text(scheme, "cac:TaxScheme/cbc:ID") or ""
                number = _text(scheme, "cbc:CompanyID")
                if code.upper() != "VAT" and number:
                    parsed[field]["tax_registration_id"] = number
                    parsed[field]["tax_registration_scheme"] = code or "FRE"

        lines = root.findall("cac:InvoiceLine", NS) or root.findall("cac:CreditNoteLine", NS)
        for target, element in zip(parsed["line_items"], lines, strict=True):
            target.update(_category_fields(element.find("cac:Item/cac:ClassifiedTaxCategory", NS)))
        for target, element in zip(
            parsed["allowances_charges"], root.findall("cac:AllowanceCharge", NS), strict=True
        ):
            target.update(_category_fields(element.find("cac:TaxCategory", NS)))

        # The HR data is mapped to fields, so it must not also stay a raw extension.
        data = root.find(".//hr:HRFISK20Data", NS)
        if data is not None:
            parsed.update(_hr_extension(data))
            parsed["ubl_extensions"] = [
                xml
                for xml in parsed["ubl_extensions"]
                if safe_fromstring(xml.encode("utf-8")).tag != data.tag
            ]
        return HRInvoice.model_validate(parsed)
