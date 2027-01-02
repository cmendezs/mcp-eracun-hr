"""No pass without every check, and no data lost without a message."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from mcp_einvoicing_core.exceptions import DocumentGenerationError

from mcp_eracun_hr.tools.hr__fiscalization import hr__build_fiscalization_request
from mcp_eracun_hr.tools.hr__lists import hr__check_kpd_code
from mcp_eracun_hr.tools.hr__parse import hr__parse_invoice
from mcp_eracun_hr.tools.hr__validate import hr__validate_invoice
from tests.conftest import consumption_tax_payload, exempt_payload, payload
from tests.test_build import build, errors

pytestmark = pytest.mark.usefixtures("rules")

DATED_2027 = {"invoice_date": "2027-01-05", "due_date": "2027-01-19"}


def _repeat(xml: str, tag: str, old: str, new: str) -> str:
    """Add a second copy of an aggregate, with one value changed."""
    match = re.search(rf"\s*<cac:{tag}>.*?</cac:{tag}>", xml, re.S)
    assert match
    copy = re.sub(r"\s*<cbc:PaymentDueDate>.*?</cbc:PaymentDueDate>", "", match[0])
    return xml[: match.end()] + copy.replace(old, new) + xml[match.end() :]


def _second_preceding() -> str:
    built = build(preceding_invoice_reference="A-1", preceding_invoice_date="2026-01-10")
    return _repeat(built.xml, "BillingReference", "A-1", "A-2")


def _second_account() -> str:
    return _repeat(build().xml, "PaymentMeans", "HR1210010051863000160", "HR1723600001101234565")


def _gross_price() -> str:
    discount = (
        "<cac:AllowanceCharge><cbc:ChargeIndicator>false</cbc:ChargeIndicator>"
        '<cbc:Amount currencyID="EUR">10</cbc:Amount>'
        '<cbc:BaseAmount currencyID="EUR">110</cbc:BaseAmount></cac:AllowanceCharge>'
    )
    xml, count = re.subn(r"</cac:Price>", discount + "</cac:Price>", build().xml)
    assert count == 1
    return xml


def test_broken_structure_without_schemas_is_not_a_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    xml = build().xml.replace("<cbc:IssueDate>", "<cbc:Bogus>x</cbc:Bogus><cbc:IssueDate>")
    monkeypatch.delenv("HR_UBL_XSD_DIR")
    result = hr__validate_invoice(xml)
    assert result.valid is None
    assert result.status == "unavailable"
    assert "HR_UBL_XSD_DIR" in (result.warning or "")
    built = build()
    assert built.validation.valid is None
    assert not built.ready_to_send


def test_wrong_rule_release_is_not_a_pass(
    monkeypatch: pytest.MonkeyPatch, rules_dirs: tuple[Path, Path]
) -> None:
    monkeypatch.setenv("HR_CIUS_2027_RULES_DIR", str(rules_dirs[0]))
    built = build(**DATED_2027)
    assert built.validation.valid is None
    assert not built.ready_to_send
    assert "21122026" in (built.validation.warning or "")
    kpd = hr__check_kpd_code("01.27.09", date(2027, 1, 5))
    assert kpd.listed is None
    assert kpd.rules_version_found == "13032026-2"


def test_the_expected_release_still_passes() -> None:
    assert build(**DATED_2027).ready_to_send
    kpd = hr__check_kpd_code("62.20.20", date(2027, 1, 5))
    assert (kpd.listed, kpd.rules_version_found) == (True, "21122026")


def test_issue_date_with_a_time_zone_keeps_its_rule_release() -> None:
    xml = build().xml.replace("2026-03-05</cbc:IssueDate>", "2026-03-05Z</cbc:IssueDate>")
    assert hr__validate_invoice(xml).rules_version_expected == "13032026-2"


def _changed(data: dict[str, Any], index: int, **changes: Any) -> dict[str, Any]:
    data["hr_tax_lines"][index] |= changes
    return data


WRONG_BREAKDOWNS = {
    "taxable amount": _changed(exempt_payload(), 0, taxable_amount="1"),
    "unknown category": _changed(exempt_payload(), 0, category="XX"),
    "scheme of another label": _changed(consumption_tax_payload(), 1, tax_scheme="CAR"),
    "unknown scheme": _changed(consumption_tax_payload(), 1, tax_scheme="FOO"),
    "label of no line": _changed(consumption_tax_payload(), 1, name="HR:PPMV"),
    "outside-VAT base": _changed(consumption_tax_payload(), 1, taxable_amount="30"),
    "rate of no line": payload(
        hr_tax_total="25",
        hr_tax_lines=[
            {
                "category": "S",
                "name": "HR:PDV13",
                "rate": "13",
                "taxable_amount": "100",
                "tax_amount": "25",
            }
        ],
    ),
}


@pytest.mark.parametrize("data", WRONG_BREAKDOWNS.values(), ids=WRONG_BREAKDOWNS.keys())
def test_wrong_croatian_breakdown_is_invalid(data: dict[str, Any]) -> None:
    built = build(data)
    assert built.validation.valid is False
    assert not built.ready_to_send
    assert any(rule.startswith("PKG-HR-VAT") for rule in errors(built))


@pytest.mark.parametrize("data", [exempt_payload(), consumption_tax_payload(), payload()])
def test_right_croatian_breakdown_passes(data: dict[str, Any]) -> None:
    assert build(data).ready_to_send


def test_nothing_is_reported_unread_for_an_own_invoice() -> None:
    assert hr__parse_invoice(build().xml).unread_elements == []


@pytest.mark.parametrize(
    ("make", "path"),
    [
        (_second_preceding, "BillingReference/InvoiceDocumentReference/ID"),
        (_second_account, "PaymentMeans/PayeeFinancialAccount/ID"),
        (_gross_price, "Price/AllowanceCharge/BaseAmount"),
    ],
)
def test_unread_data_is_listed_and_stops_the_request(make: Any, path: str) -> None:
    xml = make()
    assert any(p.endswith(path) for p in hr__parse_invoice(xml).unread_elements or [])
    with pytest.raises(DocumentGenerationError):
        hr__build_fiscalization_request([xml], "I")


def test_unread_element_without_a_request_field_is_listed() -> None:
    xml = build().xml.replace(
        "<cbc:DocumentCurrencyCode>",
        "<cbc:TaxPointDate>2026-02-28</cbc:TaxPointDate><cbc:DocumentCurrencyCode>",
    )
    assert hr__parse_invoice(xml).unread_elements == ["Invoice/TaxPointDate"]
    assert hr__build_fiscalization_request([xml], "I").invoice_count == 1
