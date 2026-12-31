"""Validation of a CIUS-HR invoice."""

from __future__ import annotations

from datetime import date

from lxml import etree
from mcp_einvoicing_core.rules_loader import RuleSetRun, run_rule_set
from pydantic import BaseModel

from mcp_eracun_hr.constants import CIUS_HR_PROFILE
from mcp_eracun_hr.validators import rules
from mcp_eracun_hr.validators.xml_input import read_invoice_root, sha256

_CBC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}"


class InvoiceValidation(BaseModel):
    """``valid`` is true only when the CIUS-HR and EN 16931 rules ran and nothing failed."""

    valid: bool | None
    status: str
    rules_version_expected: str
    rules_selection: str = (
        "Rule set chosen by the invoice issue date (an inference of this package): the "
        "December 2026 rules from 2027-01-01, the March 2026 rules before."
    )
    checks: list[RuleSetRun]
    xml_sha256: str
    warning: str | None = None


def validate_invoice(data: bytes) -> InvoiceValidation:
    root = read_invoice_root(data)
    is_credit_note = etree.QName(root).localname == "CreditNote"
    warnings = []
    try:
        issue_date = date.fromisoformat((root.findtext(f"{_CBC}IssueDate") or "").strip())
    except ValueError:
        issue_date = date.today()
        warnings.append("No readable issue date: today's rule set was used.")
    env, version = rules.rule_set_for(issue_date)

    hr = run_rule_set("cius-hr", lambda: rules.load_cius_hr(env), data)
    cen = run_rule_set("en16931", rules.load_en16931, data)
    ubl = run_rule_set("ubl-2.1-hr-xsd", lambda: rules.load_ubl(is_credit_note), data)

    checks = [hr, cen, ubl]
    if any(c.passed is False for c in checks):
        valid: bool | None = False
    elif hr.passed is None or cen.passed is None:
        valid = None
    else:
        valid = True

    if hr.engine != "run":
        warnings.append(
            f"The CIUS-HR rules did not run: set {env} to a folder of compiled rules {version}."
        )
    elif hr.version != version:
        warnings.append(f"Rules {hr.version} ran; the rules for this date are {version}.")
    if (root.findtext(f"{_CBC}CustomizationID") or "").strip() != CIUS_HR_PROFILE:
        warnings.append(f"CustomizationID is not {CIUS_HR_PROFILE}.")

    return InvoiceValidation(
        valid=valid,
        status={True: "valid", False: "invalid", None: "unavailable"}[valid],
        rules_version_expected=version,
        checks=checks,
        xml_sha256=sha256(data),
        warning=" ".join(warnings) or None,
    )
