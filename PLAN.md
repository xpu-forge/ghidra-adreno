# ghidra-adreno implementation plan

## Status

Phase 2 (template upgrade + M1 cat0 control flow on A6xx) complete.
Current state:

- Six SLEIGH variants (A3xx/A4xx/A5xx/A6xx/A7xx/A8xx) registered in
  `data/languages/adreno.ldefs`; all six compile cleanly with zero errors.
- M1: 20 cat0 mnemonics (nop, end, ret, emit, cut, chmask, chsh,
  flow_rev, shpe, predt, predf, prede, kill, jump, call, bkt, getone,
  shps, getlast, plus br/bany/ball/brao/braa/brac/brax sharing OPC=0001).
- cat1..cat7 + misc topic files exist as scaffolds with cat-level
  fallback constructors so the disassembler advances cleanly through
  un-classified categories.
- Docs (ENCODING, opcodes.csv, REFERENCES, RISK_ASSESSMENT,
  STIG_CHECKLIST, SUPPLY_CHAIN), scripts (Java + Python + shell), and
  pytest suite (17 tests passing, including a real `sleigh -a`
  compilation check).

## Reference oracle

- Reference disassembler: `ir3_disasm` from Mesa's Freedreno (build via
  Mesa's full meson configuration; see `DEVELOPMENT.md`). Documented,
  not installed locally.
- Alternative: `IR3_SHADER_DEBUG=disasm` on `turnip` (Mesa Vulkan driver
  for A6xx+) prints assembly alongside the 64-bit instruction words.
- Encoding source of truth: `src/freedreno/isa/ir3-cat{0..7}.xml` in
  Mesa main.
- Test corpus: `tests/corpus/` (empty for M1; populated as binaries
  become available from `turnip` runs).

## Milestones

### M1 -- cat0 (control flow / sync / nop) on A6xx  COMPLETE

- 20 mnemonics in `data/languages/adreno_cat0.sinc`.
- Encoding transcribed from `src/freedreno/isa/ir3-cat0.xml`.
- Validated against the synthetic cat0 binary built in
  `tests/conftest.py`; full decode coverage of every M1 mnemonic.
- Cross-disassembly against `ir3_disasm` -- pending a real shader
  corpus.

### M2 -- cat1 (mov / cov type conversion)

- Estimated constructors: ~12 (mov.{u8,s8,u16,s16,u32,s32,f16,f32} x
  {u8,s8,u16,s16,u32,s32,f16,f32} via the `cov` ladder, plus the simple
  `mov` and `mova` indirect-address variants).
- Sources: `src/freedreno/isa/ir3-cat1.xml`,
  `src/freedreno/isa/ir3-common.xml#type`.
- Test corpus needed: handful of compute-shader SPIR-V -> ir3 outputs.
- Blockers: none.

### M3 -- cat2 (binary ALU) + cat3 (ternary ALU)

- Estimated constructors: ~40 between the two (add/sub/mul/and/or/xor/
  min/max for int+float, plus MAD/SEL/SHLG).
- Sources: `ir3-cat2.xml`, `ir3-cat3.xml`.
- Blockers: need to model the source-encoding sub-bitsets
  (gpr/const/relative/immediate) shared with cat4/cat6.

### M4 -- cat6 (memory) + cat5 (texture) shapes

- Estimated constructors: ~30 cat6 (ldg/stg/ldl/stl/ldp/stp/ldc/atomic.*)
  plus ~12 cat5 (sam/isam/getsize/getinfo) at the shape level.
- Address-space tagging so loads/stores route to the right Ghidra space.
- Blockers: sampler/texture descriptor model -- may stay abstract via
  `AdrenoTexSample` for now.

### M5 -- cat4 (cmp/SFU) + cat7 (barriers) + 100% category coverage

- Estimated constructors: ~25 cat4 + ~8 cat7.
- Stretch goal. Full per-mnemonic decoder.
- Decompile-correct: stretch beyond that. Requires modeling source
  encodings, predicate scopes, and the (rpt) repeat semantics in p-code.
- Blockers: ir3 source-encoding fidelity, real corpus for validation.

## Cross-cutting work (not gated on a single milestone)

- Per-generation deltas: when A6xx and A7xx diverge on a cat6 opcode,
  add the override in `adreno_a7xx.sinc` (currently empty) rather than
  branching the shared topic file.
- Loader: today shaders are imported as raw bytes. A simple `AdrenoLoader`
  improvement is to recognize the `IR3_SHADER_DEBUG=disasm` text header
  and skip past it to the raw instruction bytes.
- Analyzer: surface `(sy)/(ss)/(jp)/(rpt)` flag chains as Ghidra
  comments so divergence / sync barriers are visible without leaving
  the listing.
