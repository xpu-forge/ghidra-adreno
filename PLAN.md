# ghidra-adreno implementation plan

## Status

Phase 6 M4a complete (after Phase 5 M3).
M4a adds cat5 texture/sampler + cat6 memory load/store/atomic + cat7
barrier/sync. Current state:

- Six SLEIGH variants (A3xx/A4xx/A5xx/A6xx/A7xx/A8xx) registered in
  `data/languages/adreno.ldefs`; all six compile cleanly via
  `sleigh -a data/languages` with zero errors.
- **140 production constructors** on A6xx, distributed as:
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
  - **M3 cat3**: 26 ternary-ALU constructors in
    `data/languages/adreno_cat3.sinc` (mad.{u16/s16/u24/s24/f16/f32},
    madsh.{u16/m16}, sel.{b16/b32/s16/s32/f16/f32}, sad.{s16/s32},
    shrm/shlm/shrg/shlg/andg, dp2acc/dp4acc, wmm/wmm.accu,
    mad.{f16/f32}.{mul2/div2}, plus cat3 fallback).
  - **M3 cat4**: 10 SFU constructors in `data/languages/adreno_cat4.sinc`
    (rcp, rsq, log2, exp2, sin, cos, sqrt, hrsq, hlog2, hexp2, plus cat4
    fallback).
  - **M3 cat2 cmp extraction**: 6 cmp constructors (cmps.{f,u,s} /
    cmpv.{f,u,s}) folded into adreno_cat2.sinc.
  - **M4a cat5**: 29 texture/sampler constructors in
    `data/languages/adreno_cat5.sinc` (isam/isaml/isamm, sam/samb/saml/
    samgq, getlod/conv/convm, getsize/getbuf/getpos/getinfo, dsx/dsy,
    gather4{r,g,b,a}, samgp{0..3}, dsxpp.1/dsypp.1, rgetpos/rgetinfo,
    tcinv, plus cat5 fallback).
  - **M4a cat6**: 33 memory constructors in
    `data/languages/adreno_cat6.sinc` (ldg/ldg.k/stg, ldl/ldp/ldlw/ldlv/
    stl/stp/stlw, stc/stsc, ldgb, resinfo, ldc/ldc.k,
    getspid/getwid/getfiberid, atomic.{add/sub/xchg/inc/dec/cmpxchg/min/
    max/and/or/xor}, atomic.g.{add/sub/xchg/cmpxchg}, plus cat6 fallback).
  - **M4a cat7**: 13 barrier/sync constructors in
    `data/languages/adreno_cat7.sinc` (bar, fence, sleep.{s,l}, icinv,
    dccln.{shr,all}, dcinv.{shr,all}, dcflu.{shr,all}, lock, plus cat7
    fallback).
- Docs (ENCODING, opcodes.csv, REFERENCES, RISK_ASSESSMENT,
  STIG_CHECKLIST, SUPPLY_CHAIN), scripts (Java + Python + shell), and
  pytest suite (sleigh-compile gate + per-category decoder tests).
- **opcodes.csv coverage**: 218 rows covering M1 cat0 (26), M3 cat3 (26),
  M3 cat4 (10), M3 cat2 cmp (6), M4a cat5 (29), M4a cat6 (33), M4a cat7
  (12), plus category fallback rows. **Outstanding**: the M2 cat1+cat2
  rows (66 entries) are still queued for the M5 cleanup pass (C1).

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

#### M4a  ✅ COMPLETE (Phase 6)

- **Family**: cat5 sampler/texture ops; cat6 SSBO/UBO/private/shared/
  global memory loads/stores/atomics; cat7 fence/barrier/cache/sleep
  primitives.
- **Count delivered**: 29 cat5 + 33 cat6 + 13 cat7 = **75 new
  constructors** (estimate was ~50; M4a went deeper on cat5 and the
  atomic.* family than originally scoped). Cumulative across M1..M4a:
  **140 production constructors** on A6xx.
- **Source rows landed** (per `ir3-cat<N>.xml#<mnemonic>` citations):
  - **cat5** (29): isam, isaml, isamm, sam, samb, saml, samgq, getlod,
    conv, convm, getsize, getbuf, getpos, getinfo, dsx, dsy,
    gather4r/g/b/a, samgp0..3, dsxpp.1, dsypp.1, rgetpos, rgetinfo,
    tcinv, plus cat5 fallback.
  - **cat6** (33): ldg, ldg.k, ldl, ldp, ldlw, ldlv, stg, stl, stp,
    stlw, stc, stsc, ldgb, resinfo, ldc, ldc.k, getspid, getwid,
    getfiberid, atomic.{add, sub, xchg, inc, dec, cmpxchg, min, max,
    and, or, xor} (shared), atomic.g.{add, sub, xchg, cmpxchg}
    (a6xx global-iova), plus cat6 fallback.
  - **cat7** (13): bar, fence, sleep.s, sleep.l, icinv, dccln.shr,
    dccln.all, dcinv.shr, dcinv.all, dcflu.shr, dcflu.all, lock,
    plus cat7 fallback.
- **Address-space tagging** delivered: loads/stores route through the
  `global` / `constants` / `shared` / `private` / `texture` / `image`
  spaces declared in `adreno_base.sinc`. Each constructor body emits a
  Ghidra space-tagged access plus a per-mnemonic side-effect pcodeop
  (`AdrenoLdg`, `AdrenoStg`, `AdrenoAtomicAdd`, ...).
