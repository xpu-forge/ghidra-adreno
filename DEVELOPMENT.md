# Development guide -- ghidra-adreno

## Prerequisites

- Ghidra 12.0.4+ unpacked locally; set `GHIDRA_INSTALL_DIR` before building.
- JDK 21 (Temurin recommended).
- Gradle 8.5+ (Ghidra's `buildExtension.gradle` brings its own toolchain
  configuration, but a top-level Gradle install is convenient).
- Python 3.10+ for scripts/tests.
- A local checkout of Mesa for cross-referencing Freedreno `ir3`:
  `git clone https://gitlab.freedesktop.org/mesa/mesa.git`.

## Layout reminders

The SLEIGH module follows Ghidra's standard `Ghidra/Processors/<Name>/`
convention, flattened into this repo's `data/languages/`. Each
`adreno_<gen>.slaspec` is a thin `@include` hub:

```
@include "adreno_base.sinc"
@include "adreno_cat0.sinc"
... cat1..cat7 ...
@include "adreno_misc.sinc"
```

Per-generation deltas (when needed) live in `adreno_<gen>.sinc` files
(currently absent) and are `@include`-d from the matching slaspec.

When adding a new generation:

1. Add a `<language>` entry to `data/languages/adreno.ldefs`.
2. Add a new `adreno_<gen>.slaspec` that mirrors the existing hubs.
3. Re-run `sleigh -a data/languages` to confirm the spec compiles.
4. Update the README status table and `AdrenoAnalyzer.canAnalyze` if needed.

## Canonical iteration playbook

```
1. Find unknown bytes: run reference disassembler on the same bytes
   (Adreno: `ir3_disasm` from Mesa's Freedreno, or
    `IR3_SHADER_DEBUG=disasm` output from a `turnip` Vulkan run).
2. Match encoding from docs/opcodes.csv and docs/ENCODING.md
   (cross-reference src/freedreno/isa/ir3-cat<N>.xml in Mesa main).
3. Add constructor to the appropriate topic .sinc file
   (adreno_cat<N>.sinc).
4. Update docs/opcodes.csv with the new entry.
5. Recompile: $GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
6. Run DumpUnknown.java headless to confirm UNKNOWN count dropped.
7. Add a regression test for the binary under tests/.
```

Set `GHIDRA_INSTALL_DIR` to your Ghidra install, e.g.
`export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC`. The SLEIGH
compile tests skip when it is unset.

## Running the tests

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_PUBLIC   # enables the sleigh compile tests
export MESA_DIR=/path/to/mesa                      # enables the ir3 XML validation
python3 -m pytest tests/ -v
```

`tests/test_ir3_xml_validation.py` cross-checks every SLEIGH constructor's
opcode bits against Mesa's ir3 isaspec XML. Mesa's files are not shipped in
this repository: point `MESA_DIR` at the root of a local Mesa checkout
(`git clone https://gitlab.freedesktop.org/mesa/mesa.git`); the test reads
`$MESA_DIR/src/freedreno/isa/ir3-cat<N>.xml`. The expected results were
measured against Mesa commit `6158072e6f2c06756c346c29700feb72a335c593`; check it out with
`git -C "$MESA_DIR" checkout 6158072e6f2c`. Later revisions may differ (Mesa
`3fd60168682a` adds an a4xx/a5xx `ldc` encoding that the cat6 grammar does
not model). Without `MESA_DIR` the whole
module is skipped. `scripts/parse_ir3_xml.py` reads the same location and
exits with an error if `MESA_DIR` is unset.

## Common Gradle tasks

```bash
gradle buildExtension       # produces dist/*.zip for Ghidra install
gradle clean                # remove build/ and dist/
gradle test                 # JUnit tests (none yet)
```

## SLEIGH iteration loop

```bash
# Compile a single variant in place (fastest feedback):
$GHIDRA_INSTALL_DIR/support/sleigh data/languages/adreno_a6xx.slaspec

# Compile all variants:
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages

# One-liner wrapper:
./scripts/validate_sleigh.sh

# After edits, rebuild the extension and reinstall via Ghidra UI:
gradle buildExtension
```

