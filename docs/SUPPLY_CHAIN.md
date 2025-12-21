# Supply Chain Security

## Dependencies

| Component | Version | Source | Verification |
|-----------|---------|--------|-------------|
| Ghidra SDK | 12.0.4 | NSA GitHub releases | SHA256 checksum |
| Java | 21+ | Eclipse Temurin | GPG signed |
| Gradle | 8.5+ | gradle.org | SHA256 checksum |

## Reference data (development-time only)

Adreno encoding tables are sourced from public, open-source Mesa files:

- `src/freedreno/isa/*.xml` (MIT-licensed in Mesa).

These XML files are consulted at development time to derive bit positions
for the SLEIGH constructors. They are **not** redistributed in this repo
or in build artifacts.

## Build Process

1. Source code is hosted on GitHub with branch protection.
2. CI builds use GitHub Actions with pinned action versions.
3. Release artifacts include SHA256SUMS and CycloneDX SBOM.
4. No external Maven/Gradle dependencies beyond the Ghidra framework.

## Verification

To verify a release:

```bash
# Download release ZIP and SHA256SUMS
sha256sum -c SHA256SUMS

# Verify SBOM
cat sbom.json | python3 -m json.tool
```

## Reproducibility

Builds can be reproduced from source:

```bash
git clone https://github.com/cwright7101/ghidra-adreno.git
cd ghidra-adreno
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
gradle buildExtension
sha256sum dist/*.zip
```
