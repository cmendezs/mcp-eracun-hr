"""Values taken from the Croatian eRacun specification, its Schematron and the fiscal schema."""

from datetime import date

# HR-BR-5: the only accepted specification identifier (BT-24).
CIUS_HR_PROFILE = (
    "urn:cen.eu:en16931:2017#compliant#urn:mfin.gov.hr:cius-2025:1.0"
    "#conformant#urn:mfin.gov.hr:ext-2025:1.0"
)
HR_EXTENSION_NS = "urn:mfin.gov.hr:schema:xsd:HRExtensionAggregateComponents-1"
FISCAL_NS = "http://www.porezna-uprava.gov.hr/fin/2024/types/eFiskalizacija"

INVOICE_TYPE_CODES = ("82", "326", "380", "383", "384", "386", "394")
CREDIT_NOTE_TYPE_CODE = "381"

# The December 2026 rules (new product classification list) apply from this date.
# Choosing the rule set by the invoice issue date is an inference of this package.
RULES_2027_FROM = date(2027, 1, 1)
RULES_2026_VERSION = "13032026-2"
RULES_2027_VERSION = "21122026"
RULES_2026_DIR_ENV = "HR_CIUS_2026_RULES_DIR"
RULES_2027_DIR_ENV = "HR_CIUS_2027_RULES_DIR"
RULES_STYLESHEET = "HR-CIUS-EXT-EN16931-UBL.xslt"
UBL_DIR_ENV = "HR_UBL_XSD_DIR"
# Version of the CEN EN 16931 rules bundled in mcp-einvoicing-core.
EN16931_RULES_VERSION = "1.3.17"

# Process types (BT-23), specification table "Tipovi poslovnog procesa".
BUSINESS_PROCESSES = {
    "P1": "Invoicing supplies of goods and services against purchase orders, under a contract",
    "P2": "Periodic invoicing of supplies of goods and services under a contract",
    "P3": "Invoicing a supply against a stand-alone purchase order",
    "P4": "Advance payment",
    "P5": "Payment on the spot",
    "P6": "Payment before supply, against a purchase order",
    "P7": "Invoicing with references to a despatch note",
    "P8": "Invoicing with references to a despatch note and a receipt",
    "P9": "Credit notes or negative invoices, including return of empty packaging",
    "P10": "Corrective invoicing (reversal or correction of an invoice)",
    "P11": "Partial and final invoicing",
    "P12": "Self-billing",
}
CUSTOMER_PROCESS_PREFIX = "P99:"

# VAT categories: (HR label, BT-118, HR-BT-18, tax scheme, rate or None, meaning)
VAT_CATEGORIES: tuple[tuple[str, str, str, str, int | None, str], ...] = (
    ("HR:PDV25", "S", "S", "VAT", 25, "Standard rate 25%"),
    ("HR:PDV13", "S", "S", "VAT", 13, "Reduced rate 13%"),
    ("HR:PDV5", "S", "S", "VAT", 5, "Reduced rate 5%"),
    ("HR:Z", "Z", "Z", "VAT", 0, "Zero rate"),
    ("HR:K", "K", "K", "VAT", 0, "Exempt, intra-EU supply"),
    ("HR:G", "G", "G", "VAT", 0, "Exempt, export"),
    ("HR:AE", "AE", "AE", "VAT", 0, "Reverse charge"),
    ("HR:E", "E", "E", "VAT", 0, "Exempt, state the reason"),
    ("HR:POVNAK", "E", "O", "OTH", 0, "Deposit for single-use packaging, outside the VAT base"),
    ("HR:PP", "E", "O", "LOC", 0, "Consumption tax in catering, outside the VAT base"),
    ("HR:PPMV", "E", "O", "CAR", 0, "Special tax on motor vehicles, outside the VAT base"),
    ("HR:O", "O", "O", "VAT", None, "Not subject to VAT (the whole invoice)"),
    ("HR:N", "E", "O", "VAT", 0, "Item not subject to VAT"),
)
