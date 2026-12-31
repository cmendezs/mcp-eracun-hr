"""Every model field reaches the XML.

One field at a time is changed; the serialised XML must differ. A field that changes nothing
would be data lost without a word.
"""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel

from mcp_eracun_hr.models.invoice import HRInvoice
from mcp_eracun_hr.standards.ubl import HRUBLSerializer
from tests.conftest import (
    ADDRESS,
    BUYER_OIB,
    SELLER_OIB,
    consumption_tax_payload,
    line,
    party,
)

# Refused by the builder instead of written (see test_build.py and tools/hr__build.py).
NOT_WRITTEN = {
    f"tax_representative.{field}"
    for field in (
        "legal_registration_id",
        "legal_registration_id_scheme",
        "electronic_address",
        "electronic_address_scheme",
        "contact_name",
        "contact_phone",
        "contact_email",
        "identifiers.0.id",
        "identifiers.0.scheme_id",
        "identifiers.0.scheme_name",
    )
}

_CONTACT = {"contact_name": "n", "contact_phone": "1", "contact_email": "a@example.invalid"}
_ADDRESS = ADDRESS | {"line_two": "2. kat", "region": "Zagreb"}


def _party(name: str, oib: str) -> dict[str, Any]:
    return (
        party(name, oib)
        | _CONTACT
        | {
            "address": _ADDRESS,
            "legal_registration_id": "080000000",
            "legal_registration_id_scheme": "0088",
            "tax_registration_id": oib,
            "tax_registration_scheme": "FRE",
            "identifiers": [{"id": "3855123456788", "scheme_id": "0088", "scheme_name": "n"}],
        }
    )


def _full() -> HRInvoice:
    data = consumption_tax_payload(
        seller=_party("Prodavatelj d.o.o.", SELLER_OIB),
        buyer=_party("Kupac d.o.o.", BUYER_OIB),
        document_uuid="00000000-0000-0000-0000-000000000001",
        vat_accounting_currency_code="HRK",
        tax_total_in_accounting_currency="188",
        buyer_reference="r",
        purchase_order_reference="o",
        contract_reference="c",
        project_reference="p",
        note="n",
        additional_notes=["m"],
        delivery_date="2026-03-04",
        billing_period_start="2026-03-01",
        billing_period_end="2026-03-04",
        payment_terms="t",
        preceding_invoice_reference="0-P1-1",
        preceding_invoice_date="2026-02-01",
        copy_indicator=True,
        tax_point_date_code="3",
        seller_additional_legal_info="i",
        cash_accounting_note="Obračun po naplaćenoj naknadi",
        tax_representative={"name": "R", "address": _ADDRESS, "vat_id": f"HR{BUYER_OIB}"}
        | _CONTACT
        | {
            "electronic_address": "x",
            "electronic_address_scheme": "9934",
            "legal_registration_id": "080000000",
            "legal_registration_id_scheme": "0088",
            "identifiers": [{"id": "x", "scheme_id": "0088", "scheme_name": "n"}],
        },
        ubl_extensions=['<x:a xmlns:x="urn:example:test">1</x:a>'],
        payment_means={
            "type_code": "30",
            "iban": "HR1210010051863000160",
            "bic": "ZABAHR2X",
            "account_name": "n",
            "payment_id": "HR00 1",
            "mandate_reference": "m",
            "creditor_id": "c",
            "debited_account_id": "d",
        },
        line_items=[
            line(
                description="Opis",
                seller_article_id="S",
                buyer_article_id="B",
                standard_article_id="4006381333931",
                standard_article_id_scheme="0160",
                buyer_accounting_reference="k",
                line_allowances=[
                    {
                        "is_charge": False,
                        "amount": "1",
                        "base_amount": "100",
                        "percentage": "1",
                        "reason": "r",
                        "reason_code": "95",
                        "tax_category": "S",
                        "tax_rate": "25",
                        "hr_category": "HR:PDV25",
                        "exemption_reason": "r",
                        "exemption_reason_code": "c",
                    }
                ],
                classifications=[{"code": "62.20.20", "list_id": "CG", "list_version_id": "2025"}],
                exemption_reason="r",
                exemption_reason_code="c",
            )
        ],
        attachments=[
            {
                "id": "A",
                "description": "d",
                "document_type_code": "916",
                "content_base64": "aGVsbG8=",
                "mime_code": "text/csv",
                "filename": "a.csv",
                "external_uri": "https://example.invalid/a",
            }
        ],
    )
    for allowance in data["allowances_charges"]:
        allowance |= {"reason_code": "ZZZ", "exemption_reason_code": "c"}
    for entry in (*data["tax_lines"], *data["hr_tax_lines"]):
        entry |= {"exemption_reason": "r", "exemption_reason_code": "c"}
    return HRInvoice.model_validate(data)


def _xml(invoice: HRInvoice) -> bytes:
    return HRUBLSerializer().serialize(invoice)


def _other(value: Any) -> Any:
    if isinstance(value, bool):
        return not value
    if isinstance(value, time):
        return time(1, 2, 3)
    if isinstance(value, date):
        return date(2031, 1, 1)
    if isinstance(value, Decimal):
        return value + Decimal("7")
    if isinstance(value, str):
        return "ZZ9"
    return None


def _paths(model: BaseModel, prefix: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    found: list[tuple[Any, ...]] = []
    for name in type(model).model_fields:
        value = getattr(model, name)
        if isinstance(value, BaseModel):
            found += _paths(value, (*prefix, name))
        elif isinstance(value, list) and value and isinstance(value[0], BaseModel):
            found += _paths(value[0], (*prefix, name, 0))
        else:
            found.append((*prefix, name))
    return found


def _set(model: Any, path: tuple[Any, ...]) -> None:
    for step in path[:-1]:
        model = model[step] if isinstance(step, int) else getattr(model, step)
    value = getattr(model, path[-1])
    new = _other(value)
    if new is None:
        extra = '<x:b xmlns:x="urn:example:test"/>' if path[-1] == "ubl_extensions" else "ZZ9"
        new = [*value, extra] if isinstance(value, list) else "ZZ9"
    # Assignment bypasses validation, which is what lets one field change alone.
    object.__setattr__(model, path[-1], new)


BASE = _full()


def _at(model: Any, path: tuple[Any, ...]) -> Any:
    for step in path:
        model = model[step] if isinstance(step, int) else getattr(model, step)
    return model


def test_the_fixture_fills_every_field() -> None:
    empty = [p for p in _paths(BASE) if _at(BASE, p) in (None, [], "")]
    assert not empty


@pytest.mark.parametrize("path", _paths(BASE), ids=lambda p: ".".join(str(step) for step in p))
def test_field_changes_the_xml(path: tuple[Any, ...]) -> None:
    invoice = _full()
    _set(invoice, path)
    name = ".".join(str(step) for step in path)
    if name in NOT_WRITTEN:
        pytest.skip("refused by the builder")
    assert _xml(invoice) != _xml(BASE), name