## Reference disassembler -- `ir3_disasm`

`ir3_disasm` is part of Mesa's Freedreno tree. There is no pre-built
distribution; it is intended to be built alongside Mesa itself. The
short version of the build:

```bash
git clone https://gitlab.freedesktop.org/mesa/mesa.git
cd mesa
meson setup build \
    -Dgallium-drivers=freedreno \
    -Dvulkan-drivers=freedreno \
    -Dtools=freedreno \
    -Dvideo-codecs=
ninja -C build
# The binary lands at build/src/freedreno/ir3/ir3_disasm
```

(Meson knobs vary across Mesa releases -- consult Mesa's docs for the
current invocation. The repo is tagged `Mesa main` here; cite the
checkout hash when reproducing.)

Once built, run:

```bash
build/src/freedreno/ir3/ir3_disasm -g 600 <raw_64bit_shader.bin>
```

The `-g` flag selects the GPU generation (300/400/500/600/700/etc).

This repo does **not** build Mesa in CI; the test suite uses
synthetic instruction words generated from `docs/opcodes.csv` instead.
Real-binary regression depends on locally building Mesa and dropping the
raw words into `tests/corpus/`.

## Adreno encoding notes

Adreno is a unified-shader, predicated, single-issue 64-bit-word design
(not classic VLIW). Salient features that affect SLEIGH modeling:

- **Category-based opcodes**: instructions are grouped into `cat0..cat6`
  (plus `cat7` on newer parts). Each category has its own sub-opcode
  field layout. The `AdrenoCat0..AdrenoCat7` pcodeops in
  `adreno_base.sinc` back the per-category fallback constructors that
  catch words no specific constructor matches.
- **Full vs half registers**: `r0` (32-bit) overlaps `r0.x` and `r0.y`
  (16-bit each). Real instructions mix granularities -- FP16 / int16
  paths use the `.x/.y/.z/.w` lane addressing.
- **Predicate**: `p0.x..p0.w` are 1-bit predicate lanes; most
  instructions can be predicated.
- **Branch / sync (cat0)**: explicit, with `(jp)` / `(ss)` / `(sy)` /
  `(rpt)` instruction flags carried as encoding bits.
- **Texture (cat5) and memory (cat6)** are the closest thing to a "load"
  / "store" -- they consume descriptor handles, not raw addresses.

## Recovering encodings

Useful artifacts to mine:

- `src/freedreno/isa/*.xml` in Mesa -- the **canonical**,
  machine-readable ISA description. Freedreno's `isaspec` tool ingests
  these to generate the C disassembler; the XML is effectively a public
  encoding table for the shader core across generations.
- `src/freedreno/ir3/disasm.c` and `ir3_asm.c` -- the C-level
  assembler/disassembler, helpful when XML field names need
  interpretation.
- `src/freedreno/ir3/instr-a3xx.h` -- raw opcode enums.
- `src/freedreno/afuc/` -- Adreno microcontroller firmware tooling
  (separate ISA from the shader core; not in scope here).
- Compiled SPIR-V -> Adreno binary samples produced by `turnip` with
  `MESA_DEBUG=tu` or `IR3_SHADER_DEBUG=disasm`.

## CI

`.github/workflows/ci.yml` runs on push/PR:

- Python lint (black/flake8/isort) -- currently lenient (`|| true`).
- Java build via `gradle buildExtension`.
- `sleigh -a data/languages` to validate the SLEIGH module.
- Pytest for `tests/` (no Ghidra or Mesa on the test runner, so the
  sleigh compile tests and the ir3 XML validation skip there).
- Trivy filesystem scan.

`.github/workflows/release.yml` runs on `v*` tags and creates a GitHub
release with the extension ZIP, SHA256SUMS and a CycloneDX SBOM
(`scripts/generate_sbom.py`).
