"""Validate ghidra-adreno SLEIGH against Mesa's ir3 isaspec XML.

This test parses Mesa's ``src/freedreno/isa/ir3-cat<N>.xml`` from a local
Mesa checkout and the SLEIGH constructors in ``data/languages/adreno_cat<N>.sinc``,
then asserts:

* every named SLEIGH constructor's mnemonic appears in the upstream
  bitset tree (or is a documented synthetic such as a category fallback,
  the cat1 `mov.<S><T>` / `cov.<S><T>` ladder, or a sleep / dccln / lock
  suffix split);
* the SLEIGH OPC literal matches the upstream OPC bit pattern bit-for-bit
  (treating Mesa 'x' don't-care positions as wildcards);
* coverage gaps (mnemonics in upstream not yet covered by SLEIGH) are
  surfaced as informational output, not test failures.

Mesa's XML is not shipped in this repository. Set ``MESA_DIR`` to the root
of a local Mesa checkout (``git clone https://gitlab.freedesktop.org/mesa/mesa.git``)
to run these tests; without it every test in this module is skipped. The
expected results were measured against Mesa commit ``6158072e6f2c``
(``git -C "$MESA_DIR" checkout 6158072e6f2c``); later Mesa revisions may differ.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
LANGUAGES_DIR = REPO_ROOT / "data" / "languages"

sys.path.insert(0, str(SCRIPTS_DIR))
from parse_ir3_xml import mesa_isa_dir, parse_all, OPC_BITS_PER_CAT  # noqa: E402

UPSTREAM_DIR = mesa_isa_dir()


# ---------------------------------------------------------------------------
# SLEIGH constructor extractor
# ---------------------------------------------------------------------------

# Match a constructor header:
#   :mnemonic operands... is cat=0b... & c<N>_opc=0b... ...
# We allow the mnemonic to be quoted ":\"foo.bar\"" or bare ":foo".
# In the quoted form, a SLEIGH `^attached_name` concatenation may follow,
# e.g. ":\"cmps.f.\"^c2_cond ...". We capture the leading quoted literal
# and the optional `^suffix` separately.
_CONSTRUCTOR_RE = re.compile(
    r"^:(?:\"([^\"]+)\"(?:\^\S+)?|(\S+))\s+(?:.*?\s+)?is\s+([^{]+?)\s*$",
    re.DOTALL,
)

# Inside an `is` clause: capture every "field=0bNNNN..." pair.
_FIELD_BIT_RE = re.compile(r"(\b[a-zA-Z_][a-zA-Z0-9_]*)=0b([01]+)")


def _collect_constructor_blocks(sinc_path: Path) -> List[Tuple[str, str, str]]:
    """Return [(mnemonic, raw_block, is_clause)] for each constructor in
    a topic .sinc file.

    A "constructor" here is any line beginning with ':' that introduces a
    new constructor head; the `is` clause may span multiple lines. We
    glue continuation lines until we hit the opening '{' of the action.
    """
    text = sinc_path.read_text()
    constructors: List[Tuple[str, str, str]] = []

    # Pre-process: strip comments (# to end-of-line) so they don't confuse
    # the multi-line header scan.
    stripped_lines = []
    for line in text.splitlines():
        # Keep '#' literals inside strings, but SLEIGH only has bare # for
        # comments, so a simple split is fine.
        if "#" in line:
            line = line.split("#", 1)[0]
        stripped_lines.append(line.rstrip())

    i = 0
    n = len(stripped_lines)
    while i < n:
        line = stripped_lines[i]
        if not line.lstrip().startswith(":"):
            i += 1
            continue
        # Glue continuation lines until we see '{' or another ':' header.
        head_lines = [line]
        j = i + 1
        while j < n:
            nxt = stripped_lines[j]
            if "{" in nxt or nxt.lstrip().startswith(":"):
                # Continuation ends at this point. If `{` is on this very
                # line, include the prefix before it.
                if "{" in nxt and not nxt.lstrip().startswith(":"):
                    head_lines.append(nxt.split("{", 1)[0])
                break
            head_lines.append(nxt)
            j += 1
        head = " ".join(s.strip() for s in head_lines if s.strip())
        m = _CONSTRUCTOR_RE.match(head)
        if m:
            mnem = m.group(1) or m.group(2)
            is_clause = m.group(3).strip()
            constructors.append((mnem, head, is_clause))
        i = j if j > i else i + 1
    return constructors


# Fields whose binary literal in SLEIGH encodes the category opcode.
_CAT_OPC_FIELD = {
    0: "opc_lo",
    1: "c1_opc",
    2: "c2_opc",
    3: "c3_opc",
    4: "c4_opc",
    5: "c5_opc",
    6: "c6_opc",
    7: "c7_opc",
}


def _normalize_mnemonic(raw: str) -> str:
    """Strip SLEIGH display-concatenation suffixes such as `^c2_cond`.

    The raw mnemonic from the constructor head can be e.g.
    ``"cmps.f."^c2_cond`` (with the quote already removed by the regex);
    the upstream mnemonic is ``cmps.f``. We normalize by dropping the
    trailing ``."^<attached_name>`` part.
    """
    s = raw
    # Strip trailing concatenation operator `^name` or `."^name`.
    s = re.sub(r"\.\"\^[A-Za-z_][A-Za-z0-9_]*$", "", s)
    s = re.sub(r"\.\^[A-Za-z_][A-Za-z0-9_]*$", "", s)
    s = re.sub(r"\^[A-Za-z_][A-Za-z0-9_]*$", "", s)
    # Strip stray trailing "."
    s = s.rstrip(".")
    return s


def _extract_sleigh_constructors(cat: int) -> List[Dict]:
    """Read data/languages/adreno_cat<N>.sinc and return:
       [{"mnemonic": str, "opc": str|None, "fields": {fieldname: binstring}}].

    `opc` is the binary string assigned to the category's primary OPC field
    (e.g. cat2's `c2_opc`), or None if the constructor doesn't constrain it
    (typical for category fallback constructors).
    """
    path = LANGUAGES_DIR / f"adreno_cat{cat}.sinc"
    if not path.is_file():
        return []
    out: List[Dict] = []
    opc_field = _CAT_OPC_FIELD[cat]
    for raw_mnem, _head, is_clause in _collect_constructor_blocks(path):
        mnem = _normalize_mnemonic(raw_mnem)
        fields: Dict[str, str] = {}
        for fname, binstr in _FIELD_BIT_RE.findall(is_clause):
            fields[fname] = binstr
        # Skip the cat==fallback constructors (those bind only `cat`).
        if list(fields.keys()) == ["cat"]:
            # category fallback like `:cat0 is cat=0b000`
            out.append(
                {"mnemonic": mnem, "opc": None, "fields": fields, "fallback": True}
            )
            continue
        opc = fields.get(opc_field)
        out.append(
            {"mnemonic": mnem, "opc": opc, "fields": fields, "fallback": False}
        )
    return out


# ---------------------------------------------------------------------------
# Cat1 helpers -- SLEIGH expands mov.<S><T>/cov.<S><T> into 22 constructors
# that share Mesa's single `mov-gpr` bitset. We treat the whole family as
# satisfied by mov-gpr.
# ---------------------------------------------------------------------------

_CAT1_TYPE_MNEMONICS = re.compile(r"^(mov|cov)\.([a-z]\d+)([a-z]\d+)$")


def _is_cat1_typed_mov(mnem: str) -> bool:
    return bool(_CAT1_TYPE_MNEMONICS.match(mnem))


# Map a SLEIGH cat1 mnemonic to the upstream bitset name(s) that cover it.
def _cat1_upstream_for(mnem: str) -> Optional[Set[str]]:
    if _is_cat1_typed_mov(mnem):
        return {"mov-gpr", "mov-immed", "mov-const", "mov-relgpr", "mov-relconst"}
    if mnem in ("mova", "mova.r"):
        return {"mov-gpr", "mova-r-gpr", "mova-r-immed"}
    if mnem == "mova1":
        return {"mov-gpr", "mova-r-gpr", "mova-r-immed"}
    if mnem.startswith("movmsk"):
        return {"movmsk"}
    return None


# ---------------------------------------------------------------------------
# Cat0 helpers -- SLEIGH emits a "(sy)nop" pseudo for the SY-flag case;
# upstream Mesa renders this as a display flag on the bitset, not a separate
# mnemonic. Treat it as an alias.
# ---------------------------------------------------------------------------

_CAT0_ALIASES = {
    "(sy)nop": "nop",
}


# ---------------------------------------------------------------------------
# Cat7 -- SLEIGH expands cat7 with display suffixes that upstream encodes as
# enums on a single bitset (sleep.s/.l from `sleep`; dccln/dcinv/dcflu .shr/
# .all from `dccln`/`dcinv`/`dcflu`).
# ---------------------------------------------------------------------------

_CAT7_SUFFIX_FAMILY = {
    "sleep.s": "sleep",
    "sleep.l": "sleep",
    "dccln.shr": "dccln",
    "dccln.all": "dccln",
    "dcinv.shr": "dcinv",
    "dcinv.all": "dcinv",
    "dcflu.shr": "dcflu",
    "dcflu.all": "dcflu",
}


def _bit_string_matches(upstream_pat: Optional[str], sleigh_val: Optional[str]) -> bool:
    """upstream_pat: a string of '0'/'1'/'x' (Mesa, x = don't care).
       sleigh_val:   a string of '0'/'1' (SLEIGH binary literal).
       Both should be the same length; SLEIGH literals are MSB-first.
    """
    if upstream_pat is None or sleigh_val is None:
        return False
    if len(upstream_pat) != len(sleigh_val):
        return False
    for u, s in zip(upstream_pat, sleigh_val):
        if u == "x":
            continue
        if u != s:
            return False
    return True


# ---------------------------------------------------------------------------
# The actual pytest test cases
# ---------------------------------------------------------------------------


def _xml_present() -> bool:
    if UPSTREAM_DIR is None:
        return False
    return all((UPSTREAM_DIR / f"ir3-cat{c}.xml").is_file() for c in range(8))


pytestmark = pytest.mark.skipif(
    not _xml_present(),
    reason="set MESA_DIR to a local Mesa checkout to run the ir3 XML validation",
)


@pytest.fixture(scope="module")
def upstream_table():
    """Per-category list of MnemonicEntry from the parser."""
    return parse_all(UPSTREAM_DIR)


@pytest.fixture(scope="module")
def sleigh_table():
    out: Dict[int, List[Dict]] = {}
    for cat in range(8):
        out[cat] = _extract_sleigh_constructors(cat)
    return out


@pytest.mark.parametrize("cat", list(range(8)))
def test_sleigh_mnemonics_known_upstream(cat, upstream_table, sleigh_table):
    """Every SLEIGH constructor's mnemonic must be present in upstream
    (or be a documented synthetic alias)."""
    upstream_names = {e.mnemonic for e in upstream_table[cat]}
    unexpected: List[str] = []
    for ctor in sleigh_table[cat]:
        if ctor["fallback"]:
            continue
        mnem = ctor["mnemonic"]
        if mnem in upstream_names:
            continue
        if cat == 0 and mnem in _CAT0_ALIASES:
            continue
        if cat == 1:
            family = _cat1_upstream_for(mnem)
            if family and family & upstream_names:
                continue
        if cat == 7 and mnem in _CAT7_SUFFIX_FAMILY:
            base = _CAT7_SUFFIX_FAMILY[mnem]
            if base in upstream_names:
                continue
        unexpected.append(mnem)
    assert not unexpected, (
        f"cat{cat} SLEIGH constructors not in upstream Mesa ISA: "
        f"{sorted(unexpected)}"
    )


@pytest.mark.parametrize("cat", list(range(8)))
def test_sleigh_opc_matches_upstream(cat, upstream_table, sleigh_table):
    """For every SLEIGH constructor whose mnemonic is in upstream, the
    SLEIGH OPC literal must match the upstream OPC bit pattern."""
    upstream_by_name: Dict[str, List] = {}
    for e in upstream_table[cat]:
        upstream_by_name.setdefault(e.mnemonic, []).append(e)

    mismatches: List[str] = []
    for ctor in sleigh_table[cat]:
        if ctor["fallback"]:
            continue
        mnem = ctor["mnemonic"]
        # Resolve to upstream mnemonic (account for synthetic aliases).
        upstream_candidates: List = []
        if mnem in upstream_by_name:
            upstream_candidates = upstream_by_name[mnem]
        elif cat == 0 and mnem in _CAT0_ALIASES:
            base = _CAT0_ALIASES[mnem]
            upstream_candidates = upstream_by_name.get(base, [])
        elif cat == 7 and mnem in _CAT7_SUFFIX_FAMILY:
            base = _CAT7_SUFFIX_FAMILY[mnem]
            upstream_candidates = upstream_by_name.get(base, [])
        elif cat == 1:
            family = _cat1_upstream_for(mnem)
            if family:
                for fn in family:
                    upstream_candidates.extend(upstream_by_name.get(fn, []))
        if not upstream_candidates:
            # Already reported by the previous test; don't double-report.
            continue
        sleigh_opc = ctor["opc"]
        if sleigh_opc is None:
            # cat6 atomic.b.* and similar may have null SLEIGH opc; not
            # currently in our SLEIGH, skip.
            continue
        # At least one upstream candidate must match.
        matched = False
        for up in upstream_candidates:
            if _bit_string_matches(up.opc, sleigh_opc):
                matched = True
                break
        if not matched:
            up = upstream_candidates[0]
            mismatches.append(
                f"{mnem}: SLEIGH opc=0b{sleigh_opc} != upstream "
                f"{up.mnemonic} opc=0b{up.opc} (Mesa "
                f"bits[{up.opc_range[0]}:{up.opc_range[1]}])"
            )

    assert not mismatches, (
        f"cat{cat} OPC mismatches between SLEIGH and upstream ir3-cat{cat}.xml:\n  "
        + "\n  ".join(mismatches)
    )


def test_cat0_group_bit_matches_upstream(upstream_table, sleigh_table):
    """Cat0 only: SLEIGH `opc_hi` must agree with Mesa's bit-49 group bit."""
    upstream_by_name = {e.mnemonic: e for e in upstream_table[0]}
    mismatches: List[str] = []
    for ctor in sleigh_table[0]:
        if ctor["fallback"]:
            continue
        mnem = ctor["mnemonic"]
        if mnem in _CAT0_ALIASES:
            mnem = _CAT0_ALIASES[mnem]
        up = upstream_by_name.get(mnem)
        if up is None:
            continue
        sleigh_hi = ctor["fields"].get("opc_hi")
        if sleigh_hi is None:
            continue
        # SLEIGH literal is 3 bits MSB-first. The group is bit-49, which is
        # the LSB of the field, i.e. the last char of the literal.
        sleigh_group_bit = sleigh_hi[-1]
        upstream_bit = up.aux.get("opc_hi_bit49")
        if upstream_bit in ("0", "1") and upstream_bit != sleigh_group_bit:
            mismatches.append(
                f"{mnem}: SLEIGH opc_hi=0b{sleigh_hi} (bit49={sleigh_group_bit}) "
                f"vs upstream bit49={upstream_bit}"
            )
    assert not mismatches, "cat0 group-bit mismatches:\n  " + "\n  ".join(mismatches)


def test_cat0_brtype_matches_upstream(upstream_table, sleigh_table):
    """Cat0 only: SLEIGH `brtype` must match Mesa's brtype field."""
    upstream_by_name = {e.mnemonic: e for e in upstream_table[0]}
    mismatches: List[str] = []
    for ctor in sleigh_table[0]:
        if ctor["fallback"]:
            continue
        mnem = ctor["mnemonic"]
        if mnem in _CAT0_ALIASES:
            mnem = _CAT0_ALIASES[mnem]
        up = upstream_by_name.get(mnem)
        if up is None:
            continue
        sleigh_brtype = ctor["fields"].get("brtype")
        upstream_brtype = up.aux.get("brtype")
        if sleigh_brtype is None or upstream_brtype is None:
            continue
        if not _bit_string_matches(upstream_brtype, sleigh_brtype):
            mismatches.append(
                f"{mnem}: SLEIGH brtype=0b{sleigh_brtype} vs upstream "
                f"brtype=0b{upstream_brtype}"
            )
    assert not mismatches, "cat0 brtype mismatches:\n  " + "\n  ".join(mismatches)


def test_cat3_al_op_matches_upstream(upstream_table, sleigh_table):
    """Cat3: the bit-13 AL OP toggle (`c3_al_op` in SLEIGH) selects between
    the legacy cat3 (mad/sel/sad/...) and the post-A6xx cat3-alt
    (shrm/shlm/shrg/shlg/andg/dp2acc/dp4acc/wmm) trees."""
    upstream_by_name = {e.mnemonic: e for e in upstream_table[3]}
    mismatches: List[str] = []
    for ctor in sleigh_table[3]:
        if ctor["fallback"]:
            continue
        mnem = ctor["mnemonic"]
        up = upstream_by_name.get(mnem)
        if up is None:
            continue
        sleigh_alop = ctor["fields"].get("c3_al_op")
        upstream_alop = up.aux.get("al_op")
        if sleigh_alop is None or upstream_alop is None:
            continue
        if upstream_alop in ("0", "1") and upstream_alop != sleigh_alop:
            mismatches.append(
                f"{mnem}: SLEIGH c3_al_op={sleigh_alop} vs upstream bit13={upstream_alop}"
            )
    assert not mismatches, "cat3 AL OP mismatches:\n  " + "\n  ".join(mismatches)


def test_cat6_sel_lo_matches_upstream(upstream_table, sleigh_table):
    """Cat6: SEL_LO at [52:53] disambiguates a6xx atomic shared (00) vs
    a6xx global atomic (01) vs ldc/getspid/getwid/getfiberid (10)."""
    upstream_by_name = {e.mnemonic: e for e in upstream_table[6]}
    mismatches: List[str] = []
    for ctor in sleigh_table[6]:
        if ctor["fallback"]:
            continue
        mnem = ctor["mnemonic"]
        up = upstream_by_name.get(mnem)
        if up is None:
            continue
        sleigh_sel = ctor["fields"].get("c6_sel_lo")
        upstream_sel = up.aux.get("sel_lo")
        if sleigh_sel is None or upstream_sel is None:
            continue
        if not _bit_string_matches(upstream_sel, sleigh_sel):
            mismatches.append(
                f"{mnem}: SLEIGH c6_sel_lo=0b{sleigh_sel} vs upstream sel_lo=0b{upstream_sel}"
            )
    assert not mismatches, "cat6 sel_lo mismatches:\n  " + "\n  ".join(mismatches)


# ---------------------------------------------------------------------------
# Coverage-gap reporter -- non-fatal, prints out what upstream mnemonics
# are not yet covered in SLEIGH so we have a concrete punch list for M4b
# and M5.
# ---------------------------------------------------------------------------


def _sleigh_covered_mnemonics(cat: int, sleigh_table) -> Set[str]:
    """Return the set of upstream-style mnemonics that the SLEIGH file
    covers, after resolving cat1/cat0/cat7 aliasing back to upstream names."""
    covered: Set[str] = set()
    for ctor in sleigh_table[cat]:
        if ctor["fallback"]:
            continue
        mnem = ctor["mnemonic"]
        if cat == 0 and mnem in _CAT0_ALIASES:
            mnem = _CAT0_ALIASES[mnem]
            covered.add(mnem)
            continue
        if cat == 1:
            family = _cat1_upstream_for(mnem)
            if family:
                # A SLEIGH `mov.<S><T>` constructor decodes every mov-*
                # source-encoding variant Mesa names separately (gpr / immed
                # / const / relgpr / relconst); the source-kind sub-field
                # (c1_src_kind at [53:54]) is part of the same constructor's
                # operand sub-table. Credit the whole family as covered.
                if _is_cat1_typed_mov(mnem):
                    covered.update(
                        {"mov-gpr", "mov-immed", "mov-const",
                         "mov-relgpr", "mov-relconst"}
                    )
                elif mnem.startswith("movmsk"):
                    covered.add("movmsk")
                elif mnem in ("mova", "mova1", "mova.r"):
                    # SLEIGH `mova`/`mova1` cover Mesa's mov-gpr (a0/a1
                    # writes) plus the a8xx mova-r-gpr / mova-r-immed
                    # variants -- the latter only differ in c1_src_kind
                    # which `mova` leaves unconstrained.
                    covered.update({"mov-gpr", "mova-r-gpr", "mova-r-immed"})
                continue
        if cat == 7 and mnem in _CAT7_SUFFIX_FAMILY:
            covered.add(_CAT7_SUFFIX_FAMILY[mnem])
            continue
        covered.add(mnem)
    return covered


def test_coverage_gap_report(upstream_table, sleigh_table, request):
    """Non-fatal: emit a coverage gap summary as warnings."""
    gap_summary: List[str] = []
    for cat in range(8):
        upstream_names = {e.mnemonic for e in upstream_table[cat]}
        covered = _sleigh_covered_mnemonics(cat, sleigh_table)
        missing = sorted(upstream_names - covered)
        gap_summary.append(
            f"cat{cat}: upstream={len(upstream_names)} "
            f"covered={len(covered)} gap={len(missing)} -- {missing}"
        )
    # Print rather than assert; this is an informational report.
    msg = "\n".join(gap_summary)
    print("\n" + msg)
    # Always passes; intent is the printed report.
    assert True


def test_suspicious_sleigh_mnemonics(sleigh_table, upstream_table):
    """Surface any SLEIGH mnemonic that is NOT in upstream and is also
    NOT a documented synthetic alias. Fails if we missed listing one."""
    suspicious: List[str] = []
    for cat in range(8):
        upstream_names = {e.mnemonic for e in upstream_table[cat]}
        for ctor in sleigh_table[cat]:
            if ctor["fallback"]:
                continue
            mnem = ctor["mnemonic"]
            if mnem in upstream_names:
                continue
            if cat == 0 and mnem in _CAT0_ALIASES:
                continue
            if cat == 1 and _cat1_upstream_for(mnem):
                continue
            if cat == 7 and mnem in _CAT7_SUFFIX_FAMILY:
                continue
            suspicious.append(f"cat{cat}: {mnem}")
    assert not suspicious, (
        "SLEIGH mnemonics not present in upstream and not whitelisted as "
        "synthetic aliases:\n  " + "\n  ".join(suspicious)
    )
