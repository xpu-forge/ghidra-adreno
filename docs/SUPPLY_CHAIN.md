# Supply Chain Security

## Dependencies

| Component | Version | Source | How CI obtains it |
|-----------|---------|--------|-------------------|
| Ghidra SDK | 12.0.4 | NSA GitHub releases | Downloaded by URL pinned to the release build; not checksum-verified |
| Java | 21 | Eclipse Temurin | `actions/setup-java` |
| Gradle | 8.5+ | gradle.org | Pre-installed on the GitHub runner image |

## Reference data (development-time only)

The opcode cross-check in `tests/test_ir3_xml_validation.py` reads Mesa's
public, MIT-licensed ir3 isaspec XML (`src/freedreno/isa/*.xml`) from a
local Mesa checkout named by the `MESA_DIR` environment variable. Those
files are not included in this repository or in build artifacts; without
`MESA_DIR` the test is skipped. See DEVELOPMENT.md.

## Build Process

1. Source code is hosted on GitHub.
2. CI builds use GitHub Actions. Every action is pinned by commit SHA, with
   its release tag in a comment (e.g.
   `aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25  # v0.36.0`).
3. The release workflow compiles every SLEIGH language, fails if any
   language in `adreno.ldefs` lacks its `.sla`, builds the extension, and
   attaches the zip, a CycloneDX SBOM (`sbom.json`, from
   `scripts/generate_sbom.py`) and `SHA256SUMS` to the GitHub release.
   Release artifacts are not signed or attested.
4. No external Maven/Gradle dependencies beyond the Ghidra framework.

## Verification

To verify a release:

```bash
# Download the release ZIP, sbom.json and SHA256SUMS
sha256sum -c SHA256SUMS

# Verify SBOM
cat sbom.json | python3 -m json.tool
```

## Reproducibility

To build from source:

```bash
git clone https://github.com/xpu-forge/ghidra-adreno.git
cd ghidra-adreno
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
gradle buildExtension
sha256sum dist/*.zip
```
