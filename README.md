# mcp-eracun-hr 🇭🇷

<!-- mcp-name: io.github.cmendezs/mcp-eracun-hr -->

[![PyPI version](https://img.shields.io/pypi/v/mcp-eracun-hr.svg)](https://pypi.org/project/mcp-eracun-hr/)
![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)

## Introduction

A Python MCP server for Croatian e-invoicing (**eRačun**). It builds, parses and validates
**CIUS-HR** invoices and credit notes (EN 16931, UBL 2.1) with the Croatian extension, checks
OIB numbers and KPD product codes, and drafts an unsigned fiscalisation request. Everything runs
on your machine. It is built on
[**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core), the shared base
library for e-invoicing MCP servers.

**Status: first release.** It does not send, sign or fiscalise anything. It has not been tested
against the Tax Administration's services, an access point or a provider.

## Installation

```bash
uvx mcp-eracun-hr
```

From a clone, for development:

```bash
git clone https://github.com/cmendezs/mcp-eracun-hr.git
cd mcp-eracun-hr
uv sync --all-extras
```

## Configuration

| Variable | Adds | Folder content |
|---|---|---|
| `HR_CIUS_2026_RULES_DIR` | CIUS-HR rules 13032026-2, used for invoices dated before 2027-01-01 | `HR-CIUS-EXT-EN16931-UBL.xslt` and `release.json` |
| `HR_CIUS_2027_RULES_DIR` | CIUS-HR rules 21122026, used for invoices dated from 2027-01-01 | the same |
| `HR_UBL_XSD_DIR` | Schema check with the Croatian UBL 2.1 extension (needed for a valid result) | `common/` and `maindoc/` |

No invoice is reported valid without all of these: the rules of the release for its date (the
version in `release.json` is compared) and the schemas. The release notes of 21122026 state that
its product code list applies from 2027-01-01; that the issue date decides which release applies
is this package's inference. The EN 16931 rules come with
`mcp-einvoicing-core` and need no configuration.

This package does not ship the Croatian rules or schemas, because their files carry no licence
that allows it. Download the Schematron archives from the Tax Administration, unzip them, and
compile each once:

```bash
uvx --from "mcp-einvoicing-core[xslt2]" mcp-einvoicing-compile-rules HRUBLSchematron_13032026-2/HRUBLSchematron/HR-CIUS-EXT-EN16931-UBL.sch --out /path/to/hr-cius/13032026-2 --version 13032026-2
```

```bash
uvx --from "mcp-einvoicing-core[xslt2]" mcp-einvoicing-compile-rules HRUBLSchematron-21122026/HRUBLSchematron/HR-CIUS-EXT-EN16931-UBL.sch --out /path/to/hr-cius/21122026 --version 21122026
```

Compiling runs the expressions in the source file, so compile only files you trust. The schema
folder is `XsdUbl/` in the UBL 2.1 eRačun schema archive.

## Claude Desktop integration

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "eracun-hr": {
      "command": "uvx",
      "args": [
        "mcp-eracun-hr"
      ],
      "env": {
        "HR_CIUS_2026_RULES_DIR": "/path/to/hr-cius/13032026-2",
        "HR_CIUS_2027_RULES_DIR": "/path/to/hr-cius/21122026",
        "HR_UBL_XSD_DIR": "/path/to/ubl-2.1-eracun/XsdUbl"
      }
    }
  }
}
```

## Cursor integration

Add the same block to either file, then reload Cursor:

- Global: `~/.cursor/mcp.json`
- Project: `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "eracun-hr": {
      "command": "uvx",
      "args": [
        "mcp-eracun-hr"
      ],
      "env": {
        "HR_CIUS_2026_RULES_DIR": "/path/to/hr-cius/13032026-2",
        "HR_CIUS_2027_RULES_DIR": "/path/to/hr-cius/21122026",
        "HR_UBL_XSD_DIR": "/path/to/ubl-2.1-eracun/XsdUbl"
      }
    }
  }
}
```

## Kiro integration

Add to either file. Kiro reloads MCP configuration on save.

- Global: `~/.kiro/settings/mcp.json`
- Workspace: `.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "eracun-hr": {
      "command": "uvx",
      "args": [
        "mcp-eracun-hr"
      ],
      "env": {
        "HR_CIUS_2026_RULES_DIR": "/path/to/hr-cius/13032026-2",
        "HR_CIUS_2027_RULES_DIR": "/path/to/hr-cius/21122026",
        "HR_UBL_XSD_DIR": "/path/to/ubl-2.1-eracun/XsdUbl"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

Security tip: use `"VAR_NAME": "${VAR_NAME}"` interpolation for any value you do not want in
this file. This server needs no secrets.

## Available tools

- `hr__generate_invoice`: builds an invoice (82, 326, 380, 383, 384, 386 or 394) and validates it
- `hr__generate_credit_note`: builds a credit note (381) and validates it
- `hr__parse_invoice`: reads a UBL invoice or credit note into structured data
- `hr__validate_invoice`: CIUS-HR rules, EN 16931 rules, the schema and the HR VAT breakdown
- `hr__validate_oib`: check digit of an OIB
- `hr__check_kpd_code`: looks a KPD code up in the list inside your compiled rules
- `hr__list_business_processes`: business process types (P1 to P12, P99)
- `hr__list_vat_categories`: Croatian VAT category labels and their codes
- `hr__build_fiscalization_request`: **experimental**, an **unsigned** eInvoice fiscalisation
  request that cannot be submitted as it is

Parameters are listed in [`docs/TOOLS.md`](docs/TOOLS.md).

`ready_to_send` is true only when every check ran and passed. When a check cannot run, or the
compiled rules are of another release, the status is `unavailable`, never a pass.

**Business units** go in `identifiers` of the seller or buyer (BT-29, BT-46), for example
`{"id": "9934:10000000018::HR99:12345"}` without `scheme_id`. Other identifiers may carry an
ISO 6523 `scheme_id`, for example `0088` for a GLN.

**Totals are inputs.** Totals and VAT breakdowns are checked, not calculated. The official
Croatian rules check only the sums of the HR VAT breakdown (`hr_tax_lines`). This package also
compares its taxable amounts, codes, tax schemes, rates and tax amounts with the lines and
document allowances and charges. Those results carry `PKG-HR-VAT-` identifiers and are not
official rules; that every line belongs in the breakdown is inferred from the official examples.
Amounts have at most two decimals; an amount with more is refused, because it would be rounded.

**The official example invoices do not pass the rules as published:** their dates are before
2026 and their OIB numbers have wrong check digits.

## Limits

- No transmission (AS4, access point or provider), no signing, no fiscalisation, no eReporting,
  no directory lookup.
- UBL only, no CII.
- Not mapped, so neither written nor read, among others: party trade names (BT-28, BT-45),
  payment method text (BT-82), the VAT point date (BT-7), the delivery address, a second
  preceding invoice or payment account, the gross price (BT-148), and the order reference and
  period of a line. `hr__parse_invoice` names the elements it did not read in
  `unread_elements`. The fiscalisation request refuses an invoice with several preceding
  invoices or payment accounts, or with a gross price; other unread data is left out of it.
- A buyer takes one identifier. An identifier takes no scheme name, and the tax representative
  takes no identifier.
- The fiscalisation request has no signature and was never accepted by the service.

## Architecture

`HRInvoice` and `HRParty` subclass `EN16931ExtendedInvoice` and `EN16931Party` from
`mcp-einvoicing-core`, which also provides the UBL serializer and parser, the rules loader, the
EN 16931 rules, the OIB check and safe XML handling. This package adds the Croatian fields, the
`HRFISK20Data` extension and the fiscalisation request.

## Vendor neutrality

Compliance logic is built and validated locally. No signing keys are involved, and none leave
your infrastructure. Exchange goes through the access point or provider you choose: this
package does not depend on any of them.

## Supported standards

- CIUS-HR with extension (`urn:cen.eu:en16931:2017#compliant#urn:mfin.gov.hr:cius-2025:1.0#conformant#urn:mfin.gov.hr:ext-2025:1.0`)
- Croatian rule releases 13032026-2 and 21122026
- CEN EN 16931 rules 1.3.17, UBL 2.1
- Fiscalisation technical specification 1.17 (request structure only)

Sources and open points are listed in [`specs/README.md`](specs/README.md).

## Tests

```bash
uv run pytest
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Other e-invoicing MCP servers

| Country | Server |
|---------|--------|
| 🌍 Global | [mcp-einvoicing-core](https://github.com/cmendezs/mcp-einvoicing-core) |
| 🇧🇪 Belgium | [mcp-einvoicing-be](https://github.com/cmendezs/mcp-einvoicing-be) |
| 🇧🇷 Brazil | [mcp-nfe-br](https://github.com/cmendezs/mcp-nfe-br) |
| 🇭🇷 Croatia | [mcp-eracun-hr](https://github.com/cmendezs/mcp-eracun-hr) |
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇴🇲 Oman | [mcp-fawtara-om](https://github.com/cmendezs/mcp-fawtara-om) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇷🇴 Romania | [mcp-efactura-ro](https://github.com/cmendezs/mcp-efactura-ro) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇸🇰 Slovakia | [mcp-elektronicka-faktura-sk](https://github.com/cmendezs/mcp-elektronicka-faktura-sk) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## License

This project is licensed under the **Apache 2.0** license: see [LICENSE](LICENSE) for details.
For the full version history, see [CHANGELOG.md](CHANGELOG.md).
