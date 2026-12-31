"""Tools as an MCP client sees them."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys

from fastmcp import Client

from mcp_eracun_hr.server import TOOLS, mcp
from tests.conftest import ROOT, payload


async def test_tools_work_through_a_client(rules: None) -> None:
    async with Client(mcp.mcp) as client:
        tools = {t.name: t for t in await client.list_tools()}
        assert {t.__name__ for t in TOOLS} == set(tools)
        assert all(t.annotations.openWorldHint is False for t in tools.values())
        assert "UNSIGNED" in tools["hr__build_fiscalization_request"].description

        results = await asyncio.gather(
            *(client.call_tool("hr__generate_invoice", {"invoice": payload()}) for _ in range(4))
        )
        assert all(r.structured_content["ready_to_send"] for r in results)
        xml = results[0].structured_content["xml"]
        parsed = await client.call_tool("hr__parse_invoice", {"xml": xml})
        assert parsed.structured_content["invoice"]["invoice_number"] == "1-P1-1"
        request = await client.call_tool(
            "hr__build_fiscalization_request", {"invoices_xml": [xml], "direction": "I"}
        )
        assert request.structured_content["signed"] is False

        refused = await client.call_tool(
            "hr__generate_invoice",
            {"invoice": payload(currancy_code="EUR")},
            raise_on_error=False,
        )
        assert refused.is_error
        assert "currency_code" in refused.content[0].text


def test_server_process_exits_cleanly(rules: None) -> None:
    """Saxon aborts the process at exit when a worker thread created it."""
    script = (
        "import asyncio\n"
        "from fastmcp import Client\n"
        "from mcp_eracun_hr.server import mcp\n"
        "from tests.conftest import payload\n"
        "async def main():\n"
        "    async with Client(mcp.mcp) as client:\n"
        "        await client.call_tool('hr__generate_invoice', {'invoice': payload()})\n"
        "asyncio.run(main())\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        env=os.environ | {"PYTHONPATH": f"{ROOT / 'src'}{os.pathsep}{ROOT}"},
    )
    assert done.returncode == 0, done.stderr[-500:]
