#!/usr/bin/env python3
"""Generate a CycloneDX SBOM for ghidra-adreno.

Produces a minimal SBOM listing the project and its Ghidra SDK dependency.

The project version comes from the release tag: ``GITHUB_REF_NAME`` when run
from the tag-triggered release workflow, otherwise ``git describe --tags``.
The Ghidra version is read from ``$GHIDRA_INSTALL_DIR/Ghidra/application.properties``
when ``GHIDRA_INSTALL_DIR`` is set.

Usage:
    python3 scripts/generate_sbom.py > dist/sbom.json
"""

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
NAME = "ghidra-adreno"


def project_version():
    ref = os.environ.get("GITHUB_REF_NAME", "")
    if os.environ.get("GITHUB_REF_TYPE") == "tag" and ref:
        tag = ref
    else:
        try:
            tag = subprocess.run(
                ["git", "describe", "--tags", "--always"],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            sys.exit("error: cannot determine version (no GITHUB_REF_NAME tag and git describe failed)")
    return tag[1:] if tag.startswith("v") else tag


def ghidra_version():
    install = os.environ.get("GHIDRA_INSTALL_DIR")
    if not install:
        return None
    props = Path(install) / "Ghidra" / "application.properties"
    if not props.is_file():
        return None
    for line in props.read_text().splitlines():
        if line.startswith("application.version="):
            return line.split("=", 1)[1].strip()
    return None


def generate_sbom():
    version = project_version()
    ghidra = {
        "type": "framework",
        "name": "Ghidra",
        "description": "NSA Ghidra Software Reverse Engineering Framework",
        "licenses": [{"license": {"id": "Apache-2.0"}}],
    }
    gver = ghidra_version()
    if gver:
        ghidra["version"] = gver
        ghidra["purl"] = f"pkg:github/NationalSecurityAgency/ghidra@{gver}"
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.4",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": NAME,
                "version": version,
                "description": "Qualcomm Adreno (A3xx-A8xx) Processor Module for Ghidra",
                "licenses": [{"license": {"id": "AGPL-3.0-or-later"}}],
                "purl": f"pkg:github/xpu-forge/{NAME}@{version}",
            }
        },
        "components": [ghidra],
    }


if __name__ == "__main__":
    json.dump(generate_sbom(), sys.stdout, indent=2)
    print()
