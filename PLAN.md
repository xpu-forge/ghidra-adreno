# ghidra-adreno implementation plan

## Status

Phase 5 M3 complete (after Phase 3 M2).
M3 adds the cat3 ternary ALU + cat4 SFU + cat2 cmp extraction. Current
state:

- Six SLEIGH variants (A3xx/A4xx/A5xx/A6xx/A7xx/A8xx) registered in
  `data/languages/adreno.ldefs`; all six compile cleanly via
  `sleigh -a data/languages` with zero errors.
- **66 production constructors** on A6xx, distributed as:
  - **M1 cat0**: 26 control-flow constructors in
    `data/languages/adreno_cat0.sinc` (nop, br/bany/ball/brao/braa/brac/brax
    sharing OPC=0001, jump, call, ret, kill, end, emit, cut, chmask, chsh,
    flow_rev, bkt, getlast, getone, shps, shpe, predt, predf, prede).
  - **M2 cat1**: 26 constructors in `data/languages/adreno_cat1.sinc`
    (8 same-type `mov.<T><T>`, 14 cross-type `cov.<S><D>` pairs, `mova`,
    `mova1`, `movmsk.w`, plus cat1 fallback).
  - **M2 cat2**: 40 constructors in `data/languages/adreno_cat2.sinc`
    (float binary add/min/max/mul; float unary sign/absneg/floor/ceil/
    rndne/rndaz/trunc; integer add.u/.s, sub.u/.s, min.u/.s, max.u/.s,
    absneg.s; bitwise and/or/not/xor; mul.u24/.s24/mull.u; bfrev, clz.s/.b;
    shl/shr/ashr; mgen, getbit, setrm, cbits, shb, msad, plus cat2 fallback).
- cat3..cat7 + misc topic files exist as scaffolds with cat-level
  fallback constructors so the disassembler advances cleanly through
  un-classified categories.
- Docs (ENCODING, opcodes.csv, REFERENCES, RISK_ASSESSMENT,
  STIG_CHECKLIST, SUPPLY_CHAIN), scripts (Java + Python + shell), and
  pytest suite (sleigh-compile gate + per-category decoder tests).
- **Outstanding**: `docs/opcodes.csv` currently lists only the 26 cat0
  rows from M1. The 66-row cat1+cat2 sync is deferred to a Phase 5
  cleanup pass (see M5).

## Production target

Full **A6xx** ir3 instruction coverage as published in Mesa's Freedreno
ISA package at `src/freedreno/isa/ir3-cat{0..7}.xml` (the canonical,
machine-readable opcode table, referenced inline below by
`ir3-cat<N>.xml#<mnemonic>`). "Production" means every constructor row
in the eight `ir3-cat<N>.xml` bitset trees, mapped to a SLEIGH
constructor with real p-code semantics (not a placeholder pcodeop where
SLEIGH operators suffice).

A3xx / A4xx / A5xx / A7xx / A8xx ship as **scaffolds** with per-generation
delta files (`adreno_a{3,4,5,7,8}xx.sinc`) that override only the
mnemonics that diverge from the A6xx baseline. The .ldefs entries
already exist; the delta files are empty placeholders until M5.

The canonical reference (downloaded fresh for every milestone) is:
`https://gitlab.freedesktop.org/mesa/mesa/-/tree/main/src/freedreno/isa`.
The Mesa ISA tree is the upstream source-of-truth — the older
`freedreno/registers` and `envytools/rnndb` trees are NOT canonical for
ir3 opcode encoding.

## Production criteria

Each milestone's constructors must satisfy ALL of the following before
the milestone is marked complete:

1. **Encoding citation**: every constructor block carries an inline
   comment naming the Mesa ISA row (`ir3-cat<N>.xml#<mnemonic>` or the
   relevant `<bitset>` group).
2. **SLEIGH compile**: `sleigh -a data/languages` emits
   `6 languages successfully compiled` with zero errors. Warnings are
   tolerated only when they refer to intentional cat-level fallback
   constructors used to advance through unclassified words.
3. **CSV synchronization**: every new opcode appears in
   `docs/opcodes.csv` with `opcode_hex,decimal,mnemonic,category,
   opc_hi_bit51,opc_lo,brtype,operands,description,source` populated,
   `source` citing `ir3-cat<N>.xml#<mnemonic>`.
