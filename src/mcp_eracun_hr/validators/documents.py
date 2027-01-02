"""Validation of a CIUS-HR invoice."""

from __future__ import annotations

from datetime import date

from lxml import etree
from mcp_einvoicing_core.rules_loader import RuleSetRun, run_rule_set
from pydantic import BaseModel

from mcp_eracun_hr import constants as c
from mcp_eracun_hr.validators import rules
from mcp_eracun_hr.validators.breakdown import check_breakdown
from mcp_eracun_hr.validators.xml_input import read_invoice_root, sha256

_CBC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}"


class InvoiceValidation(BaseModel):
    """``valid`` is true only when every check ran and nothing failed.

    The checks are the CIUS-HR rules of the release for the issue date, the EN 16931 rules
    and the UBL schemas, plus this package's comparison of the HR VAT breakdown with the
    lines when the invoice has one. ``valid`` is null when a check did not run or the
    CIUS-HR rules are of another release.
    """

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
        # The first ten characters: an xs:date may end with a time zone.
        issue_date = date.fromisoformat((root.findtext(f"{_CBC}IssueDate") or "").strip()[:10])
    except ValueError:
        issue_date = date.today()
        warnings.append("No readable issue date: today's rule set was used.")
    env, version = rules.rule_set_for(issue_date)

    hr = run_rule_set("cius-hr", lambda: rules.load_cius_hr(env), data)
    cen = run_rule_set("en16931", rules.load_en16931, data)
    ubl = run_rule_set("ubl-2.1-hr-xsd", lambda: rules.load_ubl(is_credit_note), data)

    if hr.engine != "run":
        warnings.append(
            f"The CIUS-HR rules did not run: set {env} to a folder of compiled rules {version}."
        )
    elif hr.version != version:
        # Another release can pass what this one refuses, and the reverse: no verdict.
        reason = f"Rules {hr.version} ran; the rules for this date are {version}."
        hr = hr.model_copy(update={"passed": None, "reason": reason})
        warnings.append(f"{reason} Set {env} to that release.")
    if cen.passed is None:
        warnings.append("The EN 16931 rules did not run.")
    if ubl.passed is None:
        warnings.append(
            f"The UBL schemas did not run: set {c.UBL_DIR_ENV} to the folder of the schemas."
        )

    breakdown = check_breakdown(root)
    checks = [hr, cen, ubl] + ([breakdown] if breakdown else [])
    if any(check.passed is False for check in checks):
        valid: bool | None = False
    elif any(check.passed is None for check in checks):
        valid = None
    else:
        valid = True
    if (root.findtext(f"{_CBC}CustomizationID") or "").strip() != c.CIUS_HR_PROFILE:
        warnings.append(f"CustomizationID is not {c.CIUS_HR_PROFILE}.")

    return InvoiceValidation(
        valid=valid,
        status={True: "valid", False: "invalid", None: "unavailable"}[valid],
        rules_version_expected=version,
        checks=checks,
        xml_sha256=sha256(data),
        warning=" ".join(warnings) or None,
    )
