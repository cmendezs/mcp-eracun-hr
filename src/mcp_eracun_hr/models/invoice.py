"""Croatian invoice model on the EN 16931 tree, with the national (HR) fields.

``HR-BT-*`` numbers are the national business terms of the Croatian extension.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from mcp_einvoicing_core.en16931 import (
    EN16931AllowanceCharge,
    EN16931ExtendedInvoice,
    EN16931ExtendedLineItem,
    EN16931Party,
)
from mcp_einvoicing_core.input_check import find_unknown_fields
from mcp_einvoicing_core.models import TaxIdentifier
from pydantic import BaseModel, Field, model_validator

from mcp_eracun_hr.constants import CIUS_HR_PROFILE, HR_EXTENSION_NS


class HRParty(EN16931Party):
    """Trading party. ``vat_id`` of a Croatian VAT payer is ``HR`` followed by the OIB."""

    tax_registration_id: str | None = Field(
        None,
        min_length=1,
        description="Tax registration that is not a VAT number (BT-32), e.g. the OIB of a "
        "seller outside the VAT system",
    )
    tax_registration_scheme: str = Field(
        "FRE",
        min_length=1,
        description="Tax scheme written with tax_registration_id; the official examples use FRE",
    )


class HRAllowanceCharge(EN16931AllowanceCharge):
    """Document allowance or charge with the national category label and exemption reason."""

    hr_category: str | None = Field(
        None, description="HR VAT category label (HR-BT-6), e.g. HR:PP or HR:POVNAK"
    )
    exemption_reason: str | None = Field(None, description="Exemption reason text (HR-BT-7)")
    exemption_reason_code: str | None = Field(
        None, description="VATEX exemption reason code (HR-BT-8)"
    )


class HRLineItem(EN16931ExtendedLineItem):
    """Invoice line. The KPD code is a classification with ``list_id`` ``CG``."""

    hr_category: str | None = Field(
        None, description="HR VAT category label of the item (HR-BT-12), e.g. HR:PDV25"
    )
    exemption_reason: str | None = Field(None, description="Exemption reason text (HR-BT-13)")
    exemption_reason_code: str | None = Field(
        None, description="VATEX exemption reason code (HR-BT-14)"
    )


class HRTax(BaseModel):
    """One line of the HR VAT breakdown (HR-BG-2)."""

    category: str = Field(..., description="HR tax category code (HR-BT-18): S, Z, E, AE, K, G, O")
    name: str | None = Field(None, description="HR category label (HR-BT-22), e.g. HR:E")
    rate: Decimal | None = Field(None, ge=0, le=100, description="Rate % (HR-BT-19)")
    taxable_amount: Decimal = Field(..., description="Taxable amount")
    tax_amount: Decimal = Field(..., description="Tax amount (HR-BT-17)")
    exemption_reason_code: str | None = Field(None, description="VATEX code (HR-BT-21)")
    exemption_reason: str | None = Field(None, description="Exemption reason text (HR-BT-20)")
    tax_scheme: str = Field("VAT", description="Tax scheme: VAT, OTH, LOC or CAR")


class HRInvoice(EN16931ExtendedInvoice):
    """CIUS-HR invoice (82, 326, 380, 383, 384, 386, 394) or credit note (381).

    The seller's operator is ``seller_contact``: ``id`` is the operator's OIB (HR-BT-5) and
    ``name`` the operator label (HR-BT-4).
    """

    profile: str = Field(CIUS_HR_PROFILE, description="BT-24, fixed to CIUS-HR with extension")
    seller: HRParty = Field(..., description="Seller (BG-4)")
    buyer: HRParty = Field(..., description="Buyer (BG-7)")
    allowances_charges: list[HRAllowanceCharge] = Field(  # type: ignore[assignment]
        default_factory=list, description="Document allowances and charges"
    )
    line_items: list[HRLineItem] = Field(  # type: ignore[assignment]
        default_factory=list, description="Invoice lines (BG-25)"
    )
    cash_accounting_note: str | None = Field(
        None,
        description="HRObracunPDVPoNaplati (HR-BT-15): set for VAT on cash accounting, e.g. "
        "'Obračun po naplaćenoj naknadi'",
    )
    hr_tax_total: Decimal | None = Field(None, description="HR VAT total (HR-BT-25)")
    hr_tax_lines: list[HRTax] = Field(
        default_factory=list, description="HR VAT breakdown (HR-BG-2), with hr_tax_total"
    )
    hr_tax_exclusive_amount: Decimal | None = Field(
        None, description="HR VAT base (HR-BT-23), with out_of_scope_amount"
    )
    out_of_scope_amount: Decimal | None = Field(
        None, description="Amount outside the VAT base (HR-BT-24)"
    )

    @model_validator(mode="after")
    def _complete_extension(self) -> HRInvoice:
        if (self.hr_tax_total is None) != (not self.hr_tax_lines):
            raise ValueError("hr_tax_total and hr_tax_lines go together.")
        if (self.hr_tax_exclusive_amount is None) != (self.out_of_scope_amount is None):
            raise ValueError("hr_tax_exclusive_amount and out_of_scope_amount go together.")
        return self


def _check_oib(value: str, field: str) -> str | None:
    ok, error = TaxIdentifier.validate_hr_oib(value.strip().upper().removeprefix("HR"))
    return None if ok else f"{field}: {error}"


class HRInvoiceInput(HRInvoice):
    """Input of the build tool: unknown field names and invalid OIBs are refused."""

    @model_validator(mode="before")
    @classmethod
    def _no_unknown_fields(cls, data: Any) -> Any:
        if unknown := find_unknown_fields(HRInvoice, data):
            names = ", ".join(
                f"{f.path} (did you mean {f.suggestion}?)" if f.suggestion else f.path
                for f in unknown
            )
            raise ValueError(f"Unknown fields: {names}.")
        return data

    @model_validator(mode="after")
    def _valid_oibs(self) -> HRInvoiceInput:
        errors = []
        for role, party in (("seller", self.seller), ("buyer", self.buyer)):
            if party.address.country_code == "HR" and party.vat_id:
                errors.append(_check_oib(party.vat_id, f"{role}.vat_id"))
            if party.electronic_address_scheme == "9934" and party.electronic_address:
                # A business unit suffix may follow the OIB.
                errors.append(
                    _check_oib(party.electronic_address.split(":")[0], f"{role}.electronic_address")
                )
        for role, party in (("seller", self.seller), ("buyer", self.buyer)):
            for index, identifier in enumerate(party.identifiers):
                # "9934:OIB", optionally "::HR99:" and a business unit code.
                if identifier.scheme_id is None and identifier.id.startswith("9934:"):
                    where = f"{role}.identifiers.{index}.id"
                    errors.append(_check_oib(identifier.id.split(":")[1], where))
        if self.seller_contact and self.seller_contact.id:
            errors.append(_check_oib(self.seller_contact.id, "seller_contact.id"))
        if found := [e for e in errors if e]:
            raise ValueError(" ".join(found))
        return self

    @model_validator(mode="after")
    def _no_second_hr_extension(self) -> HRInvoiceInput:
        if any(HR_EXTENSION_NS in xml for xml in self.ubl_extensions):
            raise ValueError("Set the HR extension through the hr_* fields, not ubl_extensions.")
        return self


class HRCreditNoteInput(HRInvoiceInput):
    """Input of the credit note tool: the type code is 381."""

    invoice_type_code: str = Field("381", description="BT-3, 381 for a credit note")
