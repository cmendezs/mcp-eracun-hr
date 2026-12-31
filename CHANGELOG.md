# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---
## [Unreleased]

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
