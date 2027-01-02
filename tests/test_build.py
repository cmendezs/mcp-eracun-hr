"""Building, validation, round trip and refusals."""

from __future__ import annotations

from typing import Any

import pytest
from mcp_einvoicing_core.exceptions import DocumentGenerationError, ValidationError
from pydantic import ValidationError as PydanticValidationError

from mcp_eracun_hr.constants import CIUS_HR_PROFILE, INVOICE_TYPE_CODES
from mcp_eracun_hr.models.invoice import HRCreditNoteInput, HRInvoiceInput
from mcp_eracun_hr.tools.hr__build import (
    BuiltInvoice,
    hr__generate_credit_note,
    hr__generate_invoice,
)
from mcp_eracun_hr.tools.hr__parse import hr__parse_invoice
from mcp_eracun_hr.tools.hr__validate import hr__validate_invoice
from tests.conftest import (
    BUYER_OIB,
    SELLER_OIB,
    consumption_tax_payload,
    exempt_payload,
    line,
    party,
    payload,
)


def build(data: dict[str, Any] | None = None, **changes: Any) -> BuiltInvoice:
    return hr__generate_invoice(HRInvoiceInput.model_validate((data or payload()) | changes))


def credit_note(**changes: Any) -> BuiltInvoice:
    data = payload(
        business_process="P9",
        preceding_invoice_reference="1-P1-1",
        preceding_invoice_date="2026-03-05",
        **changes,
    )
    return hr__generate_credit_note(HRCreditNoteInput.model_validate(data))


def errors(built: BuiltInvoice) -> set[str]:
    return {m.rule_id for c in built.validation.checks for m in c.errors}


def assert_passes(built: BuiltInvoice) -> None:
    assert built.ready_to_send, built.validation.checks
    assert built.validation.status == "valid"
    names = ["cius-hr", "en16931", "ubl-2.1-hr-xsd", "hr-vat-breakdown"]
    assert [c.name for c in built.validation.checks] == names[: 3 + ("HRTaxTotal" in built.xml)]
    assert all(c.passed is True for c in built.validation.checks)
    assert CIUS_HR_PROFILE in built.xml


def assert_round_trip(built: BuiltInvoice) -> None:
    parsed = hr__parse_invoice(built.xml).invoice
    rebuilt = hr__generate_invoice(HRInvoiceInput.model_validate(parsed.model_dump())).xml
    assert rebuilt == built.xml


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize("code", INVOICE_TYPE_CODES)
def test_invoice_types_pass_rules_and_schema(code: str) -> None:
    assert_passes(build(invoice_type_code=code))


@pytest.mark.usefixtures("rules")
def test_credit_note_passes_rules_and_schema() -> None:
    built = credit_note()
    assert_passes(built)
    assert "<CreditNote " in built.xml
    assert built.file_name == "381_1-P1-1.xml"
    assert hr__parse_invoice(built.xml).invoice.due_date is not None


@pytest.mark.usefixtures("rules")
def test_2027_invoice_uses_the_december_rules() -> None:
    built = build(invoice_date="2027-01-01", due_date="2027-01-15")
    assert_passes(built)
    assert built.validation.rules_version_expected == "21122026"
    assert built.validation.checks[0].version == "21122026"
    last_2026 = build(invoice_date="2026-12-31", due_date="2027-01-15")
    assert last_2026.validation.checks[0].version == "13032026-2"


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize("data", [exempt_payload(), consumption_tax_payload()])
def test_hr_extension_passes_and_round_trips(data: dict[str, Any]) -> None:
    built = build(data)
    assert_passes(built)
    assert "HRFISK20Data" in built.xml
    assert_round_trip(built)


@pytest.mark.usefixtures("rules")
def test_reverse_charge() -> None:
    reason = "Prijenos porezne obveze"
    built = build(
        line_items=[line(tax_category="AE", tax_rate="0", hr_category="HR:AE")],
        tax_lines=[
            {
                "category": "AE",
                "rate": "0",
                "taxable_amount": "100",
                "tax_amount": "0",
                "exemption_reason": reason,
                "exemption_reason_code": "VATEX-EU-AE",
            }
        ],
        tax_total="0",
        tax_inclusive_amount="100",
        amount_due="100",
    )
    assert_passes(built)


