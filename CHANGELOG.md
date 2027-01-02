# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---
## [Unreleased]

## [0.1.1] - 2027-01-02

### Breaking changes

- A result is `valid` only when every check ran. Without `HR_UBL_XSD_DIR` the status is now
  `unavailable` and `ready_to_send` is false: set the schema folder.
- Compiled CIUS-HR rules of another release than the issue date needs now give `unavailable`,
  whether they pass or fail the invoice. `hr__check_kpd_code` then returns `listed: null`.
- An HR VAT breakdown that does not match the lines and document allowances and charges is now
  `invalid` (`PKG-HR-VAT-01` to `03`, checks of this package).
- `hr__build_fiscalization_request` refuses an invoice with several preceding invoices or
  payment accounts, or with a gross price, instead of leaving them out.
- Requires `mcp-einvoicing-core` 1.46.1 or later.

### Added

- `unread_elements` in the result of `hr__parse_invoice`.
- `rules_version_found` in the result of `hr__check_kpd_code`.

### Fixed

- An issue date with a time zone now selects the rules of that date, not of today.
- The documentation no longer says that the official rules check the HR VAT breakdown in full.

## [0.1.0] - 2026-12-31

### Added

- `hr__generate_invoice` and `hr__generate_credit_note`: CIUS-HR UBL with the `HRFISK20Data`
  extension, for type codes 82, 326, 380, 381, 383, 384, 386 and 394.
- `hr__parse_invoice`, `hr__validate_invoice`, `hr__validate_oib`, `hr__check_kpd_code`,
  `hr__list_business_processes` and `hr__list_vat_categories`.
- Seller and buyer identifiers (BT-29, BT-46), including business units
  (`9934:OIB::HR99:code`), written and read.
- `hr__build_fiscalization_request`: experimental and unsigned.
- CIUS-HR rules from local folders (`HR_CIUS_2026_RULES_DIR`, `HR_CIUS_2027_RULES_DIR`) and
  schemas from `HR_UBL_XSD_DIR`.

### Known limits

- No transmission, signing, fiscalisation or eReporting.
- Party trade names, payment method text, the VAT point date and the delivery address are not
  mapped.
- Not tested against the Tax Administration, an access point or a provider.
