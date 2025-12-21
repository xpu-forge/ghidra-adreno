#!/usr/bin/env python3
"""Track decode coverage of instructions in Adreno raw shader binaries.

Walks 64-bit instruction words and checks the cat/opc fields against the
known-opcode table in docs/opcodes.csv.

ir3 instruction word layout (relevant low-half bits):
    [63:61]  cat selector (000=cat0 .. 111=cat7)
    [58:55]  OPC[3:0]
    [51:49]  OPC_HI (bit 51 toggles cat0 group)

A binary is considered "Adreno shader bytes" if its size is a multiple
of 8. There is no standard container; this matches the raw output of
Mesa's IR3_SHADER_DEBUG=disasm path.

Usage:
    python3 decode_coverage.py [tests/corpus/]
    python3 decode_coverage.py --csv-output
"""

import argparse
import csv
import os
import struct
import sys


def load_opcode_table(csv_path):
    """Load known opcodes from docs/opcodes.csv.

    Returns dict[(cat, group, opc_lo, brtype_or_None)] -> mnemonic.
    BRTYPE is only meaningful for cat0 opc=0001; ignored otherwise.
    """
    table = {}
    if not os.path.exists(csv_path):
        return table
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                cat = row["category"]
                cat_num = int(cat[3:]) if cat.startswith("cat") else None
                if cat_num is None:
                    continue
                group = int(row.get("opc_hi_bit51") or "0")
                opc_lo = int(row["opc_lo"], 2)
                brtype = row.get("brtype") or None
                if brtype:
                    brtype = int(brtype, 2)
                key = (cat_num, group, opc_lo, brtype)
                table[key] = row["mnemonic"]
            except (ValueError, KeyError):
                continue
    return table


def decode_word(word):
    """Decode the cat / opc_hi_bit51 / opc_lo / brtype from a 64-bit word.

    Returns dict with cat, group, opc_lo, brtype, full_word.
    """
    cat = (word >> 61) & 0x7
    opc_lo = (word >> 55) & 0xF
    opc_hi_bit51 = (word >> 51) & 0x1
    brtype = (word >> 37) & 0x7
    return {
        "cat": cat,
        "group": opc_hi_bit51,
        "opc_lo": opc_lo,
        "brtype": brtype,
        "word": word,
    }


def classify(decoded, table):
    """Look up a decoded word in the opcode table. Returns mnemonic or None."""
    # cat0 branches (opc=0001) are BRTYPE-specific
    if decoded["cat"] == 0 and decoded["group"] == 0 and decoded["opc_lo"] == 0b0001:
        key = (0, 0, 0b0001, decoded["brtype"])
        return table.get(key)
    # Everything else: BRTYPE doesn't matter; try with brtype=None
    key = (decoded["cat"], decoded["group"], decoded["opc_lo"], None)
    return table.get(key)


def walk_words(data):
    """Yield 64-bit words from raw bytes. Stops at incomplete trailing bytes."""
    pos = 0
    while pos + 8 <= len(data):
        word = struct.unpack_from("<Q", data, pos)[0]
        yield (pos, word)
        pos += 8


def analyze_file(filepath, table):
    """Analyze a single binary. Returns (name, total, decoded, unknown_keys)."""
    try:
        with open(filepath, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if len(data) < 8 or len(data) % 8 != 0:
        return None

    total = 0
    decoded_count = 0
    unknown = set()
    for _pos, word in walk_words(data):
        total += 1
        info = decode_word(word)
        mnem = classify(info, table)
        if mnem is not None:
            decoded_count += 1
        else:
            unknown.add((info["cat"], info["group"], info["opc_lo"], info["brtype"]))
    return (os.path.basename(filepath), total, decoded_count, unknown)


def main():
    parser = argparse.ArgumentParser(
        description="Track decode coverage of Adreno shader binaries."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default="tests/corpus",
        help="Directory containing .bin files (default: tests/corpus)",
    )
    parser.add_argument(
        "--csv-output", action="store_true", help="Output results as CSV"
    )
    parser.add_argument(
        "--opcodes", default=None, help="Path to opcodes.csv (default: docs/opcodes.csv)"
    )
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(script_dir)

    opcodes_path = args.opcodes or os.path.join(project_dir, "docs", "opcodes.csv")
    table = load_opcode_table(opcodes_path)
    if not table:
        print(f"Warning: no opcodes loaded from {opcodes_path}", file=sys.stderr)

    search_dir = args.directory
    if not os.path.isabs(search_dir):
        search_dir = os.path.join(project_dir, search_dir)
    if not os.path.isdir(search_dir):
        print(f"Error: directory not found: {search_dir}", file=sys.stderr)
        sys.exit(1)

    bin_files = sorted(f for f in os.listdir(search_dir) if f.endswith(".bin"))
    if not bin_files:
        print(f"No .bin files found in {search_dir}", file=sys.stderr)
        sys.exit(1)

    grand_total = 0
    grand_decoded = 0
    results = []

    for fname in bin_files:
        result = analyze_file(os.path.join(search_dir, fname), table)
        if result is None:
            continue
        name, total, decoded_count, unknown = result
        if total == 0:
            continue
        rate = 100.0 * decoded_count / total
        results.append((name, total, decoded_count, rate, unknown))
        grand_total += total
        grand_decoded += decoded_count

    if args.csv_output:
        writer = csv.writer(sys.stdout)
        writer.writerow(["file", "total", "decoded", "unknown", "decode_rate_pct"])
        for name, total, dec, rate, _unknown in results:
            writer.writerow([name, total, dec, total - dec, f"{rate:.1f}"])
        if grand_total > 0:
            writer.writerow(
                [
                    "TOTAL",
                    grand_total,
                    grand_decoded,
                    grand_total - grand_decoded,
                    f"{100.0 * grand_decoded / grand_total:.1f}",
                ]
            )
        return

    print("Adreno Decode Coverage Report")
    print(f"Opcodes table: {len(table)} known entries from {opcodes_path}")
    print("=" * 72)
    print(f"{'File':<40s} {'Total':>6s} {'Known':>6s} {'Unk':>5s} {'Rate':>7s}")
    print("-" * 72)
    for name, total, dec, rate, _unknown in results:
        unk = total - dec
        print(f"{name:<40s} {total:>6d} {dec:>6d} {unk:>5d} {rate:>6.1f}%")
    print("=" * 72)
    if grand_total > 0:
        grand_rate = 100.0 * grand_decoded / grand_total
        grand_unk = grand_total - grand_decoded
        print(
            f"{'OVERALL':<40s} {grand_total:>6d} {grand_decoded:>6d} "
            f"{grand_unk:>5d} {grand_rate:>6.1f}%"
        )

    all_unknown = set()
    for *_n, unknown in results:
        all_unknown |= unknown
    if all_unknown:
        print("\nUnknown (cat, group, opc_lo, brtype) keys encountered:")
        for cat, group, opc_lo, brtype in sorted(all_unknown):
            print(
                f"  cat{cat} group={group} opc_lo=0b{opc_lo:04b} "
                f"brtype=0b{brtype:03b}"
            )


if __name__ == "__main__":
    main()
