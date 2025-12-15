# ghidra-adreno

A Ghidra processor module for disassembling Qualcomm Adreno GPU shader
binaries (A3xx, A4xx, A5xx, A6xx, A7xx, A8xx).

**Status: scaffold.** The Adreno ISA is proprietary across every shipping
generation. This repository sets up the language module structure
(`.ldefs` / `.pspec` / `.cspec` / per-generation `.slaspec` skeletons) and
build pipeline so instruction tables can be filled in incrementally as
encodings are recovered. It does not yet produce useful disassembly.

| Generation | Era / SoC examples                          | Variant ID                | Status   |
|------------|---------------------------------------------|---------------------------|----------|
| A3xx       | Adreno 305/320/330 (Snapdragon S4/600/800)  | `Adreno:LE:32:A3xx`       | Skeleton |
| A4xx       | Adreno 405/418/420/430 (Snapdragon 6xx/8xx) | `Adreno:LE:32:A4xx`       | Skeleton |
| A5xx       | Adreno 5xx (Snapdragon 820/835)             | `Adreno:LE:32:A5xx`       | Skeleton |
| A6xx       | Adreno 6xx (Snapdragon 855/865/8 Gen 1/2)   | `Adreno:LE:32:A6xx`       | Skeleton |
| A7xx       | Adreno 7xx (Snapdragon 8 Gen 3+)            | `Adreno:LE:32:A7xx`       | Skeleton |
| A8xx       | Adreno 8xx (newest, recent flagships)       | `Adreno:LE:32:A8xx`       | Skeleton |

## What's here

```
ghidra-adreno/
├── data/languages/             # SLEIGH module
│   ├── adreno.ldefs            # variant registry
│   ├── adreno.pspec            # processor spec
│   ├── adreno.cspec            # compiler spec (placeholder ABI)
│   ├── adreno_base.sinc        # shared address spaces, registers, pcodeops
│   ├── adreno_a3xx.slaspec     # per-gen entry points (currently stubs)
│   ├── adreno_a4xx.slaspec
│   ├── adreno_a5xx.slaspec
│   ├── adreno_a6xx.slaspec
│   ├── adreno_a7xx.slaspec
│   └── adreno_a8xx.slaspec
├── src/main/java/adreno/
│   ├── AdrenoAnalyzer.java     # post-disassembly analyzer (skeleton)
│   └── AdrenoLoader.java       # binary loader (placeholder — raw import)
├── docs/                       # research notes, encoding tables (TBD)
├── scripts/                    # helper scripts (TBD)
├── tests/                      # SLEIGH compile tests (TBD)
└── build.gradle, ghidra.gradle, settings.gradle, extension.properties
```

## Why this is hard

Adreno is a proprietary, Qualcomm-confidential ISA. Unlike NVIDIA SASS or
AMD GCN/RDNA, Qualcomm has never published encoding tables. What we do have
is the open-source **Freedreno** Mesa driver, which contains a working
assembler, disassembler, and IR for the Adreno shader core (called `ir3`).
That makes Freedreno the canonical public reference for any Adreno
disassembly work.

Key things to know:

- The shader core (the part this module targets) is conventionally called
  **`a3xx`–`a8xx`** in Freedreno; it is a unified, scalar+vector,
  predicated, VLIW-ish design with category-based opcodes (`cat0`..`cat6`,
  plus `cat7` on newer parts).
- Registers are addressed as **full (32-bit)** `r0..r63` and as **half
  (16-bit) sub-components** `r0.x / r0.y / r0.z / r0.w` — `ir3` exposes
  both granularities and instructions mix them freely.
- Predicate registers `p0.x..p0.w` gate execution per-lane.
- Encoding details, opcode space, and per-generation deltas (especially
  A6xx → A7xx and the A7xx → A8xx transition) all change subtly between
  generations; treat any per-gen `.slaspec` as a candidate for divergent
  instruction tables, not just context bits.

Public information sources we can mine:

- **Freedreno (Mesa)**:
  https://gitlab.freedesktop.org/mesa/mesa/-/tree/main/src/freedreno
  - `src/freedreno/ir3/` — the IR, scheduler, and the
    `ir3_assembler.c` / `disasm.c` that round-trip Adreno shader binaries
  - `src/freedreno/isa/` — the XML-based ISA description used by
    Freedreno's machine-readable disassembler
- Mesa's `turnip` Vulkan driver for A6xx+ command-stream context
- `afuc` (Adreno microcontroller firmware) tooling in Mesa for the
  scheduler/command processor side
- Past Adreno talks / blog posts by Freedreno contributors
  (Rob Clark, Connor Abbott, et al.)

## Building

Requires Java 21+ and Gradle 8.5+.

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
gradle buildExtension
```

This produces `dist/ghidra_<version>_ghidra-adreno.zip`. Install via
**File → Install Extensions** in Ghidra.

### Verify SLEIGH compilation

```bash
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
```

The current skeletons compile to a valid `.sla` but only emit `unk_instr`
placeholder constructors.

## How to contribute a generation

1. Read the relevant Freedreno `ir3` encoding tables (`src/freedreno/isa/`)
   and the matching disassembler in `src/freedreno/ir3/disasm.c`.
2. Extend `adreno_base.sinc` with shared opcodes/operands you observe.
3. Replace the `unk_instr` placeholder in the relevant per-generation
   `adreno_<gen>.slaspec` with real instruction constructors. Adreno groups
   instructions into categories (`cat0` jumps/sync, `cat1` mov, `cat2` ALU,
   `cat3` MAD, `cat4` SFU, `cat5` texture, `cat6` memory, `cat7` barriers
   on newer parts) — preserving that structure makes diffing against
   Freedreno easier.
4. Update `AdrenoAnalyzer.java` to add annotation passes (predicate
   chains, texture descriptor recovery, shader-stage entry, etc.).
5. Add SLEIGH-compile tests under `tests/`.

## Related repositories

- [ghidra-cuda](https://github.com/cwright7101/ghidra-cuda) — NVIDIA SASS
- [ghidra-amdgpu](https://github.com/cwright7101/ghidra-amdgpu) — AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/cwright7101/ghidra-intelgpu) — Intel Gen9–Xe2
- [ghidra-applegpu](https://github.com/cwright7101/ghidra-applegpu) — Apple AGX
- [ghidra-tpu](https://github.com/cwright7101/ghidra-tpu) — Google TPU

## License

MIT — see [LICENSE](LICENSE).
