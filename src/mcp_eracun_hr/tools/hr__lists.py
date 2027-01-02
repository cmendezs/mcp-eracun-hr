"""OIB check, KPD code check and the Croatian code lists."""

from __future__ import annotations

import re
from datetime import date

from mcp_einvoicing_core.models import TaxIdentifier
from mcp_einvoicing_core.rules_loader import RulesUnavailableError
from pydantic import BaseModel

from mcp_eracun_hr.constants import (
    BUSINESS_PROCESSES,
    CUSTOMER_PROCESS_PREFIX,
    VAT_CATEGORIES,
)
from mcp_eracun_hr.validators import rules

_KPD = re.compile(r"[0-9]{2}\.[0-9]{2}\.[0-9]{2}")


class OibCheck(BaseModel):
    value: str
    valid: bool
    error: str | None = None
    vat_id: str | None = None
    note: str = "Check digit only: the register of OIB numbers is not consulted."


class KpdCheck(BaseModel):
    """``listed`` is null when the code list of the release for the date was not available."""

    code: str
    format_ok: bool
    listed: bool | None = None
    status: str
    rules_version_expected: str
    rules_version_found: str | None = None
    note: str = (
        "The list is read from your compiled rules. It states codes only, no descriptions. "
        "The list is chosen by date (an inference of this package)."
    )


class BusinessProcess(BaseModel):
    code: str
    description: str


class BusinessProcesses(BaseModel):
    processes: list[BusinessProcess]
    customer_defined: str = f"{CUSTOMER_PROCESS_PREFIX}<label>, a process defined by the buyer"


class VatCategory(BaseModel):
    hr_category: str
    en16931_category: str
    hr_tax_category: str
    tax_scheme: str
    rate: int | None
    meaning: str


class VatCategories(BaseModel):
    categories: list[VatCategory]
    note: str = (
        "Rates and labels as stated in the eRacun specification 1.8. en16931_category is for "
        "lines and tax_lines, hr_tax_category and tax_scheme are for hr_tax_lines."
    )


def hr__validate_oib(value: str) -> OibCheck:
    """Check the check digit of a Croatian OIB (11 digits, with or without the HR prefix)."""
    cleaned = value.strip().upper().removeprefix("HR")
    ok, error = TaxIdentifier.validate_hr_oib(cleaned)
    return OibCheck(
        value=cleaned, valid=ok, error=error or None, vat_id=f"HR{cleaned}" if ok else None
    )


def hr__check_kpd_code(code: str, invoice_date: date | None = None) -> KpdCheck:
    """Check a KPD product code (NN.NN.NN) against the list in your compiled rules.

    invoice_date picks the list: the 2027 list from 2027-01-01. Default: today.
    """
    env, version = rules.rule_set_for(invoice_date or date.today())
    format_ok = bool(_KPD.fullmatch(code))
    listed: bool | None = None
    found: str | None = None
    status = "not a KPD code format" if not format_ok else "listed"
    if format_ok:
        try:
            found = rules.release_of(env)
            if found != version:
                status = f"unavailable: the rules in {env} are {found}; this date needs {version}."
            else:
                listed = code in rules.kpd_codes(env)
                status = "listed" if listed else "not listed"
        except (RulesUnavailableError, OSError, UnicodeDecodeError) as exc:
            status = f"unavailable: {exc}"
    return KpdCheck(
        code=code,
        format_ok=format_ok,
        listed=listed,
        status=status,
        rules_version_expected=version,
        rules_version_found=found,
    )


def hr__list_business_processes() -> BusinessProcesses:
    """List the business process types (BT-23, cbc:ProfileID) that CIUS-HR accepts."""
    return BusinessProcesses(
        processes=[BusinessProcess(code=k, description=v) for k, v in BUSINESS_PROCESSES.items()]
    )


def hr__list_vat_categories() -> VatCategories:
    """List the Croatian VAT category labels, their codes, tax schemes and rates."""
    return VatCategories(
        categories=[
            VatCategory(
                hr_category=label,
                en16931_category=en,
                hr_tax_category=hr,
                tax_scheme=scheme,
                rate=rate,
                meaning=meaning,
            )
            for label, en, hr, scheme, rate, meaning in VAT_CATEGORIES
        ]
    )
