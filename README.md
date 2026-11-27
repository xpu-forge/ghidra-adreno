<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# ghidra-adreno

A Ghidra processor module for disassembling Qualcomm Adreno GPU shader
binaries (A3xx, A4xx, A5xx, A6xx, A7xx, A8xx).

**Status: cat0..cat7 decode, UNVALIDATED against real shaders.** The
SLEIGH module compiles cleanly across all six variants and has 278
constructors (including per-category fallbacks) covering every
category of the ir3 shader ISA: cat0 control flow, cat1 moves and
conversions, cat2 binary ALU, cat3 ternary ALU, cat4 SFU, cat5
texture/sampler, cat6 memory load/store/atomic, and cat7 barriers and
cache control. `docs/opcodes.csv` lists 217 opcodes. With a local Mesa
checkout, `tests/test_ir3_xml_validation.py` checks every constructor's
opcode bits against Mesa's ir3 isaspec XML and reports no uncovered
mnemonics in cat0..cat7. Decoded output has not yet been compared with
`ir3_disasm` on captured shader binaries. See [PLAN.md](PLAN.md) for
the roadmap.

All six variants currently include the same instruction tables; no
per-generation delta files exist yet.

| Generation | Era / SoC examples                          | Variant ID                | Status   |
|------------|---------------------------------------------|---------------------------|----------|
| A3xx       | Adreno 305/320/330 (Snapdragon S4/600/800)  | `Adreno:LE:32:A3xx`       | shared cat0..cat7 tables; A3xx deltas not modelled |
| A4xx       | Adreno 405/418/420/430 (Snapdragon 6xx/8xx) | `Adreno:LE:32:A4xx`       | shared cat0..cat7 tables; A4xx deltas not modelled |
| A5xx       | Adreno 5xx (Snapdragon 820/835)             | `Adreno:LE:32:A5xx`       | shared cat0..cat7 tables |
| A6xx       | Adreno 6xx (Snapdragon 855/865/8 Gen 1/2)   | `Adreno:LE:32:A6xx`       | **primary target** |
| A7xx       | Adreno 7xx (Snapdragon 8 Gen 3+)            | `Adreno:LE:32:A7xx`       | shared cat0..cat7 tables |
| A8xx       | Adreno 8xx (newest, recent flagships)       | `Adreno:LE:32:A8xx`       | shared cat0..cat7 tables |

## What's here

```
ghidra-adreno/
|- data/languages/             # SLEIGH module
|  |- adreno.ldefs             # variant registry
|  |- adreno.pspec             # processor spec
|  |- adreno.cspec             # compiler spec
|  |- adreno_base.sinc         # shared address spaces, registers, tokens
|  |- adreno_cat0.sinc         # control flow / sync / nop
|  |- adreno_cat1.sinc         # mov / cov
|  |- adreno_cat2.sinc         # binary ALU (incl. cmps / cmpv)
|  |- adreno_cat3.sinc         # ternary ALU
|  |- adreno_cat4.sinc         # SFU
|  |- adreno_cat5.sinc         # texture / sampler
|  |- adreno_cat6.sinc         # memory load / store / atomic
|  |- adreno_cat7.sinc         # barriers / fence / cache
|  |- adreno_misc.sinc         # cross-category shims
|  +- adreno_<gen>.slaspec     # per-variant @include hubs
|- docs/
|  |- ENCODING.md              # bit-layout reference (cat0 detail, cat1..7 shapes)
|  |- opcodes.csv              # machine-readable opcode table
|  |- REFERENCES.md            # sources cited (all Freedreno-derived)
|  |- RISK_ASSESSMENT.md
|  |- STIG_CHECKLIST.md
|  +- SUPPLY_CHAIN.md
|- scripts/
|  |- AnalyzeAdreno.java       # master analysis orchestrator
|  |- DumpUnknown.java         # surface UNKNOWN instructions
|  |- DecompToFile.java        # headless decompile dump
|  |- DecompileTest.java       # quick pipeline validation
|  |- DisassembleAll.java      # force-disassemble at 8-byte boundaries
|  |- DisassembleEntry.java    # entry-point-driven disassembly
|  |- PrintDisassembly.java    # listing dump
|  |- decode_coverage.py       # raw-binary decode coverage
|  |- opcode_frequency.py      # opcode frequency analysis
|  |- validate_sleigh.sh       # one-liner sleigh validator
|  |- ci_test.sh               # CI wrapper
|  |- parse_ir3_xml.py         # Mesa ir3 XML parser (needs MESA_DIR)
|  +- generate_sbom.py
|- src/main/java/adreno/
|  +- AdrenoAnalyzer.java
|- tests/
|  |- conftest.py              # synthetic cat0 corpus fixture
|  |- test_sleigh_compile.py   # sleigh -a runs cleanly (needs GHIDRA_INSTALL_DIR)
|  |- test_decode_coverage.py  # synthetic-word decoder + opcode-table tests
|  +- test_ir3_xml_validation.py # opcode bits vs Mesa ir3 XML (needs MESA_DIR)
|- PLAN.md                     # milestone roadmap
|- DEVELOPMENT.md
+- build.gradle, ghidra.gradle, settings.gradle, extension.properties
```

