"""Shared fixtures. All names and numbers are invented test data.

The official examples fail the rules as supplied (2025 dates, invalid OIBs), so the package
keeps its own.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from mcp_einvoicing_core.rules_compiler import compile_schematron
from mcp_einvoicing_core.safe_zip import read_zip

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "specs"
SCH = "HRUBLSchematron/HR-CIUS-EXT-EN16931-UBL.sch"

SELLER_OIB = "10000000018"
BUYER_OIB = "20000000025"
OPERATOR_OIB = "30000000032"


def unpack(name: str, target: Path) -> Path:
    """Extract a specs/ archive. specs/ is in the repository, not in the sdist."""
    archive = SPECS / name
    if not archive.is_file():
        pytest.skip("specs/ is not available")
    for member, data in read_zip(archive).items():
        path = target / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return target


def _compile(tmp: Path, archive: str, folder: str, version: str) -> Path:
    source = unpack(f"rules/{archive}", tmp / f"src-{version}")
    out = tmp / version
    compile_schematron(source / folder / SCH, out, version=version)
    return out


@pytest.fixture(scope="session")
def rules_dirs(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    tmp = tmp_path_factory.mktemp("rules")
    return (
        _compile(tmp, "HRUBLSchematron_13032026-2.zip", "HRUBLSchematron_13032026-2", "13032026-2"),
        _compile(tmp, "HRUBLSchematron-21122026.zip", "HRUBLSchematron-21122026", "21122026"),
    )


@pytest.fixture(scope="session")
def xsd_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    target = unpack("schemas/ubl-2.1-eracun.zip", tmp_path_factory.mktemp("xsd"))
    return next(target.rglob("maindoc")).parent


@pytest.fixture(autouse=True)
def _environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each test without rule folders, whatever the shell sets."""
    for name in ("HR_CIUS_2026_RULES_DIR", "HR_CIUS_2027_RULES_DIR", "HR_UBL_XSD_DIR"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def rules(monkeypatch: pytest.MonkeyPatch, rules_dirs: tuple[Path, Path], xsd_dir: Path) -> None:
    monkeypatch.setenv("HR_CIUS_2026_RULES_DIR", str(rules_dirs[0]))
    monkeypatch.setenv("HR_CIUS_2027_RULES_DIR", str(rules_dirs[1]))
    monkeypatch.setenv("HR_UBL_XSD_DIR", str(xsd_dir))


ADDRESS = {
    "line_one": "Ulica 1",
    "city": "Zagreb",
    "postcode": "10000",
    "country_code": "HR",
}


def party(name: str, oib: str) -> dict[str, Any]:
    return {
        "name": name,
        "address": ADDRESS,
        "vat_id": f"HR{oib}",
        "electronic_address": oib,
        "electronic_address_scheme": "9934",
    }


def line(line_id: str = "1", **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "line_id": line_id,
        "name": "Usluga",
        "quantity": "1",
        "unit_code": "H87",
        "unit_price": "100",
        "line_net_amount": "100",
        "tax_category": "S",
        "tax_rate": "25",
        "hr_category": "HR:PDV25",
        "classifications": [{"code": "62.20.20", "list_id": "CG"}],
    }
    return data | changes


def payload(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "business_process": "P1",
        "invoice_number": "1-P1-1",
        "invoice_date": "2026-03-05",
        "issue_time": "12:00:00",
        "due_date": "2026-03-19",
        "seller": party("Prodavatelj d.o.o.", SELLER_OIB),
        "buyer": party("Kupac d.o.o.", BUYER_OIB),
        "seller_contact": {"id": OPERATOR_OIB, "name": "Operater1"},
        "sum_of_line_net_amounts": "100",
        "tax_exclusive_amount": "100",
        "tax_total": "25",
        "tax_inclusive_amount": "125",
        "amount_due": "125",
        "tax_lines": [{"category": "S", "rate": "25", "taxable_amount": "100", "tax_amount": "25"}],
        "payment_means": {"type_code": "30", "iban": "HR1210010051863000160"},
        "line_items": [line()],
    }
    return data | changes


def _hr_line(
    category: str, name: str, taxable: str, tax: str = "0", rate: str = "0", **extra: Any
) -> dict[str, Any]:
    return {
        "category": category,
        "name": name,
        "rate": rate,
        "taxable_amount": taxable,
        "tax_amount": tax,
    } | extra


def exempt_payload(**changes: Any) -> dict[str, Any]:
    """An exempt supply (category E), which needs the HR VAT breakdown."""
    reason = "Oslobođeno PDV-a"
    data = payload(
        line_items=[
            line(tax_category="E", tax_rate="0", hr_category="HR:E", exemption_reason=reason)
        ],
        tax_lines=[
            {
                "category": "E",
                "rate": "0",
                "taxable_amount": "100",
                "tax_amount": "0",
                "exemption_reason": reason,
            }
        ],
        tax_total="0",
        tax_inclusive_amount="100",
        amount_due="100",
        hr_tax_total="0",
        hr_tax_lines=[_hr_line("E", "HR:E", "100", exemption_reason=reason)],
        hr_tax_exclusive_amount="100",
        out_of_scope_amount="0",
    )
    return data | changes


def consumption_tax_payload(**changes: Any) -> dict[str, Any]:
    """A catering consumption tax (HR:PP), a charge outside the VAT base."""
    data = payload(
        allowances_charges=[
            {
                "is_charge": True,
                "amount": "3",
                "base_amount": "100",
                "percentage": "3",
                "reason": "#HR:PP#Porez na potrošnju",
                "tax_category": "E",
                "tax_rate": "0",
                "hr_category": "HR:PP",
                "exemption_reason": "Porez na potrošnju",
            }
        ],
        charges_total="3",
        tax_exclusive_amount="103",
        tax_inclusive_amount="128",
        amount_due="128",
        tax_lines=[
            {"category": "S", "rate": "25", "taxable_amount": "100", "tax_amount": "25"},
            {
                "category": "E",
                "rate": "0",
                "taxable_amount": "3",
                "tax_amount": "0",
                "exemption_reason": "#HR:PP#Porez na potrošnju",
            },
        ],
        hr_tax_total="25",
        hr_tax_lines=[
            _hr_line("S", "HR:PDV25", "100", "25", "25"),
            _hr_line("O", "HR:PP", "3", tax_scheme="LOC"),
        ],
        hr_tax_exclusive_amount="100",
        out_of_scope_amount="3",
    )
    return data | changes