@pytest.mark.usefixtures("rules")
def test_seller_outside_the_vat_system() -> None:
    seller = party("Obrt", SELLER_OIB) | {
        "vat_id": None,
        "tax_registration_id": SELLER_OIB,
        "legal_registration_id": SELLER_OIB,
        "legal_registration_id_scheme": "0088",
    }
    built = build(exempt_payload(seller=seller, cash_accounting_note=None))
    assert_passes(built)
    assert "FRE" in built.xml
    assert hr__parse_invoice(built.xml).invoice.seller.tax_registration_id == SELLER_OIB
    assert_round_trip(built)


@pytest.mark.usefixtures("rules")
def test_optional_fields_pass_rules_and_round_trip() -> None:
    built = build(
        cash_accounting_note="Obračun po naplaćenoj naknadi",
        note="Prva napomena",
        additional_notes=["Druga napomena"],
        delivery_date="2026-03-04",
        buyer_reference="ref",
        purchase_order_reference="N-1",
        contract_reference="U-1",
        billing_period_start="2026-03-01",
        billing_period_end="2026-03-04",
        seller_additional_legal_info="Temeljni kapital 2.500,00 EUR",
        line_items=[line(seller_article_id="S-1", buyer_article_id="B-1", description="Opis")],
        attachments=[
            {"id": "A1", "content_base64": "aGVsbG8=", "mime_code": "text/csv", "filename": "a.csv"}
        ],
    )
    assert_passes(built)
    assert_round_trip(built)


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize(
    ("changes", "rule"),
    [
        ({"issue_time": None}, "HR-BR-2"),
        ({"invoice_date": "2025-12-31"}, "HR-BR-40"),
        ({"invoice_number": "1 P1 1"}, "HR-BR-1"),
        ({"business_process": "P13"}, "HR-BR-34"),
        ({"due_date": None}, "HR-BR-4"),
        ({"seller_contact": None}, "HR-BR-37"),
        ({"line_items": [line(classifications=[])]}, "HR-BR-25"),
        (
            {"line_items": [line(classifications=[{"code": "99.99.99", "list_id": "CG"}])]},
            "HR-BR-CL-2",
        ),
        (
            {
                "buyer": party("Kupac", BUYER_OIB)
                | {"electronic_address": None, "electronic_address_scheme": None}
            },
            "HR-BR-10",
        ),
        ({"line_items": [line(hr_category="HR:PDV99")]}, "HR-BR-CL-1"),
        (exempt_payload(hr_tax_total=None, hr_tax_lines=[]), "HR-BR-26"),
        ({"tax_inclusive_amount": "999"}, "BR-CO-15"),
    ],
)
def test_broken_invoices_fail_with_the_rule(changes: dict[str, Any], rule: str) -> None:
    built = build(**changes)
    assert not built.ready_to_send
    assert built.validation.valid is False
    assert rule in errors(built), errors(built)


@pytest.mark.usefixtures("rules")
def test_invalid_operator_oib_in_received_xml_fails() -> None:
    xml = build().xml.replace("30000000032", "30000000033")
    result = hr__validate_invoice(xml)
    assert "HR-BR-9" in {m.rule_id for c in result.checks for m in c.errors}


def test_without_rules_the_result_is_unavailable() -> None:
    built = build()
    assert built.validation.valid is None
    assert built.validation.status == "unavailable"
    assert not built.ready_to_send
    assert "HR_CIUS_2026_RULES_DIR" in (built.validation.warning or "")


@pytest.mark.parametrize("folder", ["/nonexistent-folder", ""])
def test_missing_rules_folder_is_never_a_pass(monkeypatch: pytest.MonkeyPatch, folder: str) -> None:
    monkeypatch.setenv("HR_CIUS_2026_RULES_DIR", folder)
    assert build().validation.status == "unavailable"


@pytest.mark.usefixtures("rules")
def test_2027_invoice_without_the_2027_folder_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("HR_CIUS_2027_RULES_DIR")
    assert build(invoice_date="2027-02-01", due_date="2027-02-15").validation.valid is None


