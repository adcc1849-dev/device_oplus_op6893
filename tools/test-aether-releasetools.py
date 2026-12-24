#!/usr/bin/env python3
"""Verify AETHER OTA generation fails closed before unverified partition writes."""
import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "releasetools.py"
tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}

assert "OTA_InstallEnd" in functions
ota = functions["OTA_InstallEnd"]
assert any(
    isinstance(node, ast.Raise)
    and isinstance(node.exc, ast.Call)
    and isinstance(node.exc.func, ast.Name)
    and node.exc.func.id == "RuntimeError"
    for node in ast.walk(ota)
), "OTA_InstallEnd must fail closed until partition/AVB evidence is verified"

for node in ast.walk(tree):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        assert node.func.attr != "AppendExtra" or not (
            isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
            and "package_extract_file" in node.args[0].value
        ), "unconditional partition image write found in releasetools"

print("AETHER OTA fail-closed regression test passed.")
