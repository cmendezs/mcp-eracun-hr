# Tool reference: `mcp_eracun_hr`

This file is generated from the MCP server's tool registry by `scripts/gen_tool_reference.py`. Do not edit it by hand; run the script instead.

**Tools:** 9

## `hr__build_fiscalization_request`

EXPERIMENTAL: build an UNSIGNED eInvoice fiscalisation request. It cannot be submitted.

invoices_xml: 1 to 100 UBL invoices or credit notes (CIUS-HR). direction: I for invoices
you issued (same seller in all), U for invoices you received (same buyer in all). sent_at
defaults to now, in Croatian time. The XML needs a signature before the Tax Administration
would accept it, and has not been tested with that service. Nothing is sent. An invoice
with several preceding invoices or payment accounts, or with a gross price, is refused.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoices_xml` | array[string] | yes |  |  |
| `direction` | string | yes |  |  |
| `sent_at` | string | null | no | `None` |  |

## `hr__check_kpd_code`

Check a KPD product code (NN.NN.NN) against the list in your compiled rules.

invoice_date picks the list: the 2027 list from 2027-01-01. Default: today.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `code` | string | yes |  |  |
| `invoice_date` | string | null | no | `None` |  |

## `hr__generate_credit_note`

Build a CIUS-HR UBL CreditNote (type 381) and validate it.

Same fields as hr__generate_invoice. Amounts are positive. Name the invoice being credited
in preceding_invoice_reference and preceding_invoice_date. This tool sends nothing.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `credit_note` | object | yes |  | Input of the credit note tool: the type code is 381. |

## `hr__generate_invoice`

Build a CIUS-HR UBL Invoice (type 82, 326, 380, 383, 384, 386, 394) and validate it.

Fields follow EN 16931 plus the Croatian ones. Required by the Croatian rules: issue_time,
business_process (P1 to P12 or P99:label, see hr__list_business_processes), both
electronic_address values (scheme 9934 is followed by the OIB), seller_contact with the
operator's OIB (id) and name, and a KPD code per line (classifications with list_id CG).
Lines in category E or O need hr_category and an exemption reason (hr__list_vat_categories);
category E also needs hr_tax_total and hr_tax_lines. All totals are inputs, not calculated.
The rules check them; this package also compares hr_tax_lines with the lines and document
allowances and charges. ready_to_send needs both compiled rule sets and the UBL schemas.
Business units go in seller.identifiers or buyer.identifiers as id "9934:OIB::HR99:code"
without scheme_id; other identifiers may carry an ISO 6523 scheme_id; the buyer takes one.
Amounts have at most two decimals. Unknown field names and invalid OIBs are refused. This
tool sends and signs nothing.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoice` | object | yes |  | Input of the build tool: unknown field names and invalid OIBs are refused. |

## `hr__list_business_processes`

List the business process types (BT-23, cbc:ProfileID) that CIUS-HR accepts.

_No parameters._

## `hr__list_vat_categories`

List the Croatian VAT category labels, their codes, tax schemes and rates.

_No parameters._

## `hr__parse_invoice`

Read a UBL Invoice or CreditNote (CIUS-HR) into structured data, on this machine.

The result is derived data; the XML stays the record. Use hr__validate_invoice to check it.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `xml` | string | yes |  |  |

## `hr__validate_invoice`

Validate a UBL Invoice or CreditNote against CIUS-HR, on this machine.

Runs the Croatian rules (from HR_CIUS_2026_RULES_DIR, or HR_CIUS_2027_RULES_DIR for issue
dates from 2027-01-01), the CEN EN 16931 rules, and the UBL 2.1 schema with the HR
extension (from HR_UBL_XSD_DIR). When the invoice has an HR VAT breakdown, this package
also compares it with the lines (check "hr-vat-breakdown", not an official rule). When a
check did not run, or the Croatian rules are of another release than the issue date
needs, status is "unavailable" and valid is never true. Nothing leaves the machine.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `xml` | string | yes |  |  |

## `hr__validate_oib`

Check the check digit of a Croatian OIB (11 digits, with or without the HR prefix).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `value` | string | yes |  |  |
