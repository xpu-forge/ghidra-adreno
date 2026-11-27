# Risk Assessment

## Overview

ghidra-adreno is a Ghidra processor module that adds Qualcomm Adreno GPU
(A3xx-A8xx) shader-binary disassembly and decompilation support. It
processes untrusted binary input (GPU shader words) within Ghidra's
sandboxed JVM environment.

## Risk Categories

### Input Processing (Low Risk)
- **Shader binary parsing**: The module ships no loader; shader words are
  loaded with Ghidra's raw-binary loader and decoded at 8-byte instruction
  granularity. All reads are bounds-checked by
  Ghidra's memory model. Malformed input produces UNKNOWN instructions,
  not crashes.
- **Instruction decoding**: SLEIGH-based decoding is sandboxed within
  Ghidra's framework. Unknown opcodes produce "UNKNOWN" placeholders;
  category-level fallbacks ensure the disassembler keeps advancing.

### Supply Chain (Low Risk)
- **No external dependencies**: Build depends only on Ghidra SDK.
- **No network access**: The module operates entirely offline. Mesa's XML
  encoding tables are read only by an optional development-time test, from
  a local checkout; they are not shipped.
- **Pinned toolchain**: CI builds from source against a pinned Ghidra
  version.
- **SBOM provided**: CycloneDX SBOM and SHA256SUMS in release artifacts.

### Information Disclosure (Low Risk)
- **No telemetry or data collection**: The module does not phone home.
- **Local processing only**: All analysis runs on the local machine.
- **No credential handling**: The module does not manage any secrets.

### IP / Confidentiality (Important)
- The Adreno ISA is **proprietary**. This module exclusively uses
  publicly available information from the Freedreno (Mesa) open-source
  project. **No Qualcomm-confidential material is consulted or
  incorporated.** Contributors must not add encoding facts that come
  from leaked or NDA-covered documentation. See `docs/REFERENCES.md`.

## Mitigations

1. All instruction-word reads go through Ghidra's memory model; the
   module does no manual buffer arithmetic.
2. The SLEIGH spec compiles cleanly with zero errors on every CI run.
3. Unknown opcodes are surfaced rather than skipped, so analysts can
   spot coverage gaps.
4. Ghidra's JVM sandbox provides memory safety guarantees.
5. CI fails the build if `sleigh -a data/languages` produces any errors.
