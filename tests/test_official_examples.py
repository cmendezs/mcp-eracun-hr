"""The official eRacun examples, read from specs/.

As supplied they fail the rules: 2025 dates and OIB numbers with wrong check digits. With
those two things changed in memory, they are read and written again by this package.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree
from mcp_einvoicing_core.safe_zip import read_zip

from mcp_eracun_hr.standards.ubl import HRUBLSerializer
from mcp_eracun_hr.tools.hr__parse import parse_invoice
from mcp_eracun_hr.tools.hr__validate import hr__validate_invoice
from tests.conftest import BUYER_OIB, SELLER_OIB, SPECS

ARCHIVE = SPECS / "samples" / "primjeri-eracuna.zip"
EXAMPLES = (
    {
        name: data.decode("utf-8-sig")
        for name, data in read_zip(ARCHIVE).items()
        if name.lower().endswith(".xml")
    }
    if ARCHIVE.is_file()
    else {}
)


# This example has no KPD classification on its lines, so it also fails for that.
KNOWN = {"Racun za leasing PDV PPMV-aktivacija.xml": {"HR-BR-25"}}


def _corrected(xml: str) -> str:
    xml = xml.replace("2025-", "2026-")
    return xml.replace("12345678901", SELLER_OIB).replace("11111111119", BUYER_OIB)


def _c14n(fragment: str) -> bytes:
    return etree.tostring(etree.fromstring(fragment), method="c14n", exclusive=True)


def _errors(xml: str) -> set[str]:
    result = hr__validate_invoice(xml)
    return {m.rule_id for c in result.checks for m in c.errors}


def test_examples_are_present() -> None:
    if not Path(ARCHIVE).is_file():
        pytest.skip("specs/ is not available")
    assert len(EXAMPLES) == 20


def test_business_unit_identifier_of_the_official_example_is_read() -> None:
    name = next((n for n in EXAMPLES if n.endswith("Poslovna jedinica.xml")), None)
    if name is None:
        pytest.skip("specs/ is not available")
    invoice = parse_invoice(_corrected(EXAMPLES[name]).encode()).invoice
    assert [i.id for i in invoice.buyer.identifiers] == [
        f"9934:{BUYER_OIB}::HR99:šifra poslovne jedinice"
    ]


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize("name", sorted(EXAMPLES))
def test_official_example(name: str) -> None:
    original = EXAMPLES[name]
    assert hr__validate_invoice(original).status == "invalid"
    corrected = _corrected(original)
    expected = KNOWN.get(name.rsplit("/", 1)[-1], set())
    assert _errors(corrected) == expected, name
    invoice = parse_invoice(corrected.encode()).invoice
    again = HRUBLSerializer().serialize(invoice)
    assert _errors(again.decode()) == expected, name
    reread = parse_invoice(again).invoice
    # Foreign extensions (the signature placeholder) keep their content, not their prefixes.
    skip = {"ubl_extensions"}
    assert reread.model_dump(exclude=skip) == invoice.model_dump(exclude=skip)
    assert [_c14n(e) for e in reread.ubl_extensions] == [_c14n(e) for e in invoice.ubl_extensions]
