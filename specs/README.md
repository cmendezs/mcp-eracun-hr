# mcp-eracun-hr: specification assets

Normative source material for Croatian eRačun. All files were supplied by the maintainer.
This folder is not part of the wheel or of the source distribution.

**Licences.** The Croatian rules, schemas, examples and technical documents carry no licence
statement that was found. They are public authority publications whose reuse terms have not been
verified. The OASIS UBL schemas inside `schemas/ubl-2.1-eracun.zip` carry their own copyright
notices.

## Directory layout

- `rules/`: CIUS-HR Schematron, releases 13032026-2 and 21122026
- `schemas/`: UBL 2.1 with the Croatian extension, fiscalisation, eReporting and directory schemas
- `samples/`: official example invoices and messages
- `technical/`: technical specifications, business processes and test procedures
- `law/`: the Fiscalization Act and the eRačun ordinance

## Sources and versions

The authority URL is the publisher's site. It was not fetched to build this table.

| Standard | Version | Authority URL | Retrieved |
|---|---|---|---|
| CIUS-HR Schematron (`rules/`) | 13032026-2 and 21122026 | https://porezna-uprava.gov.hr | 2026-12-31 |
| eRačun UBL 2.1 schemas (`schemas/ubl-2.1-eracun.zip`) | 2.1 | https://porezna-uprava.gov.hr | 2026-12-31 |
| Basic use of eRačun with extensions (`technical/`) | 1.8 | https://porezna-uprava.gov.hr | 2026-12-31 |
| Fiscalisation and eReporting specification (`technical/`) | 1.17 | https://porezna-uprava.gov.hr | 2026-12-31 |
| AS4, AMS, MPS and directory specifications (`technical/`) | n/a | https://porezna-uprava.gov.hr | 2026-12-31 |
| Fiscalization Act (`law/`) | NN 89/25 | https://narodne-novine.nn.hr | 2026-12-31 |
| eRačun ordinance (`law/`) | NN 11/26 | https://narodne-novine.nn.hr | 2026-12-31 |

Left out: the manuals and terms of the free MIKROeRAČUN application, the fiscalisation
application and VAT form manuals, declaration forms, a web page print of the Act, a screenshot
of the product classification site, and the 2013 original text of the VAT Act (superseded
rates).

## Observations on the supplied files

- The example invoices are dated 2025 and use OIB numbers with wrong check digits, so they fail
  the rules as published. One (leasing with PPMV) also has no KPD code.
- The two rule releases differ in rule `HR-BR-41` and in the KPD code list.
- The example fiscalisation messages do not validate against the fiscalisation schema.
- The fiscalisation schema requires a signature; the XML signature schema it imports is not in
  the archive.

## Pending specs

| Document | Status | Notes |
|---|---|---|
| Effective date of each rule release | `[NEED:]` | selection by issue date is inferred |
| KPD 2025 list with descriptions | `[NEED:]` | only codes are in the rules |
| Consolidated VAT Act | `[NEED:]` | needed before this package checks rates against dates |
| Signature profile and one accepted signed request | `[NEED:]` | before the request can be signed |
| eReporting service address and test certificates | `[NEED:]` | |
| Provider or access point API | `[NEED:]` | before transmission |
| Rule for invoices in other currencies than EUR (BT-111) | `[NEED:]` | |