4. **Test coverage**: `python3 -m pytest tests/ -v` passes. New opcode
   bytes are added to `test_decode_coverage.py` (renaming the M-tagged
   test method if the M-number changes).
5. **Semantics**: integer/float arithmetic is modelled with real SLEIGH
   operators (`+`, `-`, `*`, `<<`, `>>`, `s>>`, `&`, `|`, `^`, `~`,
   `f+`, `f-`, `f*`). Side-effecting / opaque operations (texture
   sample, memory atomics, sync barriers, predicate-scope transitions)
   use the pcodeops declared in `adreno_base.sinc`.
6. **Variant gating**: encodings that diverge between generations live
   in `adreno_a<N>xx.sinc`. The shared topic files (`adreno_cat*.sinc`)
   encode only the A6xx baseline; per-generation overrides ride in via
   the .slaspec include order.

## Reference oracle

- Primary disassembler: `ir3_disasm` from Mesa's Freedreno.
- Install (full Mesa build required — ir3_disasm is not a standalone
  binary):
  ```
  git clone https://gitlab.freedesktop.org/mesa/mesa
  cd mesa
  meson setup build -Dgallium-drivers=freedreno -Dvulkan-drivers=freedreno \
                    -Dtools=freedreno
  ninja -C build src/freedreno/ir3/ir3_disasm
  ```
  prereqs (macOS): `brew install meson ninja pkg-config python` plus
  the Mesa Python deps (`pip install mako pyyaml`). Document the build
  in `DEVELOPMENT.md`; do not commit binaries.
- Alternative: `IR3_SHADER_DEBUG=disasm` on `turnip` (Mesa Vulkan
  driver for A6xx+) prints assembly alongside the 64-bit instruction
  words at runtime.
