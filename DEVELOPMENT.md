# Development guide — ghidra-adreno

## Prerequisites

- Ghidra 12.0.4+ unpacked locally; set `GHIDRA_INSTALL_DIR` before building.
- JDK 21 (Temurin recommended).
- Gradle 8.5+ (Ghidra's `buildExtension.gradle` brings its own toolchain
  configuration, but a top-level Gradle install is convenient).
- Python 3.12+ for scripts/tests.
- A local checkout of Mesa (for cross-referencing Freedreno `ir3`):
  `git clone https://gitlab.freedesktop.org/mesa/mesa.git`.

## Layout reminders

The Sleigh module follows Ghidra's standard `Ghidra/Processors/<Name>/`
convention, flattened into this repo's `data/languages/`. Per-generation
slaspecs `@include` the shared `adreno_base.sinc`.

When adding a new generation:

1. Add a `<language>` entry to `data/languages/adreno.ldefs`.
2. Add a new `adreno_<gen>.slaspec` that `@include`s `adreno_base.sinc`.
3. Re-run `sleigh -a data/languages` to confirm the spec compiles.
4. Update `README.md` table and `AdrenoAnalyzer.canAnalyze` if needed.

## Common Gradle tasks

```bash
gradle buildExtension       # produces dist/*.zip for Ghidra install
gradle clean                # remove build/ and dist/
gradle test                 # JUnit tests (none yet)
```

## SLEIGH iteration loop

```bash
# Compile in place to see syntax errors quickly:
$GHIDRA_INSTALL_DIR/support/sleigh data/languages/adreno_a6xx.slaspec

# Compile all variants:
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages

# After edits, rebuild the extension and reinstall via Ghidra UI:
gradle buildExtension
```

## Adreno encoding notes

Adreno is a unified-shader, predicated, VLIW-ish design. Salient features
that affect SLEIGH modeling:

- **Category-based opcodes**: instructions are grouped into `cat0..cat6`
  (plus `cat7` on newer parts). Each category has its own sub-opcode
  field layout. The `AdrenoCat0..AdrenoCat6` pcodeops in
  `adreno_base.sinc` are placeholders for this; per-generation slaspecs
  should refine them.
- **Full vs half registers**: `r0` (32-bit) is composed of half-register
  sub-components `r0.x / r0.y / r0.z / r0.w` (each 16-bit). Real
  instructions mix granularities — half-precision FP and 16-bit integer
  paths use the `.x/.y/.z/.w` lane addressing. SLEIGH should expose
  both views (likely via overlapping register definitions).
- **Predicate**: `p0.x..p0.w` are 1-bit predicate lanes; most
  instructions can be predicated.
- **Branch / sync (cat0)**: control flow is explicit and includes
  `(jp)` / `(ss)` / `(sy)` / `(rpt)` instruction flags. These should be
  modeled as context bits or instruction flag operands.
- **Texture (cat5) and memory (cat6)** are the closest thing to a "load"
  / "store" — they consume descriptor handles, not raw addresses.

## Recovering encodings

Useful artifacts to mine:

- `src/freedreno/isa/*.xml` in Mesa — the **canonical**, machine-readable
  ISA description. Freedreno's `isaspec` tool ingests these to generate
  C disassemblers; the XML is essentially a public encoding table for
  the shader core across generations.
- `src/freedreno/ir3/disasm.c` and `ir3_asm.c` — the C-level
  assembler/disassembler, helpful when XML field names need interpretation.
- `src/freedreno/afuc/` — Adreno microcontroller firmware tooling
  (separate ISA from the shader core; not in scope here, but useful
  context).
- Compiled SPIR-V → Adreno binary samples produced by `turnip` with
  `MESA_DEBUG=tu` or `IR3_SHADER_DEBUG=disasm`.

## CI

`.github/workflows/ci.yml` runs on push/PR:

- Python lint (black/flake8/isort) — currently lenient (`|| true`).
- Java build via `gradle buildExtension`.
- `sleigh -a data/languages` to validate the SLEIGH module.
- Pytest for `tests/`.
- Trivy filesystem scan.

`.github/workflows/release.yml` runs on `v*` tags and creates a GitHub
release with the extension ZIP and SHA256SUMS.
