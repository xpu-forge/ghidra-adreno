# References

All Adreno encoding facts in this repository are sourced from the public
Freedreno tree in Mesa. No Qualcomm-confidential material is consulted or
included.

## Primary sources

- **Mesa / Freedreno**:
  https://gitlab.freedesktop.org/mesa/mesa/-/tree/main/src/freedreno
  - `src/freedreno/isa/` -- the canonical, machine-readable ISA description
    for the Adreno shader core across A3xx..A7xx.
    - `ir3.xml` -- root encoding hierarchy (declares the 64-bit instruction
      and imports per-category files).
    - `ir3-common.xml` -- shared bitsets (#type, #swiz, #rptN, register
      encodings).
    - `ir3-cat0.xml` ... `ir3-cat7.xml` -- per-category opcode bitsets.
      **cat0 was transcribed for M1.**
  - `src/freedreno/ir3/` -- IR + scheduler + the C-level assembler /
    disassembler.
    - `instr-a3xx.h` -- raw opcode enums; useful when XML field names
      need interpretation.
    - `disasm.c` / `ir3_asm.c` -- the round-trip assembler/disassembler.
  - `src/freedreno/afuc/` -- Adreno microcontroller firmware tooling.
    Separate ISA from the shader core; out of scope for this repo but
    useful context for command-stream analysis.
  - `src/freedreno/registers/` -- register-block definitions for the
    Adreno chip-side (GPMU / RBBM / CP); also out of scope for the
    shader-side module but linked here for completeness.

- **Freedreno wiki**:
  https://gitlab.freedesktop.org/freedreno/freedreno/-/wikis/home

- **`turnip` driver** -- Mesa Vulkan driver for A6xx+. Useful for
  producing real shader binaries to feed back into Ghidra.
  Set `IR3_SHADER_DEBUG=disasm` to dump shaders at compile time.

## Tools (reference disassembler)

The reference disassembler is `ir3_disasm`, built as part of Mesa's
Freedreno tree. It is **not** distributed as a standalone tool; building
it requires Mesa's full meson configuration. See `DEVELOPMENT.md` for
build notes. The Adreno test corpus for regression in this repo should
ideally be cross-checked against `ir3_disasm` output on the same bytes.

When Mesa is not available, the next-best oracle is `IR3_SHADER_DEBUG=disasm`
output from `turnip` running a captured Vulkan workload -- the driver
prints both the assembly and the underlying 64-bit instruction words.

## Talks and writeups

- Rob Clark, "Freedreno -- An Open Source Driver for Adreno GPUs",
  multiple XDC talks (search Phoronix / X.Org).
- Connor Abbott, "ir3 -- The Freedreno IR", various blog posts at
  https://www.cwabbott.com.
- "Reverse-engineering Adreno GPUs", Freedreno wiki page.

## Why nothing from Qualcomm

Qualcomm's compiler stack (`QC` adreno-shader-compiler) is closed source
and the Adreno ISA is not publicly documented by Qualcomm. Every fact in
this module is sourced from work the Freedreno team has done by black-box
reverse engineering of behavior-equivalent shaders.

If anyone with access to Qualcomm-confidential documentation contributes,
please note that **only Freedreno-derived material can be merged here**.

## Citation format

Bit positions and mnemonics in `data/languages/*.sinc` reference the
source via comment headers. Opcodes in `docs/opcodes.csv` use the format
`ir3-catN.xml#<bitset-name>` matching the `<bitset name="...">` element
in the relevant Mesa file.
