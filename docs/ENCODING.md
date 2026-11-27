# Adreno (ir3) Instruction Encoding Reference

**STATUS: PARTIAL.** The SLEIGH module now has constructors for cat0..cat7
(see `data/languages/adreno_cat*.sinc` and `docs/opcodes.csv`), but this
document details per-opcode bit layout for cat0 only. cat1..cat7 are
described here at the category-shape level; the field definitions in
`data/languages/adreno_base.sinc` are the authoritative layout.

The Adreno shader ISA is proprietary. The canonical public reference is
the Freedreno driver in Mesa:

- Machine-readable encoding tables: `src/freedreno/isa/*.xml`
- Assembler / disassembler: `src/freedreno/ir3/`

Everything in this document is sourced from the public Freedreno tree.
Citation keys in `docs/opcodes.csv` point to the relevant XML file and
the `<bitset>` name within it.

## Instruction width

All ir3 instructions are **64 bits (8 bytes)** wide. There is no
compacted form; every shader word is a full 64-bit instruction.

Encoded little-endian. The top 3 bits select the instruction category;
each category has its own sub-opcode layout below.

## Token layout

### Top-level fields (shared across all categories)

```
 63 62 61 60 59 58 57 56 55 54 53 52 51 50 49 48 47 46 45 44 43 42 41 40 ...  0
+-----+--+--+----------+--------+--+-----+--+-----------+--------+-----+...+
| cat |SY|JP|  OPC[3:0]|   ...  |EQ| OPC_HI |...    |SS|REPEAT| ...   |
|[2:0]|  |  |          |   ...  |  | [2:0]  |...    |  |[2:0] |       |
+-----+--+--+----------+--------+--+--------+...    +--+------+...    +
```

| Bits | Field   | Description |
|------|---------|-------------|
| 63:61 | cat     | 000=cat0, 001=cat1, 010=cat2, 011=cat3, 100=cat4, 101=cat5, 110=cat6, 111=cat7 |
| 60    | SY      | `(sy)` sync wait flag |
| 59    | JP      | `(jp)` jump-point flag |
| 55:58 | OPC_lo  | low 4 bits of the per-category opcode |
| 49:51 | OPC_hi  | high 3 bits of the per-category opcode |
| 48    | EQ      | `(eq)` flag (cat0 zero-source opcodes) |
| 44    | SS      | `(ss)` scalar sync flag |
| 40:42 | REPEAT  | `(rpt)` instruction-flag count |
| 0:39  | varies  | per-category fields (operands, immediate, branch type) |

### cat0 (control flow / sync / nop)

cat0 splits its sub-opcode space across two groups distinguished by
`OPC_hi[2]` (bit 51 of the instruction).

```
+-------+-------+----+------------+------------------------+-----+--+--+----+
|cat=000|SY|JP|OPC_lo|OPC_hi|EQ| BRTYPE | INV2|COMP2|SS|REPEAT|        IMMED|
+-------+-------+----+------------+------------------------+-----+--+--+----+
  63..61 60 59  58..55 51..49 48  39..37  45  47..46 44  42..40   31..0
```

| Field   | Bits   | Notes |
|---------|--------|-------|
| OPC     | 58:55  | 4-bit category opcode (low nibble) |
| OPC_HI  | 51:49  | high group bit on position 51 toggles group-0 / group-1 |
| BRTYPE  | 39:37  | sub-type for conditional branches |
| INV1    | 52     | invert source-1 predicate |
| COMP1   | 54:53  | p0 lane (x/y/z/w) for source 1 |
| INV2    | 45     | invert source-2 predicate (2-src branches) |
| COMP2   | 47:46  | p0 lane for source 2 |
| IMMED   | 31:0   | signed 32-bit branch immediate in 8-byte instr units |
| EOLM    | 32     | `(eolm)` end-of-last-mem flag on certain `nop`s |
| EOGM    | 33     | `(eogm)` end-of-last-gmem flag |
| EOSTSC  | 34     | `(eostsc)` end-of-store-sc flag |

The cat0 mnemonics and their (OPC_hi-bit-51, OPC[3:0]) tuples:

| Group | Mnemonic   | OPC_HI bit-51 | OPC[3:0] | Class       |
|-------|------------|---------------|----------|-------------|
| 0     | nop        | 0             | 0000     | 0-src       |
| 0     | br/bany/ball/brao/braa/brac/brax | 0 | 0001 | branch (BRTYPE-selected) |
| 0     | jump       | 0             | 0010     | immediate   |
| 0     | call       | 0             | 0011     | immediate   |
| 0     | ret        | 0             | 0100     | 0-src       |
| 0     | kill       | 0             | 0101     | 1-src       |
| 0     | end        | 0             | 0110     | 0-src       |
| 0     | emit       | 0             | 0111     | 0-src       |
| 0     | cut        | 0             | 1000     | 0-src       |
| 0     | chmask     | 0             | 1001     | 0-src       |
| 0     | chsh       | 0             | 1010     | 0-src       |
| 0     | flow_rev   | 0             | 1011     | 0-src       |
| 1     | bkt        | 1             | 0000     | immediate   |
| 1     | getlast    | 1             | 0100     | immediate (A6xx+) |
| 1     | getone     | 1             | 0101     | immediate   |
| 1     | shps       | 1             | 0111     | immediate   |
| 1     | shpe       | 1             | 1000     | 0-src       |
| 1     | predt      | 1             | 1101     | 0-src       |
| 1     | predf      | 1             | 1110     | 0-src       |
| 1     | prede      | 1             | 1111     | 0-src       |