@pytest.mark.usefixtures("rules")
def test_schema_failure_wins_over_missing_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    xml = build().xml.replace("<cbc:IssueDate>", "<cbc:Bogus>x</cbc:Bogus><cbc:IssueDate>")
    monkeypatch.delenv("HR_CIUS_2026_RULES_DIR")
    assert hr__validate_invoice(xml).status == "invalid"


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"tax_total": "25.001"}, "tax_total"),
        ({"profile": "urn:cen.eu:en16931:2017"}, "profile must be"),
        ({"payment_means": {"type_code": "30", "bic": "ZABAHR2X"}}, "need iban"),
    ],
)
def test_refusals(changes: dict[str, Any], fragment: str) -> None:
    with pytest.raises(DocumentGenerationError, match=fragment):
        build(**changes)


@pytest.mark.parametrize(
    "extra",
    [
        {"legal_registration_id": "080000000"},
        {"legal_registration_id": "080000000", "legal_registration_id_scheme": "0088"},
    ],
)
def test_tax_representative_registration_is_refused(extra: dict[str, str]) -> None:
    """EN 16931 has no such term for a tax representative (BG-11)."""
    representative = party("Zastupnik", BUYER_OIB) | {
        "electronic_address": None,
        "electronic_address_scheme": None,
    }
    with pytest.raises(DocumentGenerationError, match="name, address and vat_id only"):
        build(tax_representative=representative | extra)


UNIT = f"9934:{SELLER_OIB}::HR99:12345"


@pytest.mark.usefixtures("rules")
def test_party_identifiers_pass_rules_and_round_trip() -> None:
    seller = party("Prodavatelj d.o.o.", SELLER_OIB) | {
        "identifiers": [{"id": UNIT}, {"id": "3855123456788", "scheme_id": "0088"}]
    }
    buyer = party("Kupac d.o.o.", BUYER_OIB) | {"identifiers": [{"id": f"9934:{BUYER_OIB}"}]}
    built = build(seller=seller, buyer=buyer)
    assert_passes(built)
    assert f"<cbc:ID>{UNIT}</cbc:ID>" in built.xml
    assert 'schemeID="0088"' in built.xml
    parsed = hr__parse_invoice(built.xml).invoice
    assert [i.id for i in parsed.seller.identifiers] == [UNIT, "3855123456788"]
    assert parsed.buyer.identifiers[0].id == f"9934:{BUYER_OIB}"
    assert_round_trip(built)


@pytest.mark.parametrize(
    ("role", "identifiers", "fragment"),
    [
        ("buyer", [{"id": "a"}, {"id": "b"}], "one identifier"),
        ("seller", [{"id": "a", "scheme_name": "CR"}], "scheme_name"),
        ("seller", [{"id": "a", "scheme_id": "SEPA"}], "creditor_id"),
        ("seller", [{"id": "a", "scheme_id": ""}], "empty scheme_id"),
        ("buyer", [{"id": " a "}], "spaces"),
        ("tax_representative", [{"id": "a"}], "name, address and vat_id only"),
    ],
)
def test_identifiers_that_cannot_be_written_are_refused(
    role: str, identifiers: list[dict[str, str]], fragment: str
) -> None:
    oib = SELLER_OIB if role == "seller" else BUYER_OIB
    changed = party("A", oib) | {"identifiers": identifiers}
    if role == "tax_representative":
        changed |= {"electronic_address": None, "electronic_address_scheme": None}
    with pytest.raises(DocumentGenerationError, match=fragment):
        build(**{role: changed})


def test_wrong_type_code_is_refused() -> None:
    with pytest.raises(ValidationError, match="invoice_type_code"):
        build(invoice_type_code="381")


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"line_items": [line(line_charges=[])]}, "line_charges"),
        ({"seller": party("A", SELLER_OIB) | {"vat_id": "HR12345678901"}}, "seller.vat_id"),
        ({"seller_contact": {"id": "12345678901", "name": "x"}}, "seller_contact.id"),
        ({"hr_tax_total": "0"}, "go together"),
        (
            {"seller": party("A", SELLER_OIB) | {"identifiers": [{"id": "9934:12345678901"}]}},
            "seller.identifiers.0.id",
        ),
    ],
)
def test_bad_input_is_refused(changes: dict[str, Any], fragment: str) -> None:
    with pytest.raises(PydanticValidationError, match=fragment):
        build(**changes)


def test_file_name_has_no_path_characters() -> None:
    assert build(invoice_number="../../a?b#c/1").file_name == "380_a_b_c_1.xml"
