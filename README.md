<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# ghidra-adreno

A Ghidra processor module for disassembling Qualcomm Adreno GPU shader
binaries (A3xx, A4xx, A5xx, A6xx, A7xx, A8xx).

**Status: M1 complete.** Phase 2 (template upgrade + cat0 control-flow
decoding on A6xx) has landed. The SLEIGH module compiles cleanly
across all six variants; cat0 instructions (`nop`, `end`, `ret`, `br`,
`bany`, `ball`, `brao`, `braa`, `brac`, `brax`, `jump`, `call`, `kill`,
`emit`, `cut`, `chmask`, `chsh`, `flow_rev`, `bkt`, `getone`, `getlast`,
`shps`, `shpe`, `predt`, `predf`, `prede`) decode with real bit-level
encodings transcribed from Freedreno's `ir3-cat0.xml`. cat1..cat7 are
still placeholders; see [PLAN.md](PLAN.md) for the M2-M5 roadmap.

| Generation | Era / SoC examples                          | Variant ID                | Status   |
|------------|---------------------------------------------|---------------------------|----------|
| A3xx       | Adreno 305/320/330 (Snapdragon S4/600/800)  | `Adreno:LE:32:A3xx`       | cat0 only |
| A4xx       | Adreno 405/418/420/430 (Snapdragon 6xx/8xx) | `Adreno:LE:32:A4xx`       | cat0 only |
| A5xx       | Adreno 5xx (Snapdragon 820/835)             | `Adreno:LE:32:A5xx`       | cat0 only |
| A6xx       | Adreno 6xx (Snapdragon 855/865/8 Gen 1/2)   | `Adreno:LE:32:A6xx`       | **M1 home** |
| A7xx       | Adreno 7xx (Snapdragon 8 Gen 3+)            | `Adreno:LE:32:A7xx`       | cat0 only |
| A8xx       | Adreno 8xx (newest, recent flagships)       | `Adreno:LE:32:A8xx`       | cat0 only |

## What's here

```
ghidra-adreno/
|- data/languages/             # SLEIGH module
|  |- adreno.ldefs             # variant registry
|  |- adreno.pspec             # processor spec
|  |- adreno.cspec             # compiler spec
|  |- adreno_base.sinc         # shared address spaces, registers, tokens
|  |- adreno_cat0.sinc         # M1: control flow / sync / nop
|  |- adreno_cat1.sinc         # mov / cov (placeholder)
|  |- adreno_cat2.sinc         # binary ALU (placeholder)
|  |- adreno_cat3.sinc         # ternary ALU (placeholder)
|  |- adreno_cat4.sinc         # cmp / sel / SFU (placeholder)
|  |- adreno_cat5.sinc         # texture (placeholder)
|  |- adreno_cat6.sinc         # memory (placeholder)
|  |- adreno_cat7.sinc         # barriers / fence (placeholder)
|  |- adreno_misc.sinc         # cross-category shims
|  +- adreno_<gen>.slaspec     # per-variant @include hubs
|- docs/
|  |- ENCODING.md              # bit-layout reference (cat0 + scaffold)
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
|  +- generate_sbom.py
|- src/main/java/adreno/
|  |- AdrenoAnalyzer.java
|  +- AdrenoLoader.java
|- tests/
|  |- conftest.py              # synthetic cat0 corpus fixture
|  |- test_sleigh_compile.py   # sleigh -a runs cleanly
|  +- test_decode_coverage.py  # 15 unit tests over the decoder
|- PLAN.md                     # M1..M5 milestone roadmap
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
python3 -m pytest tests/ -v
```

17 tests pass: 15 over the decoder + opcode table, plus 2 that invoke
`sleigh -a` on the actual SLEIGH spec.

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
