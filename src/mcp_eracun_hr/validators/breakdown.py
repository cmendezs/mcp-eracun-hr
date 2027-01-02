"""Compare the Croatian VAT breakdown (HRTaxTotal) with the lines of the invoice.

The official rules check the sums of this breakdown, but not its taxable amounts, codes or
schemes against the lines and document allowances and charges. These checks are made by this
package, not by the Tax Administration, and their rule identifiers start with ``PKG-``.
Labels, codes, schemes and rates follow the eRacun specification 1.8. That every line and
charge belongs in the breakdown is an inference from the official examples.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, InvalidOperation

from lxml import etree
from mcp_einvoicing_core.rules_loader import RuleMessage, RuleSetRun

from mcp_eracun_hr.constants import VAT_CATEGORIES
from mcp_eracun_hr.standards.ubl import NS

CHECK_NAME = "hr-vat-breakdown"

_AMOUNT_RULE = "PKG-HR-VAT-01"
_CODE_RULE = "PKG-HR-VAT-02"
_TAX_RULE = "PKG-HR-VAT-03"

_LABELS = {label: (hr, scheme, rate) for label, _, hr, scheme, rate, _ in VAT_CATEGORIES}
_CATEGORIES = {hr for hr, _, _ in _LABELS.values()}
_SCHEMES = {scheme for _, scheme, _ in _LABELS.values()}
# Line categories for which the label follows from the code and the rate alone.
_IMPLIED = {
    (en, None if rate is None else Decimal(rate)): label
    for label, en, hr, _, rate, _ in VAT_CATEGORIES
    if en == hr
}

_Key = tuple[str, Decimal]


def _number(element: etree._Element, path: str) -> Decimal:
    text = (element.findtext(path, namespaces=NS) or "").strip()
    value = Decimal(text or "0")
    if not value.is_finite():
        raise InvalidOperation(text)
    return value


def _word(element: etree._Element, path: str) -> str:
    return (element.findtext(path, namespaces=NS) or "").strip()


def _key(category: etree._Element) -> _Key:
    code = _word(category, "cbc:ID")
    rate = _number(category, "cbc:Percent")
    label = _word(category, "cbc:Name") or _IMPLIED.get((code, rate)) or _IMPLIED.get((code, None))
    return label or code, rate


def _items(root: etree._Element) -> dict[_Key, Decimal]:
    """Taxable amount per label and rate, from lines and document allowances and charges."""
    sums: defaultdict[_Key, Decimal] = defaultdict(Decimal)
    for tag in ("cac:InvoiceLine", "cac:CreditNoteLine"):
        for line in root.findall(tag, NS):
            category = line.find("cac:Item/cac:ClassifiedTaxCategory", NS)
            if category is not None:
                sums[_key(category)] += _number(line, "cbc:LineExtensionAmount")
    for entry in root.findall("cac:AllowanceCharge", NS):
        category = entry.find("cac:TaxCategory", NS)
        if category is not None:
            sign = 1 if _word(entry, "cbc:ChargeIndicator") in ("true", "1") else -1
            sums[_key(category)] += sign * _number(entry, "cbc:Amount")
    return sums


def _problems(root: etree._Element, total: etree._Element) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    stated: defaultdict[_Key, Decimal] = defaultdict(Decimal)
    for subtotal in total.findall("hr:HRTaxSubtotal", NS):
        category = subtotal.find("hr:HRTaxCategory", NS)
        if category is None:
            found.append((_CODE_RULE, "A HRTaxSubtotal has no HRTaxCategory."))
            continue
        code = _word(category, "cbc:ID")
        name = _word(category, "cbc:Name")
        scheme = _word(category, "hr:HRTaxScheme/cbc:ID") or "VAT"
        rate = _number(category, "cbc:Percent")
        taxable = _number(subtotal, "cbc:TaxableAmount")
        tax = _number(subtotal, "cbc:TaxAmount")
        key = _key(category)
        stated[key] += taxable
        shown = name or code
        if code not in _CATEGORIES:
            found.append((_CODE_RULE, f"{shown}: unknown HR tax category {code!r}."))
        if name in _LABELS:
            expected, expected_scheme, expected_rate = _LABELS[name]
            if (code, scheme) != (expected, expected_scheme):
                found.append(
                    (_CODE_RULE, f"{name} takes category {expected}, scheme {expected_scheme}.")
                )
            if expected_rate is not None and rate != expected_rate:
                found.append((_CODE_RULE, f"{name} takes the rate {expected_rate}."))
        elif name.startswith("HR:"):
            found.append((_CODE_RULE, f"Unknown label {name!r}."))
        elif scheme not in _SCHEMES:
            found.append((_CODE_RULE, f"{shown}: unknown tax scheme {scheme!r}."))
        # One unit of tolerance, as in rule BR-CO-17 of EN 16931.
        due = taxable * rate / 100 if code == "S" else Decimal(0)
        if abs(tax - due) > (1 if code == "S" else 0):
            found.append((_TAX_RULE, f"{shown}: tax amount {tax} does not follow from {taxable}."))
    items = _items(root)
    for key in sorted(set(items) | set(stated)):
        if items.get(key, Decimal(0)) != stated.get(key, Decimal(0)):
            found.append(
                (
                    _AMOUNT_RULE,
                    f"{key[0]} at {key[1]}%: the breakdown states {stated.get(key, Decimal(0))}, "
                    f"the lines, allowances and charges give {items.get(key, Decimal(0))}.",
                )
            )
    return found


def check_breakdown(root: etree._Element) -> RuleSetRun | None:
    """Return the result of the breakdown check, or None when there is no HR breakdown."""
    total = root.find(".//hr:HRFISK20Data/hr:HRTaxTotal", NS)
    if total is None:
        return None
    try:
        problems = _problems(root, total)
    except ArithmeticError:
        problems = [(_AMOUNT_RULE, "An amount or rate of the breakdown or lines is not a number.")]
    return RuleSetRun(
        name=CHECK_NAME,
        engine="run",
        passed=not problems,
        errors=[
            RuleMessage(rule_id=rule, location="HRTaxTotal", text=text) for rule, text in problems
        ],
    )
