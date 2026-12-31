"""The unsigned fiscalisation request, checked against the schema without its signature."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_einvoicing_core.exceptions import DocumentGenerationError

from mcp_eracun_hr.models.invoice import HRInvoiceInput
from mcp_eracun_hr.tools.hr__build import hr__generate_invoice
from mcp_eracun_hr.tools.hr__fiscalization import hr__build_fiscalization_request
from tests.conftest import (
    BUYER_OIB,
    SELLER_OIB,
    consumption_tax_payload,
    exempt_payload,
    party,
    payload,
    unpack,
)

XS = "{http://www.w3.org/2001/XMLSchema}"
SENT = datetime(2026, 3, 5, 12, 0, 0, 123456)


@pytest.fixture(scope="module")
def schema(tmp_path_factory: pytest.TempPathFactory) -> etree.XMLSchema:
    """The service schema, with the signature the service requires taken out."""
    folder = unpack("schemas/eFiskalizacijaSchema.zip", tmp_path_factory.mktemp("fiscal"))
    path: Path = next(folder.rglob("eFiskalizacijaSchema.xsd"))
    tree = etree.parse(str(path))
    for element in list(tree.iter(f"{XS}element")):
        if "Signature" in (element.get("ref") or ""):
            element.getparent().remove(element)
    for element in list(tree.iter(f"{XS}import")):
        if "xmldsig" in (element.get("namespace") or ""):
            element.getparent().remove(element)
    return etree.XMLSchema(tree)


def _xml(data: dict[str, Any]) -> str:
    return hr__generate_invoice(HRInvoiceInput.model_validate(data)).xml


def _request_element(xml: str) -> etree._Element:
    return etree.fromstring(xml.encode())[0][0]


@pytest.mark.parametrize("data", [payload(), exempt_payload(), consumption_tax_payload()])
def test_request_matches_the_schema(data: dict[str, Any], schema: etree.XMLSchema) -> None:
    built = hr__build_fiscalization_request([_xml(data)], "I", SENT)
    assert built.signed is False
    assert built.experimental is True
    assert "Signature" not in built.xml
    schema.assertValid(_request_element(built.xml))
    assert "2026-03-05T12:00:00.1234" in built.xml


def test_optional_blocks_match_the_schema(schema: etree.XMLSchema) -> None:
    data = payload(
        preceding_invoice_reference="0-P1-1",
        preceding_invoice_date="2026-02-01",
        delivery_date="2026-03-04",
        contract_reference="U-1",
        copy_indicator=True,
    )
    built = hr__build_fiscalization_request([_xml(data)] * 2, "U", SENT)
    assert built.invoice_count == 2
    schema.assertValid(_request_element(built.xml))


def test_one_request_is_for_one_taxpayer() -> None:
    first = _xml(payload())
    other = _xml(payload(seller=party("Drugi", BUYER_OIB), buyer=party("Kupac", SELLER_OIB)))
    for direction, role in (("I", "seller"), ("U", "buyer")):
        with pytest.raises(DocumentGenerationError, match=role):
            hr__build_fiscalization_request([first, other], direction, SENT)


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"seller_contact": None}, "operator OIB"),
        ({"business_process": None}, "business_process"),
        ({"invoice_date": "2025-12-31"}, "2026-01-01"),
    ],
)
def test_incomplete_invoice_is_refused(changes: dict[str, Any], fragment: str) -> None:
    with pytest.raises(DocumentGenerationError, match=fragment):
        hr__build_fiscalization_request([_xml(payload(**changes))], "I", SENT)


@pytest.mark.parametrize("count", [0, 101])
def test_number_of_invoices_is_limited(count: int) -> None:
    with pytest.raises(DocumentGenerationError, match="1 to 100"):
        hr__build_fiscalization_request([_xml(payload())] * count, "I", SENT)


def test_no_oib_in_the_request_is_a_guess() -> None:
    built = hr__build_fiscalization_request([_xml(payload())], "I", SENT)
    assert set(re.findall(r">(\d{11})<", built.xml)) == {
        "10000000018",
        "20000000025",
        "30000000032",
    }
