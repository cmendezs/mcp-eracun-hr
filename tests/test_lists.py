"""OIB, KPD and code list tools."""

from __future__ import annotations

from datetime import date

import pytest

from mcp_eracun_hr.tools.hr__lists import (
    hr__check_kpd_code,
    hr__list_business_processes,
    hr__list_vat_categories,
    hr__validate_oib,
)


def test_oib() -> None:
    assert hr__validate_oib("HR10000000018").valid
    assert hr__validate_oib(" 20000000025 ").vat_id == "HR20000000025"
    assert not hr__validate_oib("12345678901").valid


@pytest.mark.usefixtures("rules")
def test_kpd_code_is_looked_up_in_the_rules_of_the_date() -> None:
    result = hr__check_kpd_code("62.20.20", date(2026, 3, 1))
    assert result.listed is True
    assert result.rules_version_expected == "13032026-2"
    assert hr__check_kpd_code("99.99.99", date(2027, 3, 1)).listed is False
    assert hr__check_kpd_code("622020").format_ok is False


def test_kpd_code_without_rules_is_not_answered() -> None:
    result = hr__check_kpd_code("62.20.20")
    assert result.listed is None
    assert result.status.startswith("unavailable")


def test_code_lists() -> None:
    assert [p.code for p in hr__list_business_processes().processes][0] == "P1"
    assert len(hr__list_vat_categories().categories) == 13
