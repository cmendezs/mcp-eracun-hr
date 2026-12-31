"""Safe reading of untrusted XML."""

from __future__ import annotations

import hashlib

from lxml import etree
from mcp_einvoicing_core.exceptions import ValidationError
from mcp_einvoicing_core.xml_utils import MAX_XML_BYTES, safe_fromstring

INVOICE_ROOTS = {
    "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice",
    "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote",
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_invoice_root(data: bytes) -> etree._Element:
    """Parse a UBL Invoice or CreditNote. Rejects anything else and any document type declaration.

    The root check matters: Schematron rules raise nothing on a document they do not match.
    """
    if len(data) > MAX_XML_BYTES:
        raise ValidationError("The XML is over the size limit.")
    try:
        root = safe_fromstring(data)
    except (etree.XMLSyntaxError, ValueError) as exc:
        raise ValidationError(f"Not readable XML: {exc}") from exc
    if root.getroottree().docinfo.internalDTD is not None:
        raise ValidationError("The XML has a document type declaration, which is not accepted.")
    if root.tag not in INVOICE_ROOTS:
        raise ValidationError("The root element is not a UBL Invoice or CreditNote.")
    return root
