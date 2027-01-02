"""Build an unsigned eInvoice fiscalisation request (EvidentirajERacunZahtjev).

Experimental: built from the fiscalisation specification and its schema, never accepted by the
Tax Administration, and without the XAdES signature the service requires. Where the HR VAT
breakdown is present it is reported instead of the EN 16931 one; the specification allows both
sources and this choice is an inference.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from lxml import etree
from mcp_einvoicing_core.exceptions import DocumentGenerationError
from mcp_einvoicing_core.models import TaxIdentifier
from mcp_einvoicing_core.xml_utils import format_amount
from pydantic import BaseModel

from mcp_eracun_hr.constants import FISCAL_NS
from mcp_eracun_hr.models.invoice import HRInvoice, HRParty
from mcp_eracun_hr.standards.ubl import NS, exact
from mcp_eracun_hr.tools.hr__parse import parse_invoice
from mcp_eracun_hr.validators.xml_input import read_invoice_root

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
_ZAGREB = ZoneInfo("Europe/Zagreb")
_MAX_INVOICES = 100
_FIRST_DATE = date(2026, 1, 1)


class FiscalizationRequest(BaseModel):
    xml: str
    request_id: str
    invoice_count: int
    signed: bool = False
    experimental: bool = True
    note: str = (
        "EXPERIMENTAL and UNSIGNED: the service refuses it as it is. It needs an XAdES-B "
        "signature with your fiscalisation certificate, and the format was never tested "
        "against the Tax Administration. It was not checked against the schema, and the "
        "invoices were not validated: run hr__validate_invoice. Nothing was sent. Data with "
        "no field in the request is left out."
    )


def _el(parent: etree._Element, name: str, text: str | None = None) -> etree._Element:
    element = etree.SubElement(parent, f"{{{FISCAL_NS}}}{name}")
    if text is not None:
        element.text = text
    return element


def _opt(parent: etree._Element, name: str, text: str | None) -> None:
    if text:
        _el(parent, name, text)


def _oib(value: str | None, what: str) -> str:
    cleaned = (value or "").strip().upper().removeprefix("HR")
    ok, error = TaxIdentifier.validate_hr_oib(cleaned)
    if not ok:
        raise DocumentGenerationError(f"Not built. {what}: {error}")
    return cleaned


def _party_oib(party: HRParty, what: str) -> str:
    return _oib(party.vat_id or party.tax_registration_id or party.legal_registration_id, what)


def _invoice(parent: etree._Element, invoice: HRInvoice) -> tuple[str, str]:
    """Add one ERacun and return (seller OIB, buyer OIB)."""
    number = invoice.invoice_number
    if invoice.invoice_date < _FIRST_DATE:
        raise DocumentGenerationError(f"Not built. {number}: issued before 2026-01-01.")
    if not invoice.business_process:
        raise DocumentGenerationError(f"Not built. {number}: no business_process (BT-23).")
    contact = invoice.seller_contact
    seller = _party_oib(invoice.seller, f"{number} seller OIB")
    buyer = _party_oib(invoice.buyer, f"{number} buyer OIB")
    operator = _oib(contact.id if contact else None, f"{number} operator OIB")

    record = _el(parent, "ERacun")
    _el(record, "brojDokumenta", number)
    _el(record, "datumIzdavanja", invoice.invoice_date.isoformat())
    _el(record, "vrstaDokumenta", invoice.invoice_type_code)
    _el(record, "valutaERacuna", invoice.currency_code)
    if invoice.due_date:
        _el(record, "datumDospijecaPlacanja", invoice.due_date.isoformat())
    _el(record, "vrstaPoslovnogProcesa", invoice.business_process)
    _opt(record, "referencaNaUgovor", invoice.contract_reference)
    if invoice.delivery_date:
        _el(record, "datumIsporuke", invoice.delivery_date.isoformat())
    if invoice.preceding_invoice_reference:
        if not invoice.preceding_invoice_date:
            raise DocumentGenerationError(f"Not built. {number}: preceding_invoice_date missing.")
        previous = _el(record, "PrethodniERacun")
        _el(previous, "brojDokumenta", invoice.preceding_invoice_reference)
        _el(previous, "datumIzdavanja", invoice.preceding_invoice_date.isoformat())

    issuer = _el(record, "Izdavatelj")
    _el(issuer, "ime", invoice.seller.name)
    _el(issuer, "oibPorezniBroj", seller)
    _el(issuer, "oibOperatera", operator)
    recipient = _el(record, "Primatelj")
    _el(recipient, "ime", invoice.buyer.name)
    _el(recipient, "oibPorezniBroj", buyer)

    if (payment := invoice.payment_means) and payment.iban:
        transfer = _el(record, "PrijenosSredstava")
        _el(transfer, "identifikatorRacunaZaPlacanje", payment.iban)
        _opt(transfer, "nazivRacunaZaPlacanje", payment.account_name)
        _opt(transfer, "identifikatorPruzateljaPlatnihUsluga", payment.bic)

    totals = _el(record, "DokumentUkupanIznos")
    for name, value, always in (
        ("neto", invoice.sum_of_line_net_amounts, True),
        ("popust", invoice.allowances_total, False),
        ("trosak", invoice.charges_total, False),
        ("iznosBezPdv", invoice.tax_exclusive_amount, True),
        ("pdv", invoice.tax_total, True),
        ("iznosSPdv", invoice.tax_inclusive_amount, True),
        ("placeniIznos", invoice.prepaid_amount, False),
        ("iznosKojiDospijevaZaPlacanje", invoice.amount_due, True),
    ):
        if always or value:
            _el(totals, name, format_amount(value))

    for category, taxable, tax, rate, code, reason, label in _breakdown(invoice):
        entry = _el(record, "RaspodjelaPdv")
        _el(entry, "kategorijaPdv", category)
        _el(entry, "oporeziviIznos", format_amount(taxable))
        _el(entry, "iznosPoreza", format_amount(tax))
        if rate is not None and category != "O":
            _el(entry, "stopa", exact(rate))
        _opt(entry, "razlogOslobodenja", code)
        _opt(entry, "tekstRazlogaOslobodenja", reason)
        _opt(entry, "hrOznakaKategorijaPdv", label)

    for ac in invoice.allowances_charges:
        if ac.is_charge:
            entry = _el(record, "DokumentTrosak")
            _el(entry, "iznosTrosak", format_amount(ac.amount))
            _el(entry, "kategorijaPdv", ac.tax_category)
            _opt(entry, "hrOznakaPorezneKategorije", ac.hr_category)
            if ac.tax_category != "O":
                _el(entry, "stopaPdv", exact(ac.tax_rate))
            _opt(entry, "tekstRazlogaOslobodenjaPdv", ac.exemption_reason)
            _opt(entry, "razlogOslobodenjaPdv", ac.exemption_reason_code)
        else:
            entry = _el(record, "DokumentPopust")
            _el(entry, "iznosPopust", format_amount(ac.amount))
            _el(entry, "kategorijaPdv", ac.tax_category)
            if ac.tax_category != "O":
                _el(entry, "stopaPdv", exact(ac.tax_rate))
            _opt(entry, "tekstRazlogaPopusta", ac.reason)
            _opt(entry, "razlogPopusta", ac.reason_code)

    for line in invoice.line_items:
        item = _el(record, "StavkaERacuna")
        _el(item, "kolicina", exact(line.quantity))
        _el(item, "jedinicaMjere", line.unit_code)
        _el(item, "neto", format_amount(line.line_net_amount))
        _el(item, "artiklNetoCijena", exact(line.unit_price))
        _el(item, "artiklOsnovnaKolicina", exact(line.unit_price_base_quantity))
        _el(item, "artiklJedinicaMjereZaOsnovnuKolicinu", line.unit_code)
        _el(item, "artiklKategorijaPdv", line.tax_category)
        if line.tax_category != "O":
            _el(item, "artiklStopaPdv", exact(line.tax_rate))
        _el(item, "artiklNaziv", line.name)
        _opt(item, "artiklOpis", line.description)
        _opt(item, "artiklHrOznakaKategorijaPdv", line.hr_category)
        for classification in line.classifications:
            if classification.list_id == "CG":
                wrapper = _el(item, "ArtiklIdentifikatorKlasifikacija")
                _el(wrapper, "identifikatorKlasifikacije", classification.code)
                _el(wrapper, "identifikatorSheme", "CG")
                _opt(wrapper, "verzijaSheme", classification.list_version_id)

    _el(record, "indikatorKopije", "true" if invoice.copy_indicator else "false")
    return seller, buyer


_Breakdown = tuple[str, Decimal, Decimal, Decimal | None, str | None, str | None, str | None]


def _breakdown(invoice: HRInvoice) -> list[_Breakdown]:
    if invoice.hr_tax_lines:
        return [
            (
                t.category,
                t.taxable_amount,
                t.tax_amount,
                t.rate,
                t.exemption_reason_code,
                t.exemption_reason,
                t.name,
            )
            for t in invoice.hr_tax_lines
        ]
    return [
        (
            t.category,
            t.taxable_amount,
            t.tax_amount,
            t.rate,
            t.exemption_reason_code,
            t.exemption_reason,
            None,
        )
        for t in invoice.tax_lines
    ]


def build_request(
    invoices: Sequence[HRInvoice],
    direction: Literal["I", "U"],
    sent_at: datetime | None = None,
) -> FiscalizationRequest:
    if not 1 <= len(invoices) <= _MAX_INVOICES:
        raise DocumentGenerationError(f"Not built. Give 1 to {_MAX_INVOICES} invoices.")
    moment = sent_at or datetime.now(_ZAGREB)
    if moment.tzinfo is not None:
        moment = moment.astimezone(_ZAGREB)

    envelope = etree.Element(f"{{{SOAP_NS}}}Envelope", nsmap={"soapenv": SOAP_NS})
    body = etree.SubElement(envelope, f"{{{SOAP_NS}}}Body")
    request = etree.SubElement(
        body, f"{{{FISCAL_NS}}}EvidentirajERacunZahtjev", nsmap={"fis": FISCAL_NS}
    )
    request_id = str(uuid.uuid4())
    request.set(f"{{{FISCAL_NS}}}id", request_id)
    header = _el(request, "Zaglavlje")
    _el(
        header,
        "datumVrijemeSlanja",
        f"{moment:%Y-%m-%dT%H:%M:%S}.{moment.microsecond // 100:04d}",
    )
    _el(header, "vrstaERacuna", direction)

    parties = [_invoice(request, invoice) for invoice in invoices]
    # One request reports for one taxpayer: the issuer (I) or the recipient (U).
    if len({seller if direction == "I" else buyer for seller, buyer in parties}) > 1:
        role = "seller" if direction == "I" else "buyer"
        raise DocumentGenerationError(f"Not built. All invoices need the same {role}.")

    xml = etree.tostring(envelope, xml_declaration=True, encoding="UTF-8", pretty_print=True)
    return FiscalizationRequest(
        xml=xml.decode("utf-8"), request_id=request_id, invoice_count=len(invoices)
    )


def _read_for_request(data: bytes) -> HRInvoice:
    """Read an invoice, and refuse it when data the request has a field for would be lost."""
    invoice = parse_invoice(data).invoice
    root = read_invoice_root(data)

    def values(path: str) -> list[str]:
        return [(e.text or "").strip() for e in root.findall(path, NS)]

    lost = []
    preceding = values("cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID")
    if len(preceding) > 1 or any(p != invoice.preceding_invoice_reference for p in preceding):
        lost.append("more than one preceding invoice (BT-25)")
    iban = invoice.payment_means.iban if invoice.payment_means else None
    if any(a != iban for a in values("cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID")):
        lost.append("more than one payment account (BT-84)")
    if root.find(".//cac:Price/cac:AllowanceCharge/cbc:BaseAmount", NS) is not None:
        lost.append("the gross price (BT-148)")
    if lost:
        raise DocumentGenerationError(
            f"Not built. {invoice.invoice_number}: the request would leave out {', '.join(lost)}, "
            "which this package does not read."
        )
    return invoice


def hr__build_fiscalization_request(
    invoices_xml: list[str],
    direction: Literal["I", "U"],
    sent_at: datetime | None = None,
) -> FiscalizationRequest:
    """EXPERIMENTAL: build an UNSIGNED eInvoice fiscalisation request. It cannot be submitted.

    invoices_xml: 1 to 100 UBL invoices or credit notes (CIUS-HR). direction: I for invoices
    you issued (same seller in all), U for invoices you received (same buyer in all). sent_at
    defaults to now, in Croatian time. The XML needs a signature before the Tax Administration
    would accept it, and has not been tested with that service. Nothing is sent. An invoice
    with several preceding invoices or payment accounts, or with a gross price, is refused.
    """
    invoices = [_read_for_request(xml.encode("utf-8")) for xml in invoices_xml]
    return build_request(invoices, direction, sent_at)