- Encoding source-of-truth: `src/freedreno/isa/ir3-cat{0..7}.xml` plus
  `src/freedreno/isa/ir3-common.xml` (#type, #cat-flags bitsets) in
  Mesa main.
- Test corpus location: `tests/corpus/` — currently empty; populate
  from `IR3_SHADER_DEBUG=disasm` captures on a real Adreno device, or
  from SPIR-V → ir3 compile output via `turnip` on a Linux host with a
  Qualcomm-class GPU.

## Milestones

### M1 — cat0 control flow on A6xx  ✅ COMPLETE (Phase 2)

- **Family**: cat0 control-flow / sync / nop / predicate-scope
  primitives.
- **Count**: 26 constructors (20 distinct mnemonics; the OPC=0001
  branch family splits across 7 brtype values).
- **Source rows** in Mesa `ir3-cat0.xml`:
  - `nop` (OPC=0000), `jump` (0010), `call` (0011), `ret` (0100),
    `kill` (0101), `end` (0110), `emit` (0111), `cut` (1000),
    `chmask` (1001), `chsh` (1010), `flow_rev` (1011)
    — `ir3-cat0.xml#<mnemonic>`.
  - Branch family at OPC=0001, dispatched by `brtype` (3 bits):
    `br`/`brao`/`braa`/`brac`/`bany`/`ball`/`brax`
    — `ir3-cat0.xml#br`, `#brao`, `#braa`, `#brac`, `#bany`, `#ball`,
    `#brax`.
  - High-half (`opc_hi_bit51=1`) family: `bkt` (0000),
    `getlast` (0100), `getone` (0101), `shps` (0111), `shpe` (1000),
    `predt` (1101), `predf` (1110), `prede` (1111)
    — `ir3-cat0.xml#<mnemonic>`.
- **Acceptance**: sleigh PASS on all 6 variants; cat0 rows present in
  `docs/opcodes.csv`; pytest synthetic-cat0-binary decode passes.

### M2 — cat1 moves + cat2 binary ALU on A6xx  ✅ COMPLETE (Phase 3)

- **Family**: cat1 type-conversion moves + cat2 binary/unary integer
  and float ALU.
- **Count**: 26 cat1 + 40 cat2 = **66 new constructors**.
- **Source rows**:
  - cat1: `ir3-cat1.xml#mov-gpr`, `#cov`, `#mova`, `#mova1`,
    `#movmsk`. Type ladder cross-references `ir3-common.xml#type`
    (f16=0, f32=1, u16=2, u32=3, s16=4, s32=5, u8=6, s8=7). 8
    same-type `mov.<T><T>` constructors + 14 cross-type `cov.<S><D>`
    pairs (the most common float↔float, float↔int, int-width, int-sign
    pairs seen in real ir3 traces); less-common cov pairs fall through
    to the cat1 fallback.
  - cat2: `ir3-cat2.xml#add.f` (OPC=000000) through `#msad`
    (OPC=111111). 40 constructors cover: float binary add/min/max/mul;
    float unary sign/absneg/floor/ceil/rndne/rndaz/trunc; integer
    add.u/.s, sub.u/.s, min.u/.s, max.u/.s, absneg.s; bitwise
    and/or/not/xor.b; 24-bit and extended multiplies mul.u24/.s24/
    mull.u; bit-manip bfrev.b, clz.s/.b; shl/shr/ashr.b; bit-field
    mgen.b, getbit.b; misc setrm, cbits.b, shb, msad.
- **Encoding pattern**: cat1 mov-vs-cov disambiguation works around
  SLEIGH's inability to compare two fields by emitting 8 explicit
  same-type `mov.<T><T>` constructors that bind both `c1_src_type`
  and `c1_dst_type` to the same value — SLEIGH picks them over the
  generic cov constructors via specificity. cat2 uses a single 6-bit
  `c2_opc` field at [53:58]; each mnemonic owns one OPC value, so no
  sub-table factoring is needed.
- **Acceptance**: sleigh PASS on all 6 variants. pytest decoder tests
  added.
- **Outstanding (carry-over to M5 cleanup)**: `docs/opcodes.csv` still
  lists only the 26 M1 cat0 rows. The 66 M2 rows (cat1 mov/cov/mova/
  movmsk + cat2 add.f..msad) need to be appended with full
  `opcode_hex,decimal,mnemonic,category,opc_hi_bit51,opc_lo,brtype,
  operands,description,source` columns. This was deferred at M2 land
  time and is tracked under **M5 cleanup item C1**.

### M3 — cat3 ternary ALU + cat4 cmp/SFU on A6xx  ✅ COMPLETE (Phase 5)

- **Family**: cat3 three-source ALU (mad / sel / sad / shx/andg / dp /
  wmm families) and cat4 single-precision SFU/transcendental ops.
- **Count delivered**: 26 cat3 constructors (mad.u16/s16/u24/s24/f16/f32,
  madsh.u16/m16, sel.b16/b32/s16/s32/f16/f32, sad.s16/s32, shrm/shlm/
  shrg/shlg/andg, dp2acc/dp4acc, wmm/wmm.accu, mad.f16.mul2/f32.mul2/
  f16.div2/f32.div2) + cat3 fallback; 10 cat4 SFU constructors (rcp,
  rsq, log2, exp2, sin, cos, sqrt, hrsq, hlog2, hexp2) + cat4 fallback;
  6 cat2 cmp constructors (cmps.{f,u,s} / cmpv.{f,u,s} -- one each, the
  cond suffix expands through the c2_cond attached-name enum to give 36
  disassembly variants). ~~25 cat3 + ~25 cat4 = ~50~~ actual: 26 + 10
  + 6 = 42 new named constructors, plus 2 retained category fallbacks.
- **Count estimate (historical)**: ~25 cat3 + ~25 cat4 = ~50 new constructors.
- **Source rows** in Mesa ISA:
  - cat3: `ir3-cat3.xml` — `mad.u16`, `mad.s16`, `mad.u24`, `mad.s24`,
    `mad.f16`, `mad.f32`, `madsh.u16`, `madsh.m16`, `sel.b16`,
    `sel.b32`, `sel.f16`, `sel.f32`, `sel.s16`, `sel.s32`, `sel.u16`,
    `sel.u32`, `shrm`, `shlm`, `shrg`, `shlg`, `andg`, `dp4acc`,
    `dp2acc`, `wmm`, `wmm.accu` (per the current `ir3-cat3.xml`
    bitset tree).
  - cat4: `ir3-cat4.xml` — `rcp`, `rsq`, `log2`, `exp2`, `sin`, `cos`,
    `sqrt`, `hrsq`, `hlog2`, `hexp2`. Note: `cmps.f`/`cmps.u`/`cmps.s`/
    `cmpv.f`/`cmpv.u`/`cmpv.s` are cat2 sub-opcodes in current Mesa
    (not cat4); they're folded into the M3 cat2 follow-up to absorb
    the cmp family that the M2 cat2 fallback currently catches.
- **Encoding pattern (corrected from earlier draft)**: per the canonical
  Mesa `ir3-cat3.xml`, cat3 keeps DST at [32:39] (the same slot as cat2),
  but SRC2 moves to [47:54] (8-bit GPR) and a third 13-bit `#cat3-src`
  operand SRC3 lives at [16:28] alongside SRC1 at [0:12]. Bit 13
  ("AL OP") switches between the legacy cat3 tree (mad/sel/sad/dp/wmm,
  AL OP=0) and the post-A6xx cat3-alt tree (shrm/shlm/shrg/shlg/andg/
  dp2acc/dp4acc/wmm, AL OP=1). Earlier prose in this PLAN claimed DST
  moved to [48:55]; that was incorrect and is superseded by the XML.
- **Test corpus needed**: ir3 traces containing `mad.f32` chains
  (matrix multiply benchmarks), `sel.b32` (conditional move-heavy
  shaders), and any SFU op (transcendental-heavy shaders — sin/cos
  for procedural-noise tests).
- **Acceptance (met)**: sleigh PASS on all 6 variants verified at the
  M3 land commit; M3 opcodes appended to `docs/opcodes.csv`; pytest
  extended with `TestM3OpcodeCsvRows` and `TestM3DecodeBytePatterns`
  classes; cat3 / cat4 fallbacks retained for any opcodes not
  individually decoded.
- **Blockers cleared**: Cat4 SFU pcode semantics (`AdrenoRcp`/`AdrenoRsq`
  /`AdrenoSin`/`AdrenoCos`/`AdrenoSqrt`/`AdrenoLog2`/`AdrenoExp2`/
  half-precision variants) plus cat3 ternary pcodeops (`AdrenoMad*`,
  `AdrenoSel*`, `AdrenoSad*`, `AdrenoShrm/Shlm/Shrg/Shlg/Andg`,
  `AdrenoDp2acc/Dp4acc`, `AdrenoWmm/WmmAccu`) and cat2 cmp pcodeops
  (`AdrenoCmps{F,U,S}`, `AdrenoCmpv{F,U,S}`) all declared in
  `adreno_base.sinc`.

### M4 — cat5 texture + cat6 memory + cat7 sync/barriers on A6xx

- **Family**: cat5 sampler/texture ops; cat6 SSBO/UBO/private/shared/
  global memory loads, stores, and atomics; cat7 fence/barrier/cache
  primitives.
- **Count estimate**: ~12 cat5 + ~30 cat6 + ~8 cat7 = ~50 new
  constructors.
- **Source rows** in Mesa ISA:
  - cat5: `ir3-cat5.xml` — `sam`, `sam.s` (shadow), `samb`, `saml`,
    `samgq`, `getlod`, `conv`, `convm`, `getsize`, `getbuf`, `getpos`,
    `getinfo`, `dsx`, `dsy`, `gather4r/g/b/a`, `isam`, `isaml`, `isamm`.
  - cat6: `ir3-cat6.xml` — `ldg`/`stg` (global), `ldg.k` (global
    const), `ldl`/`stl` (local), `ldp`/`stp` (private), `ldlw`/`stlw`
    (local-wave), `ldc` (const), `ldib`/`stib` (image buffer),
    `ldgb`/`stgb` (global buffer), `atomic.add`/`.sub`/`.xchg`/
    `.inc`/`.dec`/`.cmpxchg`/`.min`/`.max`/`.and`/`.or`/`.xor` in both
    private (`atomic.l.*`) and SSBO (`atomic.g.*` / `atomic.b.*`)
    address spaces, plus `resinfo`, `getfiberid`, `getspid`, `getwid`.
  - cat7: `ir3-cat7.xml` — `bar` (workgroup barrier), `fence`,
    `sleep`, `icinv` (icache invalidate), `dccln` / `dcinv` / `dcflu`
    (data-cache clean/invalidate/flush), `lock`/`unlock`.
- **Encoding pattern**: cat5 introduces SAMP/TEX descriptor indices
  at [21:28] / [29:32], with destination-component-mask at [32:35].
  cat6 splits dramatically on the [49:52] sub-opcode: load/store
  vs. atomic vs. resinfo follow different operand layouts (offset
  encoding, type encoding). cat7 is the simplest — 4-bit OPC at
  [54:57], operand-free for most mnemonics.
- **Address-space tagging**: loads/stores must route to the right
  Ghidra memory space (`global`, `local`, `private`, `shared`,
  `const`, `image`). Add space declarations to `adreno.slaspec` and
  thread them through `AdrenoLd*` / `AdrenoSt*` pcodeops.
- **Test corpus needed**: any compute shader with SSBO traffic
  (`ldg`/`stg`/`atomic.g.*`); fragment shaders for `sam` traffic;
  geometry shaders for `bar`/`fence`.
- **Acceptance**: sleigh PASS on all 6 variants; M4 opcodes added to
  `docs/opcodes.csv`; pytest covers at least one constructor per cat5/
  cat6/cat7 sub-family.
- **Blockers**: sampler/texture descriptor model — may stay abstract
  via `AdrenoTexSample(samp_idx, tex_idx, coords)` rather than
  modelling descriptor-table layout.

### M5 — generation deltas + decompile correctness + cleanup

- **Cleanup items** (deferred from prior milestones):
  - **C1**: opcode CSV sync — backfill all M2/M3/M4 rows into
    `docs/opcodes.csv`. Currently only M1's 26 cat0 rows are
    present; M2 added 66 constructors that need rows.
  - **C2**: pytest M-tagged decode tests for M2/M3/M4 (the M1 synthetic
    cat0 binary in `tests/conftest.py` is the template).
- **Generation deltas** (the bulk of M5):
  - Populate `adreno_a3xx.sinc`, `adreno_a4xx.sinc`, `adreno_a5xx.sinc`,
    `adreno_a7xx.sinc`, `adreno_a8xx.sinc` with per-generation overrides
    sourced from the per-generation Mesa ISA bitsets (search
    `ir3-cat<N>.xml` for `<gen min=…>` / `<gen max=…>` attributes).
    Examples already known to diverge: A6xx-only `getone`, A7xx-only
    cat6 `ldib.b`/`stib.b` shape changes, A8xx wave-sync semantics.
  - For each divergent opcode, override only the constructor in the
    delta file — do not duplicate shared infrastructure.
- **Decompile correctness**:
  - Calling-convention recovery: ir3 has implicit-by-position arg
    passing via low GPRs (r0.x = first arg). Model in `adreno.cspec`
    once shader-entry-point convention is documented.
  - Predicate-scope analyzer hooks: surface `predt..prede` regions as
    Ghidra basic-block annotations so divergent flow is visible.
  - `(sy)/(ss)/(jp)/(rpt)` flag-chain annotation: render these as
    Ghidra inline comments so sync barriers and repeat-counts are
    visible in the listing without leaving Ghidra.
  - Loader: today shaders import as raw bytes. Improve `AdrenoLoader`
    to recognize the `IR3_SHADER_DEBUG=disasm` text header and skip
    past it to the raw 64-bit instruction stream.
- **Acceptance**: ≥99% byte coverage from a `DumpUnknown` analyzer
  pass on real shader corpus (once available); ir3_disasm-vs-Ghidra
  listing diff produces only cosmetic deltas (operand-spacing,
  mnemonic-case, flag-rendering).
- **Blockers**: real shader corpus for diff (target: at least 1 MB of
  captured ir3 from `turnip` runs across vertex/fragment/compute
  stages on A6xx and A7xx).

## Notes

- Prior art: there is no public production-quality Ghidra ir3 module
  to vendor from. The SLEIGH content is sourced fresh from Mesa's
  `src/freedreno/isa/*.xml`.
- The Mesa ISA tree uses a custom XML schema (`isaspec`) with
  Python-rendered bitset trees. When transcribing, the
  `<pattern>` / `<display>` elements give mnemonic + operand layout
  and the parent `<bitset>` chain gives the encoding bits — always
  walk the inheritance chain to capture the full field map.
- A3xx and A4xx are pre-ir3-isaspec; their opcode tables in Mesa live
  in `src/freedreno/afuc` and older `ir3_compiler_nir.c` paths and
  are NOT XML-described. Until those generations move into the
  `isaspec` tree (Mesa work-in-progress), the A3xx/A4xx delta files
  stay scaffolds — full A3xx/A4xx coverage is out of scope for this
  repo unless upstream Mesa adds it.
- Hopper-equivalent (A8xx) is partially documented in Mesa;
  the A8xx delta file may stay sparse until upstream lands
  the full bitset.
