#!/usr/bin/env python3
"""Parse Mesa's ir3 isaspec XML into a per-category mnemonic table.

This script reads ``src/freedreno/isa/ir3-cat<N>.xml`` from a local Mesa
checkout (pointed at by the ``MESA_DIR`` environment variable) and produces a list of every concrete (named) bitset per category, fully
flattening the ``extends`` inheritance chain so each entry surfaces:

* mnemonic name (the bitset's ``name`` attribute, which is the operand-free
  mnemonic Mesa uses for display);
* category 0..7;
* the bit patterns covering the category's opcode field, returned as a
  binary string so we can compare with SLEIGH's ``c<N>_opc`` literal.
  Each category has a slightly different OPC field; see
  ``OPC_BITS_PER_CAT`` below.
* the bit range covered by the OPC field (low, high);
* any ``<gen min=...>``/``<gen max=...>`` attributes on the bitset or its
  ancestors -- so the validator can mark A3xx/A4xx-only or A7xx-only ops.

The script is intentionally schema-tolerant: many Mesa ``isaspec``
bitsets carry encoding bits that span multiple ``<pattern>`` elements
across the inheritance chain. We collect them all, keyed by bit position,
then slice out the OPC range.

Usage::

    MESA_DIR=/path/to/mesa python3 scripts/parse_ir3_xml.py [--cat N] [--json]

By default prints a human-readable table covering all eight cats. With
``--json`` prints a machine-readable structure consumed by the validator
test.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Location of the ir3 isaspec XML inside a Mesa source tree.
MESA_ISA_SUBDIR = Path("src") / "freedreno" / "isa"


def mesa_isa_dir() -> Optional[Path]:
    """Return ``$MESA_DIR/src/freedreno/isa``, or None when MESA_DIR is unset."""
    mesa = os.environ.get("MESA_DIR")
    if not mesa:
        return None
    return Path(mesa) / MESA_ISA_SUBDIR


# Per-category OPC field (matches data/languages/adreno_base.sinc).
# Tuples are (low_bit, high_bit) inclusive.
OPC_BITS_PER_CAT: Dict[int, Tuple[int, int]] = {
    0: (55, 58),  # opc_lo (4 bits); bit 51 OPC_HI is captured separately
    1: (57, 58),  # c1_opc (2 bits)
    2: (53, 58),  # c2_opc (6 bits)
    3: (55, 58),  # c3_opc (4 bits)
    4: (53, 58),  # c4_opc (6 bits)
    5: (54, 58),  # c5_opc (5 bits)
    6: (54, 58),  # c6_opc (5 bits)
    7: (55, 58),  # c7_opc (4 bits)
}

# Auxiliary bit ranges to surface for cat0 (opc_hi at [49:51], plus brtype).
CAT0_OPC_HI = (49, 51)
CAT0_BRTYPE = (37, 39)


@dataclass
class Bitset:
    """A single ``<bitset>`` from the Mesa XML, partially flattened."""

    name: str
    extends: Optional[str]
    # Bit position -> '0' / '1' / 'x' (don't-care). 'x' patterns from
    # ancestors are overridden by '0'/'1' from descendants.
    bits: Dict[int, str] = field(default_factory=dict)
    gen_min: Optional[int] = None
    gen_max: Optional[int] = None
    cat: Optional[int] = None
    source_file: str = ""

    def is_concrete(self) -> bool:
        return not self.name.startswith("#")


def _parse_pattern_string(s: str) -> List[str]:
    """Return a list of one char per bit; the string can be a series of
    '0'/'1'/'x' characters, possibly with whitespace -- the order is MSB
    first in the string but maps to high->low bit positions (Mesa convention).
    Empty -> empty list.
    """
    out = []
    for ch in s.strip():
        if ch in "01x":
            out.append(ch)
    return out


def _add_pattern(
    bits: Dict[int, str],
    low: Optional[int],
    high: Optional[int],
    pos: Optional[int],
    pattern_text: str,
) -> None:
    """Add a ``<pattern>`` to a bit map, respecting Mesa's "MSB-first in
    the string, high->low in bit positions" convention.
    """
    chars = _parse_pattern_string(pattern_text)
    if not chars:
        return
    if pos is not None:
        # Single bit position; one character expected.
        if len(chars) == 1:
            # Don't overwrite a more specific bit ('0'/'1') with 'x'.
            existing = bits.get(pos)
            if existing in ("0", "1") and chars[0] == "x":
                return
            bits[pos] = chars[0]
        return
    if low is None or high is None:
        return
    # high..low, with chars[0] = bit `high`.
    span = high - low + 1
    if len(chars) != span:
        # Mesa sometimes pads patterns with leading-bit don't-cares; if the
        # string is too short, left-pad with 'x'. If too long, take the
        # rightmost `span`.
        if len(chars) < span:
            chars = ["x"] * (span - len(chars)) + chars
        else:
            chars = chars[-span:]
    for i, ch in enumerate(chars):
        bit = high - i
        existing = bits.get(bit)
        if existing in ("0", "1") and ch == "x":
            continue
        bits[bit] = ch


def _intval_or_none(s: Optional[str]) -> Optional[int]:
    if s is None:
        return None
    try:
        return int(s)
    except ValueError:
        return None


def _parse_one_xml(path: Path, cat: int) -> Dict[str, Bitset]:
    """Parse one ir3-cat<N>.xml file into a name -> Bitset dict.

    Returns *all* bitsets, including abstract ('#...') ones, so the
    flatten pass can walk inheritance chains.
    """
    tree = ET.parse(str(path))
    root = tree.getroot()
    bitsets: Dict[str, Bitset] = {}
    for bs_elem in root.findall("bitset"):
        name = bs_elem.get("name")
        if not name:
            continue
        extends = bs_elem.get("extends")
        bs = Bitset(name=name, extends=extends, cat=cat,
                    source_file=path.name)

        # Collect patterns (literal bits) and asserts.
        for child in bs_elem:
            tag = child.tag
            if tag in ("pattern", "assert"):
                low = _intval_or_none(child.get("low"))
                high = _intval_or_none(child.get("high"))
                pos = _intval_or_none(child.get("pos"))
                _add_pattern(bs.bits, low, high, pos, child.text or "")
            elif tag == "gen":
                gmin = _intval_or_none(child.get("min"))
                gmax = _intval_or_none(child.get("max"))
                if gmin is not None:
                    bs.gen_min = gmin
                if gmax is not None:
                    bs.gen_max = gmax

        # Mesa sometimes has duplicate concrete names (e.g. cat6 ldg.a appears
        # twice with non-overlapping gen ranges). Merge into the existing
        # entry by preferring the more specific pattern bits.
        if name in bitsets:
            existing = bitsets[name]
            for bit, ch in bs.bits.items():
                prev = existing.bits.get(bit)
                if prev in ("0", "1") and ch == "x":
                    continue
                if prev is None or prev == "x":
                    existing.bits[bit] = ch
            # Merge gen ranges with a "union" (drop bounds that no longer hold).
            if bs.gen_min is not None and existing.gen_min is not None:
                existing.gen_min = min(existing.gen_min, bs.gen_min)
            elif bs.gen_min is not None:
                existing.gen_min = bs.gen_min
            if bs.gen_max is not None and existing.gen_max is not None:
                existing.gen_max = max(existing.gen_max, bs.gen_max)
            elif bs.gen_max is not None:
                existing.gen_max = bs.gen_max
        else:
            bitsets[name] = bs
    return bitsets


def _flatten(bitsets: Dict[str, Bitset]) -> Dict[str, Bitset]:
    """Resolve inheritance: each Bitset's `bits` becomes the union of its
    chain (descendant patterns win over ancestor patterns)."""
    resolved: Dict[str, Bitset] = {}

    def resolve(name: str) -> Bitset:
        if name in resolved:
            return resolved[name]
        if name not in bitsets:
            # Unknown parent (e.g. '#instruction' lives in a sibling XML).
            # Treat as empty.
            placeholder = Bitset(name=name, extends=None)
            resolved[name] = placeholder
            return placeholder
        bs = bitsets[name]
        merged_bits: Dict[str, str] = {}
        gen_min = bs.gen_min
        gen_max = bs.gen_max
        if bs.extends:
            parent = resolve(bs.extends)
            for bit, ch in parent.bits.items():
                merged_bits[bit] = ch
            if gen_min is None:
                gen_min = parent.gen_min
            if gen_max is None:
                gen_max = parent.gen_max
        for bit, ch in bs.bits.items():
            # Descendant wins, but never let 'x' clobber a concrete bit.
            existing = merged_bits.get(bit)
            if existing in ("0", "1") and ch == "x":
                continue
            merged_bits[bit] = ch
        merged = Bitset(
            name=bs.name,
            extends=bs.extends,
            bits=merged_bits,
            gen_min=gen_min,
            gen_max=gen_max,
            cat=bs.cat,
            source_file=bs.source_file,
        )
        resolved[name] = merged
        return merged

    for name in list(bitsets.keys()):
        resolve(name)
    return resolved


def _extract_field(bits: Dict[int, str], low: int, high: int) -> Optional[str]:
    """Return the field value as a binary string (MSB first) or None
    if any bit in the range is unresolved or 'x'."""
    out = []
    for bit in range(high, low - 1, -1):
        ch = bits.get(bit)
        if ch not in ("0", "1"):
            return None
        out.append(ch)
    return "".join(out)


@dataclass
class MnemonicEntry:
    mnemonic: str
    category: int
    opc: Optional[str]
    opc_range: Tuple[int, int]
    aux: Dict[str, Optional[str]] = field(default_factory=dict)
    gen_min: Optional[int] = None
    gen_max: Optional[int] = None
    extends_chain: List[str] = field(default_factory=list)


def _chain(bitsets: Dict[str, Bitset], name: str) -> List[str]:
    out = []
    cur = name
    while cur is not None:
        out.append(cur)
        bs = bitsets.get(cur)
        cur = bs.extends if bs is not None else None
    return out


def parse_all(upstream_dir: Optional[Path] = None) -> Dict[int, List[MnemonicEntry]]:
    """Parse every ir3-cat<N>.xml and return a per-category list of
    concrete mnemonic entries. ``upstream_dir`` defaults to
    ``$MESA_DIR/src/freedreno/isa``."""
    if upstream_dir is None:
        upstream_dir = mesa_isa_dir()
        if upstream_dir is None:
            raise RuntimeError("MESA_DIR is not set; point it at a local Mesa checkout")
    out: Dict[int, List[MnemonicEntry]] = {}
    for cat in range(8):
        path = upstream_dir / f"ir3-cat{cat}.xml"
        if not path.is_file():
            out[cat] = []
            continue
        raw = _parse_one_xml(path, cat)
        flat = _flatten(raw)
        entries: List[MnemonicEntry] = []
        opc_lo, opc_hi = OPC_BITS_PER_CAT[cat]
        for name, bs in flat.items():
            if not bs.name.startswith("#") and bs.cat == cat:
                opc_val = _extract_field(bs.bits, opc_lo, opc_hi)
                aux: Dict[str, Optional[str]] = {}
                if cat == 0:
                    # Mesa's <pattern low="49" high="51"> uses MSB-first
                    # strings, so 'xx0' means bits 51,50 are don't-care and
                    # bit 49 = 0. SLEIGH's opc_hi (3 bits at [49:51]) is
                    # integer-valued with bit 51 as MSB, bit 49 as LSB. The
                    # group selector therefore lives in bit 49 (group 0 = 0,
                    # group 1 = 1, matching SLEIGH's 0b000 / 0b001).
                    aux["opc_hi_bit49"] = bs.bits.get(49)
                    aux["brtype"] = _extract_field(
                        bs.bits, CAT0_BRTYPE[0], CAT0_BRTYPE[1]
                    )
                if cat == 3:
                    # bit 13 AL OP: 0 = cat3, 1 = cat3-alt
                    aux["al_op"] = bs.bits.get(13)
                if cat == 6:
                    # SEL_LO at [52:53], 2 bits (a6xx-base disambiguation)
                    aux["sel_lo"] = _extract_field(bs.bits, 52, 53)
                    # Sub-OPC at [14:19] for ldc/getspid/getwid/getfiberid and
                    # the bindless atomic.b.* family.
                    aux["sub_opc"] = _extract_field(bs.bits, 14, 19)
                entry = MnemonicEntry(
                    mnemonic=name,
                    category=cat,
                    opc=opc_val,
                    opc_range=(opc_lo, opc_hi),
                    aux=aux,
                    gen_min=bs.gen_min,
                    gen_max=bs.gen_max,
                    extends_chain=_chain(raw, name),
                )
                entries.append(entry)
        # Stable ordering for diffs / printouts.
        entries.sort(key=lambda e: (e.opc or "", e.mnemonic))
        out[cat] = entries
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--cat",
        type=int,
        choices=range(8),
        help="Print only this category.",
    )
    ap.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON instead of a human-readable table.",
    )
    args = ap.parse_args()

    isa_dir = mesa_isa_dir()
    if isa_dir is None or not isa_dir.is_dir():
        sys.stderr.write(
            "error: set MESA_DIR to a local Mesa checkout "
            "(expects $MESA_DIR/src/freedreno/isa/ir3-cat<N>.xml)\n"
        )
        return 2
    table = parse_all(isa_dir)

    if args.json:
        payload = {
            str(cat): [
                {
                    "mnemonic": e.mnemonic,
                    "opc": e.opc,
                    "opc_range": list(e.opc_range),
                    "aux": e.aux,
                    "gen_min": e.gen_min,
                    "gen_max": e.gen_max,
                }
                for e in entries
            ]
            for cat, entries in table.items()
        }
        json.dump(payload, sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
        return 0

    for cat, entries in table.items():
        if args.cat is not None and cat != args.cat:
            continue
        print(f"== cat{cat} == ({len(entries)} concrete mnemonics)")
        for e in entries:
            extras = []
            if e.aux:
                for k, v in e.aux.items():
                    if v is not None:
                        extras.append(f"{k}={v}")
            gen = ""
            if e.gen_min is not None or e.gen_max is not None:
                gen = f"  gen[{e.gen_min or ''}..{e.gen_max or ''}]"
            extra_s = (" " + " ".join(extras)) if extras else ""
            print(f"  {e.mnemonic:30s} opc={e.opc}{extra_s}{gen}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