## Why this is hard

Adreno is a proprietary, Qualcomm-confidential ISA. Unlike NVIDIA SASS
or AMD GCN/RDNA, Qualcomm has never published encoding tables. What we
have is the open-source **Freedreno** Mesa driver, which contains a
working assembler, disassembler, and IR for the Adreno shader core
(called `ir3`). That makes Freedreno the canonical public reference for
any Adreno disassembly work.

Key things to know:

- The shader core (the part this module targets) is conventionally called
  **`a3xx`-`a8xx`** in Freedreno; it is a unified, scalar+vector,
  predicated, VLIW-ish design with category-based opcodes (`cat0..cat6`,
  plus `cat7` on newer parts). All instructions are 64 bits.
- Registers are addressed as **full (32-bit)** `r0..r63` and as **half
  (16-bit) sub-components** `r0.x / r0.y / r0.z / r0.w` -- `ir3`
  exposes both granularities and instructions mix them freely.
- Predicate registers `p0.x..p0.w` gate execution per-lane.
- Encoding details, opcode space, and per-generation deltas (especially
  A6xx -> A7xx and the A7xx -> A8xx transition) all change subtly
  between generations; treat any per-gen `.slaspec` as a candidate for
  divergent instruction tables.

Public information sources we can mine: see [docs/REFERENCES.md](docs/REFERENCES.md).

## Building

Requires Java 21+ and Gradle 8.5+.

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
gradle buildExtension
```

This produces `dist/ghidra_<version>_ghidra-adreno.zip`. Install via
**File -> Install Extensions** in Ghidra.

### Verify SLEIGH compilation

```bash
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
```

Expected output: "6 languages successfully compiled".

### Run the test suite

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_PUBLIC   # sleigh compile tests
export MESA_DIR=/path/to/mesa                      # ir3 XML validation
python3 -m pytest tests/ -v
```

With both variables set and Mesa checked out at commit `6158072e6f2c`, 50 tests
pass: 26 over the decoder and opcode table, 22 that check SLEIGH opcode bits
against Mesa's ir3 XML, and 2 that run `sleigh -a` on the SLEIGH spec. Later
Mesa revisions can differ: Mesa `3fd60168682a` adds an a4xx/a5xx `ldc`
encoding that the cat6 grammar does not model, so the `ldc` check fails
against current Mesa main. Tests whose variable is unset are
skipped; Mesa's XML is not included in this repository (see
[DEVELOPMENT.md](DEVELOPMENT.md)).

## How to contribute a new category / generation

1. Read the relevant Freedreno `ir3` XML
   (`src/freedreno/isa/ir3-cat{N}.xml`).
2. Add real constructors to the right topic file (`adreno_cat{N}.sinc`).
   Per-generation deltas go in `adreno_<gen>.sinc` (currently absent --
   create when needed) and `@include`-d from the matching slaspec.
3. Update `docs/opcodes.csv` and `docs/ENCODING.md`.
4. Re-run `sleigh -a data/languages` to confirm the spec compiles.
5. Add a synthetic test binary or use a real `IR3_SHADER_DEBUG=disasm`
   capture; cross-disassemble against `ir3_disasm` if you have a Mesa
   build.

See [DEVELOPMENT.md](DEVELOPMENT.md) for the canonical iteration loop
and [PLAN.md](PLAN.md) for the prioritized M2..M5 roadmap.

## Related repositories

- [ghidra-cuda](https://github.com/xpu-forge/ghidra-cuda) -- NVIDIA SASS
- [ghidra-amdgpu](https://github.com/xpu-forge/ghidra-amdgpu) -- AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/xpu-forge/ghidra-intelgpu) -- Intel Gen9-Xe2
- [ghidra-applegpu](https://github.com/xpu-forge/ghidra-applegpu) -- Apple AGX
- [ghidra-tpu](https://github.com/xpu-forge/ghidra-tpu) -- Google TPU

## Licence

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.

Free for academic, personal, and open-source use: use it, modify it, and
redistribute it, provided you release your changes under the same licence.
This includes running it as a network service — the AGPL's section 13 applies.

If you cannot or do not wish to comply with the AGPL — for example, to use
this module inside a proprietary product — a separate commercial licence is
available. Contact the copyright holder at cwright7101@gmail.com or via
https://github.com/cwright7101.

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Note that
contributors are asked to grant an additional licensing right so that the
commercial option above can continue to be offered.