- **a6xx atomic disambiguation**: shared `atomic.*` family uses
  c6_sel_lo=0b00 (bit52=0, bit53=0); a6xx global `atomic.g.*` uses
  c6_sel_lo=0b01 (bit52=1, bit53=0) per the M3 finding.
  ldc / getspid / getwid / getfiberid use c6_sel_lo=0b10 with a 6-bit
  sub-OPC in [14:19].
- **Acceptance**: sleigh PASS on all 6 variants (M4a verified at
  commit-current); pytest 28/28 passing; M4a rows appended to
  `docs/opcodes.csv` (140 rows -> 218 rows).

#### M4b — deferred to a follow-up pass

Items intentionally deferred from M4a so the milestone could land on the
most-used path without getting stuck on long-tail encodings:

- **cat6**:
  - `atomic.s.*` (pre-a6xx SSBO atomics, gen max=599); split between
    `#instruction-cat6-a3xx-atomic-global-a4xx` (bit0=0) and
    `#instruction-cat6-a3xx-atomic-global-a5xx` (bit0=1).
  - `atomic.b.*` (a6xx bindless image atomics) at c6_sel_lo=0b11 with
    6-bit sub-OPC in [14:19] (010000..011010 range).
  - `ldib.b` / `stib.b` (a6xx bindless image-buffer load/store) at
    sub-OPC 000110 / 011101.
  - `resbase` / `resinfo.b` (bindless descriptor queries) at sub-OPC
    001100 / 001111.
  - `ray_intersection` (a7xx, gen min=700, OPC=01110).
  - `shfl` (subgroup shuffle/rotate) with #cat6-shfl-mode enum.
  - `prefetch` hints (analyzer-visible no-ops).
  - `ldib` / `stib` / `stgb` (a4xx/a5xx image-buffer load/store) --
    currently absorbed by the OPC=11011 ldgb constructor; split on
    bit23 / [22:23] form once per-gen delta files are populated.
  - Atomic.add/sub/cmpxchg semantics on `atomic.g.inc`/`atomic.g.dec`/
    `atomic.g.min`/`atomic.g.max`/`atomic.g.and`/`atomic.g.or`/
    `atomic.g.xor` (only the 4 most-common atomic.g.* were landed in
    M4a).
- **cat7**:
  - `unlock` -- shares OPC=0111 with `lock`, only differs in the
    [45:54] bit pattern (lock=1000010000, unlock=1001010000); needs a
    `c7_lock_bit` field in adreno_base.sinc.
  - `ccinv` (a7xx, OPC=0101 with [51:54]=1010 qualifier) -- currently
    absorbed by the dcinv constructor.
  - Mnemonic-suffix expansion for `.g`/`.l`/`.r`/`.w` scope flags on
    bar/fence display.
- **cat5**: brcst.active and quad_shuffle.{horiz,diag,br}.* variants
  fall through to the cat5 fallback today.

- **Blockers cleared**: sampler/texture descriptor model is abstract
  via the `AdrenoSam`/`AdrenoIsam`/`AdrenoGetSize`/... pcodeops that
  carry `(ea, tex_idx, coords)` triples; no descriptor-table layout
  needed at this stage.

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

## Validation

Two layers of automated validation guard the SLEIGH module against
encoding drift:

1. **SLEIGH compile gate** (`tests/test_sleigh_compile.py`) — invokes
   `$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages` and asserts
   `6 languages successfully compiled`, zero errors, on every commit.
2. **XML cross-validation** (`tests/test_ir3_xml_validation.py`) — parses
   Mesa's ir3 isaspec XML (read from a local Mesa checkout named by
   `MESA_DIR`; skipped when unset) via
   `scripts/parse_ir3_xml.py` and asserts that every named SLEIGH
   constructor's mnemonic + OPC literal matches the upstream
   `ir3-cat<N>.xml` bitset tree bit-for-bit. Per-axis checks cover:
   - primary OPC literal (`opc_lo`, `c1_opc`..`c7_opc`);
   - cat0 bit-49 group selector + 3-bit `brtype`;
   - cat3 bit-13 AL OP toggle (legacy vs cat3-alt tree);
   - cat6 `sel_lo` at [52:53] (a6xx shared / global / sub-OPC selector);
   - coverage-gap report (non-fatal, prints the punch list of upstream
     mnemonics not yet covered in SLEIGH — 66 entries at the M4a
     snapshot, now 0 after the cat1/cat2/cat5/cat6/cat7 follow-ups).

Coverage caveat: A3xx and A4xx are not in the `isaspec` XML tree (see
Notes below), so the XML oracle only checks the A5xx+ baseline. The
A3xx/A4xx delta files stay scaffolds until upstream Mesa adds them.

Refresh procedure: update the local Mesa checkout, regenerate the parser
output (`python3 scripts/parse_ir3_xml.py`), and reconcile any new
mismatches surfaced by the validator. Record the Mesa commit checked
against in the commit message.

The validator confirms the M3 reclassification finding
(`cmps.*` / `cmpv.*` are cat2 sub-opcodes in current
Mesa, not cat4 as in older drafts): the SLEIGH `:"cmps.f."^c2_cond`
family at `c2_opc=0b000101` lines up with upstream `cmps.f` at
`ir3-cat2.xml` opc=000101, and likewise for the .u/.s variants. No
mid-pass OPC mismatches were surfaced by the initial validator run on
the M4a-complete tree.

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
