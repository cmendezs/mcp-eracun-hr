"""Regression tests for package metadata consistency."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import mcp_eracun_hr

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def test_version_slot_consistency() -> None:
    pyproject = tomllib.loads((_PACKAGE_ROOT / "pyproject.toml").read_text())
    assert mcp_eracun_hr.__version__ == pyproject["project"]["version"]


def test_server_json_version_matches_pyproject() -> None:
    pyproject = tomllib.loads((_PACKAGE_ROOT / "pyproject.toml").read_text())
    server = json.loads((_PACKAGE_ROOT / "server.json").read_text())
    expected = pyproject["project"]["version"]
    assert server["version"] == expected
    assert server["packages"][0]["version"] == expected
    assert len(server["description"]) <= 100