For conditional branches (OPC=0001), BRTYPE further disambiguates:

| BRTYPE | Mnemonic | Predicate operand(s) |
|--------|----------|----------------------|
| 000    | br       | `p0.<c>`             |
| 001    | brao     | `p0.<c1>, p0.<c2>`   |
| 010    | braa     | `p0.<c1>, p0.<c2>`   |
| 011    | brac     | (no predicate)       |
| 100    | bany     | `p0.<c>`             |
| 101    | ball     | `p0.<c>`             |
| 110    | brax     | (no predicate)       |

### cat1..cat7 (placeholder)

For these categories the top-level field shape is the same; per-opcode
detail will be added when the corresponding topic file is populated.

| Cat | Family            | Sources to mine |
|-----|-------------------|-----------------|
| 1   | mov / cov (moves) | `ir3-cat1.xml`  |
| 2   | binary ALU        | `ir3-cat2.xml`  |
| 3   | ternary ALU       | `ir3-cat3.xml`  |
| 4   | cmp / sel / SFU   | `ir3-cat4.xml`  |
| 5   | texture           | `ir3-cat5.xml`  |
| 6   | memory            | `ir3-cat6.xml`  |
| 7   | barriers / fence  | `ir3-cat7.xml`  |

## Register file

### General registers

- **Full GPRs** `r0..r63` (32 bits each).
- **Half-register sub-components** `r<N>.x / r<N>.y / r<N>.z / r<N>.w`
  (16 bits each), overlapping the same physical bytes as the full
  registers. Instructions mix half and full freely (FP16 / int16 paths).

### Predicate registers

`p0.x / p0.y / p0.z / p0.w` -- 1-bit lanes of a single predicate register.
cat0 branches, `kill`, and `predt`/`predf` consume these as sources.

### Address registers

`a0.x / a0.y` -- indirect-addressing registers used by cat6 memory ops.

### Special / control registers

`pc / lr / sp` -- modeled in SLEIGH so the decompiler has scaffolding for
shader-internal calls and returns. Adreno itself does not expose `sp` to
shader code; it is a Ghidra-side convenience.

## Operand encoding (placeholder)

### Source registers
Per-category. Documented in ir3-cat{N}.xml as the source-encoding sub-bitsets
(e.g. `gpr`, `const`, `relative`).

### Destination
Per-category.

### Immediate forms
cat0 immediate is the only immediate currently modeled. Width:
A3xx = 16 bits, A4xx = 20 bits, A5xx+ = 32 bits. The shared cat0
constructors use the 32-bit field; on older generations the high bits
read as zero.

## Data type encoding

Each ALU instruction carries a per-source type field:

| Code | Type     |
|------|----------|
| 0    | f16      |
| 1    | f32      |
| 2    | u16      |
| 3    | u32      |
| 4    | s16      |
| 5    | s32      |
| 6    | u8       |
| 7    | s8       |

(Source: `src/freedreno/isa/ir3-common.xml` `#type` enum.)

## Address space encoding

cat6 instruction mnemonics name the address space directly:

| Mnemonic | Space     |
|----------|-----------|
| ldg/stg  | global    |
| ldl/stl  | shared (LDS) |
| ldp/stp  | private   |
| ldc      | constants |
| ldib/stib| image     |

These map to the `global`/`shared`/`private`/`constants`/`texture`
address spaces declared in `adreno_base.sinc`.

## Bundle / packet structure

ir3 is not a packet-format VLIW in the traditional sense -- each 64-bit
word is one architectural instruction. However the scheduler does pack
operations into VLIW-like groups via the `(rpt)` REPEAT count, where a
single instruction word executes its body up to 8 times in a row with
auto-incrementing source/destination registers.

## Example encodings

### `nop` (A6xx)

All zero word: `0x00000000_00000000` -> cat=0, OPC_HI=000, OPC=0000.

### `end`

`cat=0, OPC=0110` -> bits 58:55 = `0110`. Full word
`0x03000000_00000000` (only the OPC nibble set; everything else zero).

### `br p0.x, #-4`

cat=000, OPC=0001, BRTYPE=000, COMP1=00 (lane x), INV1=0,
IMMED = -4 (signed, in 8-byte instruction units).

## References

- Mesa: https://gitlab.freedesktop.org/mesa/mesa/-/tree/main/src/freedreno
- ir3 XML root: `src/freedreno/isa/ir3.xml`
- cat0 source: `src/freedreno/isa/ir3-cat0.xml`
- Common bitsets: `src/freedreno/isa/ir3-common.xml`
- Raw opcode enums: `src/freedreno/ir3/instr-a3xx.h`
- Disassembler: `src/freedreno/ir3/disasm.c`
- Freedreno wiki: https://gitlab.freedesktop.org/freedreno/freedreno/-/wikis/home
