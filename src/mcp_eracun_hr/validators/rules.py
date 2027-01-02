"""The rule sets this package runs.

The Croatian rules and schemas carry no licence, so the package ships none. The operator
compiles the rules into a folder per rules version and names it in an environment variable.
The CEN EN 16931 rules come with mcp-einvoicing-core.
"""

from __future__ import annotations

import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from mcp_einvoicing_core.rules_loader import (
    RulesUnavailableError,
    load_rules,
    read_rules_version,
    rules_file,
    rules_folder,
)
from mcp_einvoicing_core.schematron import BaseStructuredValidator, XSDValidator
from mcp_einvoicing_core.schematron_artifacts import en16931_base_schematron_validator

from mcp_eracun_hr import constants as c

_KPD_LIST = re.compile(r"' ((?:\d\d\.\d\d\.\d\d ){100,})'")


def rule_set_for(issue_date: date) -> tuple[str, str]:
    """Return (folder variable, expected version) of the rules for an invoice issue date."""
    if issue_date >= c.RULES_2027_FROM:
        return c.RULES_2027_DIR_ENV, c.RULES_2027_VERSION
    return c.RULES_2026_DIR_ENV, c.RULES_2026_VERSION


def load_cius_hr(env: str) -> tuple[BaseStructuredValidator, str | None]:
    return load_rules(env, c.RULES_STYLESHEET)


def load_en16931() -> tuple[BaseStructuredValidator, str | None]:
    return en16931_base_schematron_validator(), c.EN16931_RULES_VERSION


@lru_cache(maxsize=2)
def _xsd(path: Path) -> BaseStructuredValidator:
    return XSDValidator(path)


def load_ubl(is_credit_note: bool) -> tuple[BaseStructuredValidator, str | None]:
    name = f"maindoc/UBL-{'CreditNote' if is_credit_note else 'Invoice'}-2.1.xsd"
    return _xsd(rules_file(rules_folder(c.UBL_DIR_ENV), name, c.UBL_DIR_ENV)), "2.1"


@lru_cache(maxsize=4)
def _codes(path: Path, mtime_ns: int) -> frozenset[str]:
    match = _KPD_LIST.search(path.read_text(encoding="utf-8"))
    if not match:
        raise RulesUnavailableError("The compiled rules hold no KPD code list.")
    return frozenset(match.group(1).split())


def release_of(env: str) -> str | None:
    """The release of the compiled rules in the folder that *env* names.

    Raises:
        RulesUnavailableError: The folder or its version is missing.
    """
    return read_rules_version(rules_folder(env), env)


def kpd_codes(env: str) -> frozenset[str]:
    """Read the KPD code list out of the operator's compiled rules.

    Raises:
        RulesUnavailableError: The rules or the list are missing.
    """
    path = rules_file(rules_folder(env), c.RULES_STYLESHEET, env)
    return _codes(path, path.stat().st_mtime_ns)
